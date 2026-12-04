"""
Talks to Gemini for multimodal frame analysis.

Two layers of resilience:
  1. Each API key gets a few retries with exponential backoff (tenacity)
     to absorb transient errors (rate limits, brief outages).
  2. If a key is exhausted or clearly invalid, the manager rotates to the
     next configured key before giving up entirely.

The original MVP hardcoded "gemini-3.6-flash", a model string Google
never shipped. This uses "gemini-flash-latest" by default -- a
Google-maintained alias that always resolves to the current
recommended Flash model, so the project doesn't 404 the next time a
dated model version is retired. Pin GEMINI_MODEL_NAME in .env if you
need a specific version instead.
"""

import json
from pathlib import Path

from google import genai
from google.genai import types
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from core.config import settings
from core.logging_config import get_logger

logger = get_logger(__name__)


class GeminiRequestError(Exception):
    """Raised when a single Gemini request ultimately fails after retries."""


class AllApiKeysExhaustedError(Exception):
    """Raised when every configured API key has failed."""


def _build_contents(frame_paths: list[str], prompt: str) -> list:
    contents = [prompt]

    for frame_path in frame_paths:
        frame_path = Path(frame_path)

        if not frame_path.exists():
            raise FileNotFoundError(f"Frame not found: {frame_path}")

        contents.append(
            types.Part.from_bytes(
                data=frame_path.read_bytes(),
                mime_type="image/jpeg",
            )
        )

    return contents


class GeminiManager:
    def __init__(self):
        if not settings.GEMINI_API_KEYS:
            raise ValueError(
                "No Gemini API keys configured. Set GEMINI_API_KEY_1..4 in .env"
            )

        self.api_keys = settings.GEMINI_API_KEYS
        self.model_name = settings.GEMINI_MODEL_NAME

    def _create_client(self, api_key: str) -> genai.Client:
        return genai.Client(api_key=api_key)

    @retry(
        reraise=True,
        stop=stop_after_attempt(max(1, settings.GEMINI_MAX_RETRIES_PER_KEY)),
        wait=wait_exponential(
            multiplier=settings.GEMINI_RETRY_BASE_DELAY_SECONDS, min=1, max=20
        ),
        retry=retry_if_exception_type(Exception),
    )
    def _call_once(self, client: genai.Client, contents: list):
        response = client.models.generate_content(
            model=self.model_name,
            contents=contents,
            config=types.GenerateContentConfig(
                temperature=0.1,
                response_mime_type="application/json",
            ),
        )

        if not response.text:
            raise GeminiRequestError("Gemini returned an empty response.")

        return response

    def analyze_frames(self, frame_paths: list[str], prompt: str) -> dict:
        if not frame_paths:
            raise ValueError("No frames provided for analysis.")
        if not prompt:
            raise ValueError("Analysis prompt is required.")

        contents = _build_contents(frame_paths, prompt)

        errors = []

        for index, api_key in enumerate(self.api_keys):
            key_label = f"key #{index + 1}"
            try:
                client = self._create_client(api_key)
                response = self._call_once(client, contents)

                logger.info(
                    "Gemini call succeeded using %s (model=%s)", key_label, self.model_name
                )

                return {
                    "success": True,
                    "model": self.model_name,
                    "api_index": index + 1,
                    "raw_response": response.text,
                }

            except Exception as error:  # noqa: BLE001 - deliberately broad, we rotate keys
                logger.warning("%s failed after retries: %s", key_label, error)
                errors.append(f"{key_label}: {error}")
                continue

        raise AllApiKeysExhaustedError(
            f"All {len(self.api_keys)} Gemini API key(s) failed. Details: "
            + " | ".join(errors)
        )

    def analyze_frames_json(self, frame_paths: list[str], prompt: str) -> dict:
        result = self.analyze_frames(frame_paths, prompt)
        raw_response = result["raw_response"]

        try:
            parsed_response = json.loads(raw_response)
        except json.JSONDecodeError:
            cleaned = raw_response.replace("```json", "").replace("```", "").strip()
            try:
                parsed_response = json.loads(cleaned)
            except json.JSONDecodeError as error:
                raise GeminiRequestError(
                    f"Gemini returned invalid JSON: {error}"
                ) from error

        return {
            "success": True,
            "model": result["model"],
            "api_index": result["api_index"],
            "result": parsed_response,
        }

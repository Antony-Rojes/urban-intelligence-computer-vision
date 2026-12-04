"""
Reference-photo storage and live camera frame matching for the
Live Face Recognition feature.

This is deliberately kept separate from job_manager.py: that pipeline
extracts N frames from an uploaded video and runs one Gemini call in
a background task. Live Face Recognition instead runs synchronously,
once per captured camera frame (see js/liveSearch.js), comparing
exactly two images -- the stored reference photo and the just-captured
frame -- against prompts/search/live_face_match.txt.

Reference photos persist on disk under LIVE_SEARCH_REF_DIR until the
operator removes them (or clears the reference in the UI). Captured
camera frames are written just long enough to hand to Gemini and are
deleted immediately after, whether the call succeeds or fails.
"""

import uuid
from pathlib import Path

from core.config import settings
from core.gemini_manager import GeminiManager
from core.logging_config import get_logger
from core.prompt_manager import load_prompt

logger = get_logger(__name__)

LIVE_FACE_FEATURE = "live_face_recognition"

_gemini_manager: GeminiManager | None = None


def _get_gemini_manager() -> GeminiManager:
    global _gemini_manager
    if _gemini_manager is None:
        _gemini_manager = GeminiManager()
    return _gemini_manager


def save_reference_image(filename: str, content: bytes) -> str:
    """Persist an uploaded reference photo and return its reference_id."""
    extension = Path(filename or "").suffix.lower() or ".jpg"
    if extension not in settings.ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError(
            f"Unsupported image format '{extension}'. Allowed: "
            f"{', '.join(sorted(settings.ALLOWED_IMAGE_EXTENSIONS))}"
        )

    reference_id = uuid.uuid4().hex
    destination = settings.LIVE_SEARCH_REF_DIR / f"{reference_id}{extension}"
    destination.write_bytes(content)

    logger.info("Live-search reference saved: %s (%.1f KB)", reference_id, len(content) / 1024)
    return reference_id


def resolve_reference_path(reference_id: str) -> Path | None:
    # .stem strips any extension/path segments a caller might sneak in,
    # so this can only ever glob inside LIVE_SEARCH_REF_DIR for a plain id.
    safe_id = Path(reference_id or "").stem
    if not safe_id:
        return None
    matches = list(settings.LIVE_SEARCH_REF_DIR.glob(f"{safe_id}.*"))
    return matches[0] if matches else None


def delete_reference_image(reference_id: str) -> bool:
    path = resolve_reference_path(reference_id)
    if path is None:
        return False
    path.unlink(missing_ok=True)
    logger.info("Live-search reference deleted: %s", reference_id)
    return True


def match_live_frame(reference_id: str, frame_filename: str, frame_bytes: bytes) -> dict:
    """Compare one captured camera frame against the stored reference photo.

    Returns the parsed JSON object produced by prompts/search/live_face_match.txt.
    Raises FileNotFoundError if the reference_id doesn't resolve to a stored photo,
    and lets Gemini errors (GeminiRequestError / AllApiKeysExhaustedError) propagate
    so the caller can translate them into an HTTP response.
    """
    reference_path = resolve_reference_path(reference_id)
    if reference_path is None:
        raise FileNotFoundError("Reference photo not found. Upload it again.")

    extension = Path(frame_filename or "").suffix.lower() or ".jpg"
    frame_path = settings.LIVE_SEARCH_FRAMES_DIR / f"{uuid.uuid4().hex}{extension}"
    frame_path.write_bytes(frame_bytes)

    try:
        prompt = load_prompt(LIVE_FACE_FEATURE)
        gemini_manager = _get_gemini_manager()
        # Order matters: live_face_match.txt documents image #1 as the
        # reference photo and image #2 as the live camera frame.
        result = gemini_manager.analyze_frames_json(
            [str(reference_path), str(frame_path)], prompt
        )
        return result["result"]
    finally:
        frame_path.unlink(missing_ok=True)

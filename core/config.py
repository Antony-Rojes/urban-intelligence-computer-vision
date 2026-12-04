"""
Centralized configuration for the Urban Intelligence Platform.

Every path, model name, and tunable constant lives here so the rest
of the codebase never hardcodes a value or reads os.environ directly.
"""

from pathlib import Path
import os

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def _get_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


class Settings:
    # ------------------------------------------------------------------
    # Paths
    # ------------------------------------------------------------------
    # These are all scratch/working directories on Render's ephemeral
    # filesystem -- fine for frames extracted and served back during a
    # live analysis, but nothing here is expected to survive a restart.
    # Job history itself lives in-memory (see core/database.py), and
    # generated reports are no longer written to disk at all (see
    # core/report_generator.py).
    BASE_DIR = BASE_DIR
    UPLOAD_DIR = BASE_DIR / "uploads" / "videos"
    FRAMES_DIR = BASE_DIR / "frames"
    PROMPTS_DIR = BASE_DIR / "prompts"

    # Live Face Recognition: reference photos persist only for the life of
    # the running process; captured camera frames are written just long
    # enough to send to Gemini and deleted immediately after (see
    # live_search_manager).
    LIVE_SEARCH_REF_DIR = BASE_DIR / "uploads" / "live_refs"
    LIVE_SEARCH_FRAMES_DIR = BASE_DIR / "uploads" / "live_frames"

    FEATURE_CATEGORY_DIRS = {
        "road_intelligence": BASE_DIR / "road_intelligence" / "features.json",
        "traffic_intelligence": BASE_DIR / "traffic_intelligence" / "features.json",
        "intelligent_search": BASE_DIR / "intelligent_search" / "features.json",
        "command_events": BASE_DIR / "command_events" / "features.json",
    }

    # ------------------------------------------------------------------
    # Gemini / AI
    # ------------------------------------------------------------------
    # "gemini-flash-latest" is a Google-maintained alias that always points
    # at the current recommended Flash model, so this project doesn't need
    # a code change every time a dated model version is retired.
    # Override with GEMINI_MODEL_NAME in .env if you want to pin a version.
    GEMINI_MODEL_NAME = os.getenv("GEMINI_MODEL_NAME", "gemini-flash-latest")

    GEMINI_API_KEYS = [
        key.strip()
        for key in [
            os.getenv("GEMINI_API_KEY_1"),
            os.getenv("GEMINI_API_KEY_2"),
            os.getenv("GEMINI_API_KEY_3"),
            os.getenv("GEMINI_API_KEY_4"),
        ]
        if key and key.strip()
    ]

    GEMINI_MAX_RETRIES_PER_KEY = int(os.getenv("GEMINI_MAX_RETRIES_PER_KEY", "2"))
    GEMINI_RETRY_BASE_DELAY_SECONDS = float(os.getenv("GEMINI_RETRY_BASE_DELAY_SECONDS", "1.5"))
    GEMINI_REQUEST_TIMEOUT_SECONDS = float(os.getenv("GEMINI_REQUEST_TIMEOUT_SECONDS", "60"))

    # ------------------------------------------------------------------
    # Video / frame extraction
    # ------------------------------------------------------------------
    FRAME_SAMPLE_COUNT = int(os.getenv("FRAME_SAMPLE_COUNT", "5"))
    MAX_UPLOAD_SIZE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "250"))
    ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}

    MAX_LIVE_REFERENCE_SIZE_MB = int(os.getenv("MAX_LIVE_REFERENCE_SIZE_MB", "15"))
    ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

    # ------------------------------------------------------------------
    # Jobs / history
    # ------------------------------------------------------------------
    JOB_HISTORY_RETENTION = int(os.getenv("JOB_HISTORY_RETENTION", "200"))

    # ------------------------------------------------------------------
    # Server
    # ------------------------------------------------------------------
    # 0.0.0.0 so the app is reachable inside a container/on Render, which
    # assigns its own PORT at runtime -- always read PORT from the
    # environment rather than hardcoding it.
    HOST = os.getenv("HOST", "0.0.0.0")
    PORT = int(os.getenv("PORT", "8000"))
    DEBUG = _get_bool("DEBUG", False)
    CORS_ALLOW_ORIGINS = [
        origin.strip()
        for origin in os.getenv("CORS_ALLOW_ORIGINS", "*").split(",")
        if origin.strip()
    ]

    # ------------------------------------------------------------------
    # Auth (optional, off by default so the hackathon demo keeps working)
    # ------------------------------------------------------------------
    API_KEY = os.getenv("DASHBOARD_API_KEY", "").strip() or None


settings = Settings()

for directory in (
    settings.UPLOAD_DIR,
    settings.FRAMES_DIR,
    settings.LIVE_SEARCH_REF_DIR,
    settings.LIVE_SEARCH_FRAMES_DIR,
):
    directory.mkdir(parents=True, exist_ok=True)

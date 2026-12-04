from pathlib import Path

import cv2

from core.logging_config import get_logger

logger = get_logger(__name__)


def get_video_info(video_path: Path) -> dict:
    """Return basic metadata about a video (fps, duration, resolution)."""

    video = cv2.VideoCapture(str(video_path))

    if not video.isOpened():
        raise ValueError("Unable to open video.")

    try:
        fps = video.get(cv2.CAP_PROP_FPS)
        frame_count = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(video.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(video.get(cv2.CAP_PROP_FRAME_HEIGHT))

        duration = frame_count / fps if fps > 0 else 0

        return {
            "fps": round(fps, 2),
            "frame_count": frame_count,
            "width": width,
            "height": height,
            "duration_seconds": round(duration, 2),
        }
    finally:
        video.release()


def validate_video(video_path: Path) -> None:
    """Raise if the file doesn't exist or OpenCV can't open it as a video."""

    video_path = Path(video_path)

    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")

    video = cv2.VideoCapture(str(video_path))
    try:
        if not video.isOpened():
            raise ValueError("The selected file is not a valid, readable video.")
    finally:
        video.release()


def process_video(video_path: Path) -> dict:
    """Validate a video and return its metadata. Frame extraction is separate
    (see frame_extractor.py) so a job can be retried without re-validating."""

    video_path = Path(video_path)
    validate_video(video_path)
    video_info = get_video_info(video_path)

    logger.info(
        "Processed video %s (%.2fs, %sx%s)",
        video_path.name,
        video_info["duration_seconds"],
        video_info["width"],
        video_info["height"],
    )

    return {
        "success": True,
        "video_path": str(video_path),
        "video_name": video_path.name,
        "video_info": video_info,
    }

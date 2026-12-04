from pathlib import Path

import cv2

from core.config import settings
from core.logging_config import get_logger

logger = get_logger(__name__)


def extract_frames(video_path: Path, job_id: str, number_of_frames: int = 5) -> dict:
    """
    Extract `number_of_frames` equally spaced frames from a video into
    frames/<job_id>/, so each job's evidence is kept independently instead
    of overwriting a single shared "current" directory (the original MVP's
    frame_extractor deleted every prior job's evidence on each run).
    """

    video_path = Path(video_path)

    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")

    if number_of_frames <= 0:
        raise ValueError("number_of_frames must be greater than 0.")

    job_frames_dir = settings.FRAMES_DIR / job_id
    job_frames_dir.mkdir(parents=True, exist_ok=True)

    video = cv2.VideoCapture(str(video_path))
    if not video.isOpened():
        raise ValueError("Unable to open the video.")

    try:
        total_frames = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = video.get(cv2.CAP_PROP_FPS)

        if total_frames <= 0:
            raise ValueError("Video contains no readable frames.")

        frame_count = min(number_of_frames, total_frames)

        if frame_count == 1:
            frame_positions = [0]
        else:
            frame_positions = [
                round(i * (total_frames - 1) / (frame_count - 1))
                for i in range(frame_count)
            ]

        extracted_frames = []

        for index, frame_position in enumerate(frame_positions):
            video.set(cv2.CAP_PROP_POS_FRAMES, frame_position)
            success, frame = video.read()

            if not success:
                logger.warning(
                    "Could not read frame at position %s for job %s",
                    frame_position,
                    job_id,
                )
                continue

            frame_filename = f"frame_{index + 1}.jpg"
            frame_path = job_frames_dir / frame_filename
            cv2.imwrite(str(frame_path), frame)

            timestamp = round(frame_position / fps, 2) if fps > 0 else 0

            extracted_frames.append(
                {
                    "frame_number": index + 1,
                    "frame_filename": frame_filename,
                    "frame_path": str(frame_path),
                    "frame_url": f"/api/frames/{job_id}/{frame_filename}",
                    "frame_position": frame_position,
                    "timestamp_seconds": timestamp,
                }
            )

        if not extracted_frames:
            raise ValueError("Failed to extract frames from the video.")

        logger.info("Extracted %d frames for job %s", len(extracted_frames), job_id)

        return {
            "success": True,
            "total_video_frames": total_frames,
            "fps": round(fps, 2),
            "frames_extracted": len(extracted_frames),
            "frames_directory": str(job_frames_dir),
            "frames": extracted_frames,
        }
    finally:
        video.release()


def cleanup_job_frames(job_id: str) -> None:
    """Remove a job's extracted frames from disk (does not touch the DB row)."""
    job_frames_dir = settings.FRAMES_DIR / job_id
    if not job_frames_dir.exists():
        return
    for frame_file in job_frames_dir.iterdir():
        frame_file.unlink(missing_ok=True)
    job_frames_dir.rmdir()

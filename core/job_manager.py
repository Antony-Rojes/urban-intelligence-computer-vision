"""
Orchestrates one analysis job end-to-end and keeps its status in SQLite
so job progress survives across requests (and the process restarting).

This is what makes /api/analyze non-blocking: main.py creates a "queued"
job row and hands run_job() to FastAPI's BackgroundTasks instead of
running the whole pipeline inline inside the request handler.
"""

from pathlib import Path

from core import database
from core.config import settings
from core.frame_extractor import extract_frames
from core.gemini_manager import GeminiManager
from core.json_parser import create_standard_result
from core.logging_config import get_logger
from core.prompt_manager import load_prompt
from core.report_generator import generate_report
from core.video_processor import process_video

logger = get_logger(__name__)


def run_job(job_id: str) -> None:
    """Execute the full pipeline for a job. Designed to run in a background
    task/thread; all state transitions are written to SQLite so the frontend
    can poll GET /api/jobs/{job_id} for progress."""

    job = database.get_job(job_id)
    if job is None:
        logger.error("run_job called for unknown job_id=%s", job_id)
        return

    video_path = settings.UPLOAD_DIR / job["stored_filename"]

    try:
        database.update_job(job_id, status="processing")
        logger.info("Job %s: processing started (feature=%s)", job_id, job["feature"])

        # Step 1: validate + inspect video
        video_result = process_video(video_path)

        # Step 2: extract representative frames into a job-scoped directory
        frame_result = extract_frames(
            video_path, job_id=job_id, number_of_frames=settings.FRAME_SAMPLE_COUNT
        )
        frame_paths = [frame["frame_path"] for frame in frame_result["frames"]]

        if not frame_paths:
            raise ValueError("No frames were extracted from the video.")

        # Step 3: load the feature-specific prompt
        prompt = load_prompt(job["feature"])

        # Step 4: Gemini analysis (with built-in retry + key rotation)
        gemini_manager = GeminiManager()
        gemini_result = gemini_manager.analyze_frames_json(frame_paths, prompt)

        # Step 5: standardize the result shape
        standard_result = create_standard_result(
            job["feature"], gemini_result["result"], frame_count=len(frame_paths)
        )

        # Step 6: write a persisted report
        report_result = generate_report(
            job_id=job_id,
            feature=job["feature"],
            analysis_result=standard_result,
            video_name=job["original_filename"],
            frame_count=len(frame_paths),
            frames=frame_result["frames"],
        )

        database.update_job(
            job_id,
            status="completed",
            video_duration_seconds=video_result["video_info"]["duration_seconds"],
            frames_analyzed=len(frame_paths),
            model=gemini_result["model"],
            api_index=gemini_result["api_index"],
            detected=int(bool(standard_result["detected"])),
            confidence=standard_result["confidence"],
            result_json=standard_result,
            frame_manifest_json=frame_result["frames"],
            report_filename=report_result["report_filename"],
            error=None,
        )

        logger.info("Job %s: completed successfully", job_id)

    except Exception as error:  # noqa: BLE001 - top-level job boundary
        logger.exception("Job %s: failed", job_id)
        database.update_job(job_id, status="failed", error=str(error))


def create_and_queue_job(original_filename: str, stored_filename: str, feature: str) -> dict:
    return database.create_job(
        original_filename=original_filename,
        stored_filename=stored_filename,
        feature=feature,
    )

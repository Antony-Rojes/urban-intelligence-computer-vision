"""
In-memory job tracking for the Urban Intelligence Platform.

Render's free tier gives the container an ephemeral filesystem (wiped on
every restart/redeploy) and the service also spins down after periods of
inactivity, so persisting job history to SQLite on disk bought nothing in
production -- it only survived until the next restart anyway. This module
keeps the exact same public API the rest of the app already calls
(init_db, create_job, update_job, get_job, list_jobs, count_jobs_by_status,
prune_old_jobs) but backs it with a plain in-memory dict instead of a
database file, so job_manager.py and main.py needed zero changes.

Trade-off, explicit: job history now lives only as long as the running
process does. That's the intended behaviour for a "live analysis" tool --
upload a video, dispatch a task, watch it complete -- rather than a
system of record. If persisted history across restarts is ever needed
again, swap this module for one backed by Render's paid Postgres add-on;
nothing outside this file would need to change.
"""

import threading
import uuid
from collections import OrderedDict
from datetime import datetime, timezone

from core.config import settings
from core.logging_config import get_logger

logger = get_logger(__name__)

_lock = threading.Lock()
_jobs: "OrderedDict[str, dict]" = OrderedDict()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def init_db() -> None:
    """Kept for interface compatibility with the old SQLite module."""
    logger.info("In-memory job store ready (no local database file).")


def create_job(original_filename: str, stored_filename: str, feature: str) -> dict:
    job_id = uuid.uuid4().hex
    timestamp = _now()

    job = {
        "id": job_id,
        "original_filename": original_filename,
        "stored_filename": stored_filename,
        "feature": feature,
        "status": "queued",
        "created_at": timestamp,
        "updated_at": timestamp,
        "video_duration_seconds": None,
        "frames_analyzed": None,
        "model": None,
        "api_index": None,
        "detected": None,
        "confidence": None,
        "result": None,
        "frame_manifest": None,
        "report_filename": None,
        "error": None,
    }

    with _lock:
        _jobs[job_id] = job
        _jobs.move_to_end(job_id)
        _prune_locked(settings.JOB_HISTORY_RETENTION)

    return dict(job)


def update_job(job_id: str, **fields) -> None:
    """Update arbitrary fields on a job. Always bumps updated_at."""
    if not fields:
        return

    # Old SQLite-era callers pass *_json kwargs for JSON columns; accept
    # both spellings so job_manager.py didn't need to change.
    renamed = {
        "result_json": "result",
        "frame_manifest_json": "frame_manifest",
    }
    fields = {renamed.get(key, key): value for key, value in fields.items()}
    fields["updated_at"] = _now()

    with _lock:
        job = _jobs.get(job_id)
        if job is None:
            logger.warning("update_job called for unknown job_id=%s", job_id)
            return
        job.update(fields)


def get_job(job_id: str) -> dict | None:
    with _lock:
        job = _jobs.get(job_id)
        return dict(job) if job else None


def list_jobs(limit: int = 50, feature: str | None = None, status: str | None = None) -> list[dict]:
    with _lock:
        jobs = list(_jobs.values())

    if feature:
        jobs = [job for job in jobs if job["feature"] == feature]
    if status:
        jobs = [job for job in jobs if job["status"] == status]

    jobs.sort(key=lambda job: job["created_at"], reverse=True)
    return [dict(job) for job in jobs[:limit]]


def count_jobs_by_status() -> dict:
    counts: dict = {}
    with _lock:
        for job in _jobs.values():
            counts[job["status"]] = counts.get(job["status"], 0) + 1
    return counts


def _prune_locked(keep: int) -> int:
    """Caller must hold _lock. Drops oldest entries beyond `keep`."""
    removed = 0
    while len(_jobs) > keep:
        _jobs.popitem(last=False)
        removed += 1
    return removed


def prune_old_jobs(keep: int) -> int:
    with _lock:
        return _prune_locked(keep)

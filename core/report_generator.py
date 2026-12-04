from datetime import datetime, timezone


def generate_report(
    job_id: str,
    feature: str,
    analysis_result: dict,
    video_name: str = "Unknown",
    frame_count: int = 5,
    frames: list | None = None,
) -> dict:
    """Build the structured report for one job in memory only.

    Render's free tier filesystem is ephemeral, and nothing in this app
    ever reads a report back off disk (there's no /api/reports route) --
    the same dict is already kept in the job's in-memory record via
    core.database. So this no longer writes reports/generated/<job_id>.json;
    it just returns the report shape callers expect.
    """

    report = {
        "report": {
            "job_id": job_id,
            "district": "Coimbatore District Public Transport Sensing Unit",
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "feature": feature,
            "video_name": video_name,
            "frames_analyzed": frame_count,
            "ai_engine": "AI Vision Engine",
        },
        "analysis": analysis_result,
        "evidence_frames": frames or [],
    }

    filename = f"{job_id}.json"

    return {
        "success": True,
        "report_filename": filename,
        "report": report,
    }
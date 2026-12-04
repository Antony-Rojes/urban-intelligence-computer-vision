from contextlib import asynccontextmanager
from pathlib import Path
import shutil
import uuid

from fastapi import (
    BackgroundTasks,
    Depends,
    FastAPI,
    File,
    Form,
    Header,
    HTTPException,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from core import database, live_search_manager
from core.config import settings
from core.gemini_manager import AllApiKeysExhaustedError, GeminiRequestError
from core.job_manager import create_and_queue_job, run_job
from core.logging_config import get_logger
from core.prompt_manager import get_feature_categories, is_valid_feature

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    database.init_db()
    logger.info(
        "Startup complete. AI Engine keys configured: %d. Engine Model: %s",
        len(settings.GEMINI_API_KEYS),
        settings.GEMINI_MODEL_NAME,
    )
    yield


app = FastAPI(
    title="Urban Intelligence Government Sensing Platform",
    description="AI-Powered Mobile Urban Intelligence Platform for Public Transport Fleets",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ALLOW_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/css", StaticFiles(directory=settings.BASE_DIR / "css"), name="css")
app.mount("/js", StaticFiles(directory=settings.BASE_DIR / "js"), name="js")


# ---------------------------------------------------------------------------
# Optional dashboard auth
# ---------------------------------------------------------------------------
def require_api_key(x_api_key: str | None = Header(default=None)):
    if settings.API_KEY is None:
        return
    if x_api_key != settings.API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key header.")


class AnalysisRequest(BaseModel):
    video_filename: str
    original_filename: str = Field(default="uploaded_video")
    feature: str


# ---------------------------------------------------------------------------
# Web pages
# ---------------------------------------------------------------------------
@app.get("/")
async def home():
    return FileResponse(settings.BASE_DIR / "index.html")


@app.get("/dashboard.html")
async def dashboard():
    return FileResponse(settings.BASE_DIR / "dashboard.html")


@app.get("/live-tracking.html")
async def live_tracking():
    return FileResponse(settings.BASE_DIR / "live-tracking.html")


# ---------------------------------------------------------------------------
# Health + feature catalogue
# ---------------------------------------------------------------------------
@app.get("/api/health")
async def health_check():
    status_counts = database.count_jobs_by_status()
    return {
        "success": True,
        "status": "online",
        "service": "Urban Intelligence Command Center",
        "ai_model": "AI Vision Engine",
        "keys_configured": len(settings.GEMINI_API_KEYS),
        "jobs_by_status": status_counts,
    }


@app.get("/api/info")
async def project_info():
    return {
        "project": "AI-Powered Mobile Urban Intelligence Platform",
        "problem_statement": "SIH 26124 - Bharat Electronics Limited",
        "district": "Coimbatore Transport District",
        "platform": "Public Transport Sensing Units",
        "ai_processing": "Multimodal Vision Analysis Engine",
        "frame_sampling": settings.FRAME_SAMPLE_COUNT,
        "status": "operational",
    }


@app.get("/api/features")
async def features():
    return {"success": True, "categories": get_feature_categories()}


# ---------------------------------------------------------------------------
# Upload
# ---------------------------------------------------------------------------
@app.post("/api/upload", dependencies=[Depends(require_api_key)])
async def upload_video(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No video file selected.")

    if not file.content_type or not file.content_type.startswith("video/"):
        raise HTTPException(status_code=400, detail="Please upload a valid video file.")

    original_filename = Path(file.filename).name
    extension = Path(original_filename).suffix.lower() or ".mp4"

    if extension not in settings.ALLOWED_VIDEO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported video format '{extension}'. Allowed: "
                f"{', '.join(sorted(settings.ALLOWED_VIDEO_EXTENSIONS))}"
            ),
        )

    unique_filename = f"{uuid.uuid4().hex}{extension}"
    destination = settings.UPLOAD_DIR / unique_filename

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    bytes_written = 0

    try:
        with destination.open("wb") as buffer:
            while chunk := await file.read(1024 * 1024):
                bytes_written += len(chunk)
                if bytes_written > max_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Video exceeds the {settings.MAX_UPLOAD_SIZE_MB}MB limit.",
                    )
                buffer.write(chunk)
    except HTTPException:
        destination.unlink(missing_ok=True)
        raise
    except Exception as error:
        destination.unlink(missing_ok=True)
        logger.exception("Upload failed for %s", original_filename)
        raise HTTPException(status_code=500, detail=f"Unable to save video: {error}") from error
    finally:
        await file.close()

    file_size_mb = round(bytes_written / (1024 * 1024), 2)
    logger.info("Uploaded %s -> %s (%.2f MB)", original_filename, unique_filename, file_size_mb)

    return {
        "success": True,
        "message": "Video uploaded successfully.",
        "original_filename": original_filename,
        "stored_filename": unique_filename,
        "file_size_mb": file_size_mb,
    }


# ---------------------------------------------------------------------------
# Analyze (async): create a job row and hand the pipeline to a background task
# ---------------------------------------------------------------------------
@app.post("/api/analyze", dependencies=[Depends(require_api_key)])
async def analyze_video(request: AnalysisRequest, background_tasks: BackgroundTasks):
    stored_filename = Path(request.video_filename).name
    feature = request.feature.strip().lower()

    if not is_valid_feature(feature):
        raise HTTPException(status_code=400, detail=f"Invalid feature: {feature}")

    video_path = settings.UPLOAD_DIR / stored_filename
    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Uploaded video not found.")

    if not settings.GEMINI_API_KEYS:
        raise HTTPException(
            status_code=503,
            detail="No AI Model API keys are configured on the server (.env).",
        )

    job = create_and_queue_job(
        original_filename=request.original_filename,
        stored_filename=stored_filename,
        feature=feature,
    )

    background_tasks.add_task(run_job, job["id"])
    logger.info("Job %s queued (feature=%s, video=%s)", job["id"], feature, stored_filename)

    return {"success": True, "job": job}


# ---------------------------------------------------------------------------
# Jobs / history
# ---------------------------------------------------------------------------
@app.get("/api/jobs/{job_id}")
async def get_job_status(job_id: str):
    job = database.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    return {"success": True, "job": job}


@app.get("/api/jobs")
async def list_jobs(limit: int = 50, feature: str | None = None, status: str | None = None):
    limit = max(1, min(limit, 200))
    jobs = database.list_jobs(limit=limit, feature=feature, status=status)
    return {"success": True, "count": len(jobs), "jobs": jobs}


# ---------------------------------------------------------------------------
# Live Face Recognition (synchronous -- no job queue).
# ---------------------------------------------------------------------------
@app.post("/api/live-search/reference", dependencies=[Depends(require_api_key)])
async def upload_live_reference(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No reference photo selected.")

    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Please upload a valid image file.")

    content = await file.read()
    max_bytes = settings.MAX_LIVE_REFERENCE_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Reference photo exceeds the {settings.MAX_LIVE_REFERENCE_SIZE_MB}MB limit.",
        )

    try:
        reference_id = live_search_manager.save_reference_image(file.filename, content)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    logger.info("Live-search reference uploaded (id=%s)", reference_id)
    return {"success": True, "reference_id": reference_id}


@app.delete("/api/live-search/reference/{reference_id}", dependencies=[Depends(require_api_key)])
async def delete_live_reference(reference_id: str):
    live_search_manager.delete_reference_image(reference_id)
    return {"success": True}


@app.post("/api/live-search/match", dependencies=[Depends(require_api_key)])
async def match_live_frame(
    reference_id: str = Form(...),
    frame: UploadFile = File(...),
):
    if not settings.GEMINI_API_KEYS:
        raise HTTPException(
            status_code=503,
            detail="No AI Model API keys are configured on the server (.env).",
        )

    frame_bytes = await frame.read()

    try:
        analysis = live_search_manager.match_live_frame(
            reference_id, frame.filename or "frame.jpg", frame_bytes
        )
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except (GeminiRequestError, AllApiKeysExhaustedError) as error:
        raise HTTPException(
            status_code=502, detail=f"AI Engine comparison failed: {error}"
        ) from error
    except Exception as error:
        logger.exception("Live-search match failed")
        raise HTTPException(status_code=500, detail=f"Live match failed: {error}") from error

    return {
        "success": True,
        "match_found": bool(analysis.get("match_found")),
        "confidence": analysis.get("confidence"),
        "face_visible_in_frame": analysis.get("face_visible_in_frame"),
        "location_in_frame": analysis.get("location_in_frame"),
        "analysis": analysis,
    }


# ---------------------------------------------------------------------------
# Evidence frames
# ---------------------------------------------------------------------------
@app.get("/api/frames/{job_id}/{frame_filename}")
async def get_frame(job_id: str, frame_filename: str):
    job_id = Path(job_id).name
    frame_filename = Path(frame_filename).name

    frame_path = settings.FRAMES_DIR / job_id / frame_filename
    if not frame_path.exists():
        raise HTTPException(status_code=404, detail="Frame not found.")

    return FileResponse(frame_path)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("core.main:app", host=settings.HOST, port=settings.PORT, reload=settings.DEBUG)
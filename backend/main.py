from __future__ import annotations

"""
FastAPI backend — Phase 3
Wraps the scraper, analyzer, and generator into REST endpoints.
"""

import os
import uuid
from pathlib import Path
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.config import DATA_DIR, THUMBNAILS_DIR, GENERATED_DIR
from backend.job_store import load_job, load_jobs, save_job
from backend.pipeline import analyze_channel_pipeline, generate_thumbnail_pipeline, iterate_thumbnail_pipeline

app = FastAPI(title="ThumbGen AI", version="1.0.0")

# CORS — allow the Next.js frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve static files (thumbnails, generated images)
app.mount("/static/thumbnails", StaticFiles(directory=THUMBNAILS_DIR), name="thumbnails")
app.mount("/static/generated", StaticFiles(directory=GENERATED_DIR), name="generated")

# In-memory cache backed by data/jobs/*.json so refresh/restart can recover.
jobs: dict[str, dict] = load_jobs()


def _persist_job(job_id: str) -> None:
    if job_id in jobs:
        save_job(job_id, jobs[job_id])


def _update_job(job_id: str, **fields):
    jobs.setdefault(job_id, {})
    jobs[job_id].update(fields)
    _persist_job(job_id)


# ─── Request/Response Models ──────────────────────────────────

class AnalyzeRequest(BaseModel):
    channel_url: str
    video_count: int = 10

class GenerateRequest(BaseModel):
    channel_username: str = ""
    transcript: str
    video_title: str = ""
    session_id: str = ""
    analysis_job_id: str = ""
    youtuber_face_url: str = ""
    guest_face_url: str = ""
    character_references: list[dict] = []
    style_reference_paths: list[str] = []
    topic_reference_paths: list[str] = []
    render_text_in_model: bool = True

class IterateRequest(BaseModel):
    image_path: str
    feedback: str

class FeedbackRequest(BaseModel):
    session_id: str
    rating: int
    notes: str = ""
    tags: list[str] = []


# ─── Background task runners ─────────────────────────────────

def _run_analysis(job_id: str, channel_url: str, video_count: int):
    """Background task: scrape + analyze."""
    try:
        _update_job(job_id, status="scraping")
        result = analyze_channel_pipeline(channel_url, video_count=video_count, job_id=job_id)
        _update_job(
            job_id,
            status="complete",
            channel_id=result["channel_id"],
            channel_name=result.get("channel_name", ""),
            videos=result["videos"],
            style_profile=result["style_profile"],
            profile_path=result["profile_path"],
        )

    except Exception as e:
        _update_job(job_id, status="error", error=str(e))


# ─── API Endpoints ───────────────────────────────────────────

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "ThumbGen AI"}


@app.post("/api/analyze")
def analyze(req: AnalyzeRequest, background_tasks: BackgroundTasks):
    """
    Start channel analysis. Returns a job_id for polling.
    """
    job_id = str(uuid.uuid4())[:8]
    jobs[job_id] = {
        "status": "queued",
        "channel_url": req.channel_url,
        "video_count": req.video_count,
    }
    _persist_job(job_id)
    background_tasks.add_task(_run_analysis, job_id, req.channel_url, req.video_count)
    return {"job_id": job_id, "status": "queued"}


@app.get("/api/status/{job_id}")
def get_status(job_id: str):
    """
    Get the status of an analysis/generation job.
    """
    if job_id not in jobs:
        stored = load_job(job_id)
        if not stored:
            raise HTTPException(status_code=404, detail="Job not found")
        jobs[job_id] = stored
    return jobs[job_id]


def _run_generation(
    job_id: str,
    transcript: str,
    video_title: str,
    analysis_job_id: str = "",
    youtuber_face_url: str = "",
    guest_face_url: str = "",
    character_references: list[dict] | None = None,
    style_reference_paths: list[str] | None = None,
    topic_reference_paths: list[str] | None = None,
    render_text_in_model: bool = True,
):
    """Background task: the full graphic designer pipeline."""
    try:
        # Full pipeline: STUDY → DESIGN → CREATE → FINISH
        _update_job(job_id, status="designing")
        result = generate_thumbnail_pipeline(
            transcript=transcript,
            video_title=video_title,
            session_id=job_id,
            analysis_job_id=analysis_job_id,
            youtuber_face_url=youtuber_face_url,
            guest_face_url=guest_face_url,
            character_references=character_references,
            style_reference_paths=style_reference_paths,
            topic_reference_paths=topic_reference_paths,
            render_text_in_model=render_text_in_model,
        )

        if result["status"] == "failed":
            _update_job(
                job_id,
                status="error",
                error=result.get("error", "Generation failed"),
                creative_brief=result.get("creative_brief"),
                reference_manifest=result.get("reference_manifest"),
                learning_entry=result.get("learning_entry"),
            )
            return

        if result["status"] in {"prepared", "submitted"}:
            _update_job(
                job_id,
                status=result["status"],
                creative_brief=result.get("creative_brief"),
                visual_dna=result.get("visual_dna"),
                text_suggestions={"options": [result.get("text_overlay", {})]},
                higgsfield_package=result.get("higgsfield_package"),
                higgsfield_result=result.get("higgsfield_result"),
                reference_manifest=result.get("reference_manifest"),
                topic_reference_paths=result.get("topic_reference_paths"),
                orchestration_files=result.get("orchestration_files"),
                learning_entry=result.get("learning_entry"),
                message=result.get("message"),
            )
            return

        # Build the response
        base_rel = os.path.relpath(result["base_image"], GENERATED_DIR)
        final_rel = os.path.relpath(result["final_image"], GENERATED_DIR)
        text_overlay = result.get("text_overlay", {})
        brief = result.get("creative_brief", {})

        _update_job(
            job_id,
            status="complete",
            creative_brief=brief,
            visual_dna=result.get("visual_dna"),
            quality_report=result.get("quality_report"),
            reference_manifest=result.get("reference_manifest"),
            topic_reference_paths=result.get("topic_reference_paths"),
            orchestration_files=result.get("orchestration_files"),
            text_suggestions={"options": [text_overlay]} if text_overlay else None,
            learning_entry=result.get("learning_entry"),
            variations=[{
                "label": brief.get("concept", "AI Generated"),
                "base_image_url": f"/static/generated/{base_rel}",
                "final_image_url": f"/static/generated/{final_rel}",
                "base_image_path": result["base_image"],
                "final_image_path": result["final_image"],
                "text_suggestion": text_overlay,
                "text_placement": result.get("text_placement"),
                "quality_report": result.get("quality_report"),
            }],
        )

    except Exception as e:
        _update_job(job_id, status="error", error=str(e))


@app.post("/api/generate")
def generate(req: GenerateRequest, background_tasks: BackgroundTasks):
    """
    Start thumbnail generation as a background job. Returns job_id for polling.
    """
    profile_path = os.path.join(DATA_DIR, "style_profile.json")
    if not os.path.exists(profile_path):
        raise HTTPException(status_code=400, detail="No style profile found. Run /api/analyze first.")

    job_id = req.session_id or str(uuid.uuid4())[:8]
    jobs[job_id] = {
        "status": "queued",
        "type": "generate",
        "analysis_job_id": req.analysis_job_id,
        "channel_username": req.channel_username,
        "video_title": req.video_title,
        "character_references": req.character_references,
        "style_reference_paths": req.style_reference_paths,
        "topic_reference_paths": req.topic_reference_paths,
        "render_text_in_model": req.render_text_in_model,
        "text_suggestions": None,
        "variations": [],
    }
    _persist_job(job_id)
    background_tasks.add_task(
        _run_generation,
        job_id,
        req.transcript,
        req.video_title,
        req.analysis_job_id,
        req.youtuber_face_url,
        req.guest_face_url,
        req.character_references,
        req.style_reference_paths,
        req.topic_reference_paths,
        req.render_text_in_model,
    )
    return {"job_id": job_id, "status": "queued"}


@app.post("/api/iterate")
def iterate(req: IterateRequest):
    """
    Iterate on a previously generated thumbnail.
    """
    if not os.path.exists(req.image_path):
        raise HTTPException(status_code=400, detail=f"Image not found: {req.image_path}")

    profile_path = os.path.join(DATA_DIR, "style_profile.json")
    if not os.path.exists(profile_path):
        raise HTTPException(status_code=400, detail="No style profile found.")

    try:
        return iterate_thumbnail_pipeline(req.image_path, req.feedback, profile_path)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/feedback")
def feedback(req: FeedbackRequest):
    """
    Save human judgement into the local learning ledger.
    """
    if not req.session_id.strip():
        raise HTTPException(status_code=400, detail="session_id is required")
    if req.rating < 1 or req.rating > 5:
        raise HTTPException(status_code=400, detail="rating must be between 1 and 5")

    try:
        from backend.learning import append_human_feedback

        entry = append_human_feedback(
            session_id=req.session_id.strip(),
            rating=req.rating,
            notes=req.notes,
            tags=req.tags,
        )
        stored = jobs.get(req.session_id) or load_job(req.session_id)
        if stored:
            stored.setdefault("human_feedback", [])
            stored["human_feedback"].append(entry)
            jobs[req.session_id] = stored
            _persist_job(req.session_id)
        return {"status": "saved", "entry": entry}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/download/{filepath:path}")
def download(filepath: str):
    """Download a generated thumbnail."""
    directory = Path(GENERATED_DIR).resolve()
    full_path = (directory / filepath).resolve()
    if not full_path.is_relative_to(directory) or not full_path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(full_path, media_type="image/png", filename=os.path.basename(full_path))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

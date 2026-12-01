from __future__ import annotations

"""Shared orchestration layer used by FastAPI, CLI, and MCP tools."""

import json
import os
import uuid
from pathlib import Path
from typing import Any

from backend.analyzer import analyze_channel
from backend.config import DATA_DIR, GENERATED_DIR, THUMBNAILS_DIR
from backend.generator import generate_thumbnail, iterate_thumbnail
from backend.scraper import scrape_channel


def _write_json(path: str | Path, payload: Any) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(payload, f, indent=2)


def _load_json(path: str | Path) -> dict:
    with open(path) as f:
        return json.load(f)


def build_video_meta(videos: list[dict]) -> list[dict]:
    videos_meta = []
    for video in videos:
        thumb_filename = f"{video['id']}.jpg" if video.get("thumbnail_path") else None
        videos_meta.append({
            "id": video["id"],
            "title": video["title"],
            "views": video.get("views", ""),
            "published": video.get("published", ""),
            "thumbnail_url": f"/static/thumbnails/{thumb_filename}" if thumb_filename else None,
            "thumbnail_path": video.get("thumbnail_path"),
            "thumbnail_source_url": video.get("thumbnail_source_url"),
            "has_transcript": bool(video.get("transcript")),
        })
    return videos_meta


def analyze_channel_pipeline(channel_url: str, video_count: int = 10, job_id: str | None = None) -> dict:
    job_id = job_id or str(uuid.uuid4())[:8]
    scraped = scrape_channel(channel_url, limit=video_count)

    meta = {
        "channel_name": scraped.get("channel_name", ""),
        "channel_id": scraped["channel_id"],
        "channel_url": channel_url,
        "avatar_url": scraped.get("avatar_url"),
    }
    _write_json(Path(DATA_DIR) / "channel_meta.json", meta)

    scraped_export = {
        "channel_id": scraped["channel_id"],
        "channel_url": scraped["channel_url"],
        "channel_name": scraped.get("channel_name", ""),
        "videos": build_video_meta(scraped["videos"]),
    }
    _write_json(Path(DATA_DIR) / "scraped_data.json", scraped_export)

    videos_with_thumbs = [v for v in scraped["videos"] if v.get("thumbnail_path")]
    if not videos_with_thumbs:
        raise RuntimeError("No thumbnails downloaded. Cannot analyze channel style.")

    style_profile = analyze_channel(videos_with_thumbs)
    profile_path = Path(DATA_DIR) / f"style_profile_{job_id}.json"
    default_path = Path(DATA_DIR) / "style_profile.json"
    _write_json(profile_path, style_profile)
    _write_json(default_path, style_profile)

    return {
        "job_id": job_id,
        "channel_id": scraped["channel_id"],
        "channel_url": channel_url,
        "channel_name": scraped.get("channel_name", ""),
        "videos": build_video_meta(scraped["videos"]),
        "style_profile": style_profile,
        "profile_path": str(profile_path),
    }


def get_reference_thumbnails(limit: int = 10) -> tuple[list[str], list[str]]:
    if not os.path.exists(THUMBNAILS_DIR):
        return [], []

    thumb_files = sorted(
        [f for f in os.listdir(THUMBNAILS_DIR) if f.lower().endswith((".jpg", ".jpeg", ".png"))],
        key=lambda x: os.path.getmtime(os.path.join(THUMBNAILS_DIR, x)),
        reverse=True,
    )[:limit]

    paths = [os.path.join(THUMBNAILS_DIR, f) for f in thumb_files]
    source_by_id = {}
    scraped_path = Path(DATA_DIR) / "scraped_data.json"
    if scraped_path.exists():
        try:
            scraped_data = _load_json(scraped_path)
            source_by_id = {
                v["id"]: v.get("thumbnail_source_url")
                for v in scraped_data.get("videos", [])
                if v.get("id") and v.get("thumbnail_source_url")
            }
        except Exception:
            source_by_id = {}

    public_urls = []
    for filename in thumb_files:
        video_id = os.path.splitext(filename)[0]
        public_urls.append(source_by_id.get(video_id) or f"https://img.youtube.com/vi/{video_id}/maxresdefault.jpg")
    return paths, public_urls


def load_default_style_profile(profile_path: str | None = None) -> dict:
    path = profile_path or os.path.join(DATA_DIR, "style_profile.json")
    if not os.path.exists(path):
        raise RuntimeError("No style profile found. Run channel analysis first.")
    return _load_json(path)


def load_channel_name() -> str:
    meta_path = os.path.join(DATA_DIR, "channel_meta.json")
    if not os.path.exists(meta_path):
        return ""
    return _load_json(meta_path).get("channel_name", "")


def load_channel_meta() -> dict:
    meta_path = os.path.join(DATA_DIR, "channel_meta.json")
    if not os.path.exists(meta_path):
        return {}
    return _load_json(meta_path)


def generate_thumbnail_pipeline(
    transcript: str,
    video_title: str = "",
    session_id: str | None = None,
    youtuber_face_url: str = "",
    guest_face_url: str = "",
    profile_path: str | None = None,
    analysis_job_id: str | None = None,
    reference_limit: int = 10,
    quality_check: bool = True,
    provider: str = "higgsfield",
    run_higgsfield: bool = False,
    character_references: list[dict] | None = None,
    style_reference_paths: list[str] | None = None,
    topic_reference_paths: list[str] | None = None,
    render_text_in_model: bool = True,
    higgsfield_model: str | None = None,
    higgsfield_quality: str | None = None,
    higgsfield_resolution: str | None = None,
) -> dict:
    if not transcript.strip():
        raise ValueError("transcript is required.")

    session_id = session_id or str(uuid.uuid4())[:8]
    if not profile_path and analysis_job_id:
        candidate = os.path.join(DATA_DIR, f"style_profile_{analysis_job_id}.json")
        if os.path.exists(candidate):
            profile_path = candidate

    style_profile = load_default_style_profile(profile_path)
    ref_paths, ref_public_urls = get_reference_thumbnails(reference_limit)
    explicit_style_refs = [p for p in (style_reference_paths or []) if p and os.path.exists(p)]
    if explicit_style_refs:
        ref_paths = explicit_style_refs + [p for p in ref_paths if p not in explicit_style_refs]
    topic_references = []
    for index, path in enumerate(topic_reference_paths or [], start=1):
        if not path or not os.path.exists(path):
            continue
        label = Path(path).stem.replace("_", " ").strip() or f"topic {index}"
        topic_references.append({
            "id": f"topic_{index}_{Path(path).stem}",
            "role": "topic_reference",
            "label": label,
            "path": path,
            "usage": "topic",
            "priority": "medium",
        })
    channel_meta = load_channel_meta()
    if not youtuber_face_url:
        youtuber_face_url = channel_meta.get("avatar_url", "") or ""

    result = generate_thumbnail(
        style_profile=style_profile,
        transcript=transcript,
        video_title=video_title,
        reference_thumbnail_paths=ref_paths,
        reference_public_urls=ref_public_urls,
        session_id=session_id,
        channel_name=channel_meta.get("channel_name", ""),
        youtuber_face_url=youtuber_face_url,
        guest_face_url=guest_face_url,
        quality_check=quality_check,
        provider=provider,
        run_higgsfield=run_higgsfield,
        character_references=character_references,
        topic_references=topic_references,
        render_text_in_model=render_text_in_model,
        higgsfield_model=higgsfield_model,
        higgsfield_quality=higgsfield_quality,
        higgsfield_resolution=higgsfield_resolution,
    )

    result["session_id"] = session_id
    result["reference_thumbnail_paths"] = ref_paths
    result["reference_public_urls"] = ref_public_urls
    result["topic_reference_paths"] = [ref["path"] for ref in topic_references]
    return result


def iterate_thumbnail_pipeline(image_path: str, feedback: str, profile_path: str | None = None) -> dict:
    if not os.path.exists(image_path):
        raise FileNotFoundError(f"Image not found: {image_path}")
    if not feedback.strip():
        raise ValueError("feedback is required.")

    style_profile = load_default_style_profile(profile_path)
    result_path = iterate_thumbnail(image_path, feedback, style_profile)
    if not result_path:
        raise RuntimeError("Iteration failed.")

    result_rel = os.path.relpath(result_path, GENERATED_DIR)
    return {
        "image_path": result_path,
        "image_url": f"/static/generated/{result_rel}",
    }


def list_generated_sessions(limit: int = 10) -> list[dict]:
    root = Path(GENERATED_DIR)
    if not root.exists():
        return []

    sessions = []
    for path in sorted(root.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if not path.is_dir():
            continue
        sessions.append({
            "session_id": path.name,
            "updated_at": path.stat().st_mtime,
            "base_image": str(path / "thumbnail_base.png") if (path / "thumbnail_base.png").exists() else None,
            "final_image": str(path / "thumbnail_final.png") if (path / "thumbnail_final.png").exists() else None,
            "quality_report": str(path / "quality_report.json") if (path / "quality_report.json").exists() else None,
        })
        if len(sessions) >= limit:
            break
    return sessions

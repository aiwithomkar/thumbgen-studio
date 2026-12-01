#!/usr/bin/env python3
from __future__ import annotations

"""MCP server exposing ThumbGen AI as agent-callable tools."""

import contextlib
import json
import sys
from pathlib import Path
from typing import Any

try:
    from mcp.server.fastmcp import FastMCP
except ImportError as exc:  # pragma: no cover - import guard for local setup
    print("Install the supported MCP SDK with: pip install -r requirements.txt", file=sys.stderr)
    raise SystemExit(1) from exc

from backend.config import DATA_DIR
from backend.pipeline import (
    analyze_channel_pipeline,
    generate_thumbnail_pipeline,
    iterate_thumbnail_pipeline,
    list_generated_sessions,
    load_default_style_profile,
)
from backend.orchestration import parse_character_reference

mcp = FastMCP("thumbgen-ai")


def _json(payload: Any) -> str:
    return json.dumps(payload, indent=2)


def _run_with_stderr_logs(fn, *args, **kwargs):
    # Existing pipeline code prints progress. For stdio MCP, stdout is reserved
    # for JSON-RPC, so all progress output must be redirected to stderr.
    with contextlib.redirect_stdout(sys.stderr):
        return fn(*args, **kwargs)


@mcp.tool()
def analyze_channel_style(channel_url: str, video_count: int = 10) -> str:
    """Scrape a YouTube channel and build the latest style profile JSON."""
    result = _run_with_stderr_logs(analyze_channel_pipeline, channel_url, video_count)
    return _json({
        "channel_id": result["channel_id"],
        "channel_name": result.get("channel_name", ""),
        "profile_path": result["profile_path"],
        "video_count": len(result.get("videos", [])),
        "style_profile": result["style_profile"],
    })


@mcp.tool()
def generate_thumbnail(
    transcript: str,
    video_title: str = "",
    session_id: str = "",
    analysis_job_id: str = "",
    character_refs: list[str] | None = None,
    style_refs: list[str] | None = None,
    topic_refs: list[str] | None = None,
    youtuber_face_url: str = "",
    guest_face_url: str = "",
    run_higgsfield: bool = False,
    quality_check: bool = True,
    render_text_in_model: bool = True,
) -> str:
    """Prepare or run a Higgsfield CLI thumbnail job from the saved style profile."""
    parsed_refs = [parse_character_reference(ref) for ref in (character_refs or [])]
    result = _run_with_stderr_logs(
        generate_thumbnail_pipeline,
        transcript=transcript,
        video_title=video_title,
        session_id=session_id or None,
        analysis_job_id=analysis_job_id or None,
        youtuber_face_url=youtuber_face_url,
        guest_face_url=guest_face_url,
        character_references=parsed_refs,
        style_reference_paths=style_refs or [],
        topic_reference_paths=topic_refs or [],
        render_text_in_model=render_text_in_model,
        provider="higgsfield",
        run_higgsfield=run_higgsfield,
        quality_check=quality_check,
    )
    return _json({
        "status": result.get("status"),
        "session_id": result.get("session_id"),
        "base_image": result.get("base_image"),
        "final_image": result.get("final_image"),
        "creative_brief": result.get("creative_brief"),
        "text_overlay": result.get("text_overlay"),
        "reference_manifest": result.get("reference_manifest"),
        "topic_reference_paths": result.get("topic_reference_paths"),
        "quality_report": result.get("quality_report"),
        "higgsfield_package": result.get("higgsfield_package"),
        "error": result.get("error"),
    })


@mcp.tool()
def iterate_generated_thumbnail(image_path: str, feedback: str) -> str:
    """Regenerate a previous thumbnail image with plain-English feedback."""
    result = _run_with_stderr_logs(iterate_thumbnail_pipeline, image_path, feedback)
    return _json(result)


@mcp.tool()
def get_current_style_profile() -> str:
    """Return the currently saved default channel style profile."""
    profile = load_default_style_profile()
    return _json({
        "profile_path": str(Path(DATA_DIR) / "style_profile.json"),
        "style_profile": profile,
    })


@mcp.tool()
def list_thumbnail_generations(limit: int = 10) -> str:
    """List recently generated thumbnail sessions and output file paths."""
    return _json(list_generated_sessions(limit))


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()

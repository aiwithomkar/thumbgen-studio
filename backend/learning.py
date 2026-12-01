from __future__ import annotations

"""Local learning ledger for generation quality and prompt evolution."""

import json
import time
from collections import Counter
from pathlib import Path
from typing import Any

from backend.config import DATA_DIR

LEARNING_DIR = Path(DATA_DIR) / "learnings"
LEDGER_PATH = LEARNING_DIR / "generation_ledger.jsonl"


def _safe_get(payload: dict[str, Any], *keys: str, default: Any = None) -> Any:
    value: Any = payload
    for key in keys:
        if not isinstance(value, dict):
            return default
        value = value.get(key)
    return value if value is not None else default


def _reference_counts(reference_manifest: dict[str, Any] | None) -> dict[str, int]:
    counter: Counter[str] = Counter()
    for ref in (reference_manifest or {}).get("references", []):
        counter[str(ref.get("usage") or "reference")] += 1
    return dict(counter)


def _infer_lessons(result: dict[str, Any]) -> tuple[list[str], list[str]]:
    lessons: list[str] = []
    next_actions: list[str] = []
    creative_brief = result.get("creative_brief") or {}
    quality_report = result.get("quality_report") or {}
    reference_manifest = result.get("reference_manifest") or {}
    text_generation = creative_brief.get("text_generation") or {}
    refs = reference_manifest.get("references", [])

    if text_generation.get("mode") == "model_text":
        exact_text = text_generation.get("exact_text") or (creative_brief.get("text_overlay") or {}).get("primary_text")
        lessons.append(f"Model-text mode used; verify exact rendered headline: {exact_text or 'unknown'}.")
    else:
        lessons.append("Text-free/local-overlay mode used; compare against model-text outputs before making it default.")

    if any(ref.get("usage") == "topic" for ref in refs):
        lessons.append("Topic-world references were attached; keep them after identity/style refs to ground maps, places, objects, and symbols.")
    else:
        next_actions.append("Add topic-world references for factual/geopolitical/business thumbnails before generation.")

    if all(str(ref.get("prompt_handle", "")).startswith("@image ") for ref in refs):
        lessons.append("@image handles are present in the manifest and prompt package; preserve exact CLI image order.")
    else:
        next_actions.append("Regenerate manifest with @image handles before running Higgsfield.")

    overall = quality_report.get("overall_score")
    if isinstance(overall, (int, float)):
        if overall >= 88:
            lessons.append("Quality score is near upload-ready; prioritize small identity/style corrections over full prompt rewrite.")
        elif overall >= 80:
            lessons.append("Quality score is promising but still needs manual identity/style approval.")
            next_actions.append("Collect human rating for face likeness, channel style match, and text accuracy.")
        else:
            lessons.append("Quality score is below target; do not generalize this prompt as a winning pattern.")
            next_actions.append("Run a targeted prompt revision before spending another generation.")

    for issue in quality_report.get("issues") or []:
        if isinstance(issue, str) and issue.strip():
            lessons.append(f"Observed issue: {issue.strip()}")

    recommended_fix = quality_report.get("recommended_fix")
    if isinstance(recommended_fix, str) and recommended_fix.strip():
        next_actions.append(recommended_fix.strip())

    if not lessons:
        lessons.append("Generation logged without QA; manual review is required before weekly prompt updates.")
    if not next_actions:
        next_actions.append("Review final PNG manually and add a human feedback rating if this is a production candidate.")

    return lessons, next_actions


def build_learning_entry(session_id: str, result: dict[str, Any], stage: str = "generation") -> dict[str, Any]:
    creative_brief = result.get("creative_brief") or {}
    quality_report = result.get("quality_report") or {}
    reference_manifest = result.get("reference_manifest") or {}
    package = result.get("higgsfield_package") or {}
    prompt = package.get("prompt") or ""
    lessons, next_actions = _infer_lessons(result)

    return {
        "version": 1,
        "created_at": time.time(),
        "stage": stage,
        "session_id": session_id,
        "status": result.get("status"),
        "provider": result.get("provider"),
        "channel_name": _safe_get(result, "visual_dna", "channel_name", default=""),
        "selected_format": creative_brief.get("selected_format"),
        "concept": creative_brief.get("concept"),
        "text_mode": _safe_get(creative_brief, "text_generation", "mode", default="unknown"),
        "exact_text": _safe_get(creative_brief, "text_generation", "exact_text", default=(creative_brief.get("text_overlay") or {}).get("primary_text")),
        "reference_counts": _reference_counts(reference_manifest),
        "reference_order": reference_manifest.get("reference_order", []),
        "prompt_features": {
            "uses_image_handles": "@image 1" in prompt,
            "prompt_length_chars": len(prompt),
            "model": package.get("model"),
            "aspect_ratio": package.get("aspect_ratio"),
        },
        "quality": {
            "overall_score": quality_report.get("overall_score"),
            "style_match_score": quality_report.get("style_match_score"),
            "composition_score": quality_report.get("composition_score"),
            "subject_quality_score": quality_report.get("subject_quality_score"),
            "text_readability_score": quality_report.get("text_readability_score"),
            "youtube_readiness_score": quality_report.get("youtube_readiness_score"),
            "best_use": quality_report.get("best_use"),
        },
        "lessons": lessons,
        "next_actions": next_actions,
        "artifact_paths": {
            "base_image": result.get("base_image"),
            "final_image": result.get("final_image"),
            "prompt_path": package.get("prompt_path"),
            "reference_manifest_path": _safe_get(result, "orchestration_files", "reference_manifest_path"),
            "quality_report_path": str(Path(DATA_DIR) / "generated" / session_id / "quality_report.json"),
        },
    }


def record_generation_learning(session_id: str, result: dict[str, Any], output_dir: str | Path, stage: str = "generation") -> dict[str, Any]:
    LEARNING_DIR.mkdir(parents=True, exist_ok=True)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    entry = build_learning_entry(session_id, result, stage=stage)
    with open(LEDGER_PATH, "a") as f:
        f.write(json.dumps(entry, sort_keys=True) + "\n")
    with open(output_path / "learning_entry.json", "w") as f:
        json.dump(entry, f, indent=2)
    return entry


def append_human_feedback(
    session_id: str,
    rating: int,
    notes: str = "",
    tags: list[str] | None = None,
) -> dict[str, Any]:
    LEARNING_DIR.mkdir(parents=True, exist_ok=True)
    entry = {
        "version": 1,
        "created_at": time.time(),
        "stage": "human_feedback",
        "session_id": session_id,
        "rating": max(1, min(5, int(rating))),
        "notes": notes.strip(),
        "tags": tags or [],
    }
    with open(LEDGER_PATH, "a") as f:
        f.write(json.dumps(entry, sort_keys=True) + "\n")
    return entry

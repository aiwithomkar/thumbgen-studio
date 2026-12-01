from __future__ import annotations

"""Reference-aware orchestration contracts for thumbnail generation."""

import json
import os
import re
from pathlib import Path
from typing import Any


AGENT_STACK = [
    {
        "id": "channel_archaeologist",
        "role": "Find the channel's current thumbnail design system from recent uploads.",
        "output": ["channel_format", "style_invariants", "format_variants", "weak_signals"],
    },
    {
        "id": "character_librarian",
        "role": "Build and protect the identity registry for the host, co-hosts, guests, and recurring subjects.",
        "output": ["reference_manifest", "identity_rules", "missing_reference_risks"],
    },
    {
        "id": "format_strategist",
        "role": "Classify the video and choose the right thumbnail format for the channel and topic.",
        "output": ["selected_format", "layout_template", "content_to_style_mapping"],
    },
    {
        "id": "creative_director",
        "role": "Write the visual concept and emotion direction without drifting away from the channel's brand.",
        "output": ["concept", "emotional_hook", "image_prompt", "text_overlay"],
    },
    {
        "id": "prompt_director",
        "role": "Convert the creative brief into a Higgsfield-ready prompt with reference ordering, topic references, and typography rules.",
        "output": ["higgsfield_prompt", "reference_order", "typography_rule", "topic_reference_rule"],
    },
    {
        "id": "typography_designer",
        "role": "Choose model-rendered typography by default, with deterministic local overlay only as a repair fallback.",
        "output": ["headline_text", "font_style", "stroke_backplate", "fallback_overlay"],
    },
    {
        "id": "qa_critic",
        "role": "Score the result against style match, face consistency, mobile readability, and YouTube readiness.",
        "output": ["quality_report", "recommended_fix"],
    },
]


YOUTUBE_FORMAT_TAXONOMY = {
    "podcast_interview": {
        "signals": ["two-shot", "guest face", "host face", "studio", "microphone", "serious expression"],
        "layout": "host/guest split or guest-dominant portrait with bold topic text",
        "risks": ["generic guest face", "too much text", "copying podcast frame instead of designing thumbnail"],
    },
    "solo_talking_head": {
        "signals": ["host face", "commentary", "reaction", "single presenter"],
        "layout": "host large on one third, topic object/person on opposite side, clean text zone",
        "risks": ["invented host identity", "weak expression", "flat background"],
    },
    "news_geopolitics": {
        "signals": ["political figures", "maps", "flags", "war/news topic", "urgent text"],
        "layout": "host or figure cutout plus scene/map/flag collage, high contrast headline zone",
        "risks": ["messy collage", "wrong public figure likeness", "sensational elements off-brand"],
    },
    "tech_review": {
        "signals": ["product", "device", "review", "comparison", "setup"],
        "layout": "product hero, creator expression, crisp modern background, minimal text",
        "risks": ["fake product details", "too cinematic instead of clean", "text crowding product"],
    },
    "education_tutorial": {
        "signals": ["how to", "lesson", "explainer", "step by step", "screen or diagram"],
        "layout": "simple visual metaphor or result-state, readable label, restrained expression",
        "risks": ["clickbait energy mismatch", "overdesigned background", "unreadable UI details"],
    },
    "challenge_entertainment": {
        "signals": ["challenge", "extreme", "surprise", "reaction", "money", "stunt"],
        "layout": "large exaggerated face, object/stakes visible, saturated contrast, 2-4 word text",
        "risks": ["underpowered expression", "too many props", "generic stock composition"],
    },
    "faceless_essay": {
        "signals": ["no recurring host", "documentary", "essay", "mystery", "cinematic scene"],
        "layout": "strong symbolic scene, no invented human host, typography carries the hook",
        "risks": ["adding a fake presenter", "unclear focal subject", "low contrast at mobile size"],
    },
}


REFERENCE_PROMPT_RULES = """Reference handling rules:
- The prompt handle for each attached image is @image N, where N matches the exact CLI --image order.
- Identity references come first and are used only for face, body, hair, wardrobe, and likeness consistency.
- Style thumbnails come after identity references and are used only for composition, palette, crop, typography style, energy, and graphic language.
- Topic-world references come after style thumbnails and are used only for factual visual grounding: maps, architecture, flags, charts, locations, objects, and symbols.
- Never copy a previous thumbnail; generate a new thumbnail that belongs to the same channel.
- If multiple people are present, preserve role separation: host remains host, guest remains guest, subject remains subject.
- If a required person has no identity reference, mark the risk and avoid pretending the face is exact.
- Text handling is job-specific: in model_text mode render only the exact requested headline; in text_free mode leave a clean headline zone for local repair.
- The channel-owned show mark may be recreated only when the creative brief explicitly asks for it; never copy sponsor marks or third-party logos.
- Never copy old thumbnail titles, sponsor marks, watermarks, UI, captions, or unrelated labels from any reference image."""


def slugify(value: str) -> str:
    value = value.lower().strip()
    value = re.sub(r"[^a-z0-9]+", "_", value)
    return value.strip("_") or "reference"


def parse_character_reference(raw: str) -> dict[str, str]:
    """
    Parse ROLE=PATH or ROLE:LABEL=PATH into a reference asset.
    Examples:
      host=/path/me.jpg
      guest:macron=/path/macron.jpg
      subject:product=/path/product.png
    """
    if "=" not in raw:
        raise ValueError(f"Character reference must be ROLE=PATH or ROLE:LABEL=PATH: {raw}")
    left, path = raw.split("=", 1)
    if ":" in left:
        role, label = left.split(":", 1)
    else:
        role, label = left, left
    role = slugify(role)
    label = label.strip() or role
    return {
        "id": f"{role}_{slugify(label)}",
        "role": role,
        "label": label,
        "path": path,
        "usage": "identity" if role in {"host", "guest", "cohost", "person", "subject"} else "reference",
        "priority": "high",
    }


def build_reference_manifest(
    thumbnail_paths: list[str],
    character_references: list[dict[str, Any]] | None = None,
    topic_references: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    refs: list[dict[str, Any]] = []
    for ref in character_references or []:
        if ref.get("path"):
            refs.append({
                "id": ref.get("id") or f"{ref.get('role', 'person')}_{len(refs) + 1}",
                "role": ref.get("role", "person"),
                "label": ref.get("label", ref.get("role", "person")),
                "path": ref["path"],
                "usage": ref.get("usage", "identity"),
                "priority": ref.get("priority", "high"),
                "prompt_instruction": f"Use as exact {ref.get('role', 'person')} identity reference.",
            })

    for index, path in enumerate(thumbnail_paths, start=1):
        if not path:
            continue
        video_id = os.path.splitext(os.path.basename(path))[0]
        refs.append({
            "id": f"style_thumbnail_{video_id}",
            "role": "style_thumbnail",
            "label": f"Recent thumbnail {index}",
            "path": path,
            "usage": "style",
            "priority": "medium",
            "prompt_instruction": "Use for channel layout, color, typography zone, subject crop, and energy only.",
        })

    for ref in topic_references or []:
        path = ref.get("path")
        if not path:
            continue
        role = ref.get("role", "topic_reference")
        label = ref.get("label", role)
        refs.append({
            "id": ref.get("id") or f"{slugify(role)}_{slugify(label)}",
            "role": role,
            "label": label,
            "path": path,
            "usage": ref.get("usage", "topic"),
            "priority": ref.get("priority", "medium"),
            "source_url": ref.get("source_url"),
            "license": ref.get("license"),
            "prompt_instruction": ref.get("prompt_instruction")
            or "Use as topic-world grounding for maps, architecture, symbols, and atmosphere; stylize it into the thumbnail and do not copy labels, logos, or captions.",
        })

    for index, ref in enumerate(refs, start=1):
        ref["image_index"] = index
        ref["prompt_handle"] = f"@image {index}"

    return {
        "version": 1,
        "reference_order": [ref["id"] for ref in refs],
        "references": refs,
        "rules": REFERENCE_PROMPT_RULES,
    }


def reference_paths_from_manifest(manifest: dict[str, Any]) -> list[str]:
    paths = []
    for ref in manifest.get("references", []):
        path = ref.get("path")
        if path and os.path.exists(path):
            paths.append(path)
    return paths


def summarize_reference_manifest(manifest: dict[str, Any]) -> str:
    lines = ["Attached reference order and roles. Use the @image N handle exactly as mapped below:"]
    for index, ref in enumerate(manifest.get("references", []), start=1):
        handle = ref.get("prompt_handle") or f"@image {index}"
        usage = ref.get("usage", "reference")
        role = ref.get("role", "reference")
        if usage == "identity":
            instruction = f"use only as the {role} identity anchor"
        elif usage == "style":
            instruction = "use only for layout, palette, crop, typography style, and channel visual language"
        elif usage == "topic":
            instruction = "use only for factual topic-world grounding, maps, architecture, objects, and symbols"
        else:
            instruction = "use as a visual reference only"
        lines.append(
            f"{index}. {handle} — role={role}, usage={usage}; {instruction}."
        )
    lines.append(REFERENCE_PROMPT_RULES)
    return "\n".join(lines)


def write_orchestration_files(output_dir: str, manifest: dict[str, Any]) -> dict[str, str]:
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    manifest_path = Path(output_dir) / "reference_manifest.json"
    agent_plan_path = Path(output_dir) / "agent_orchestration.json"

    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)
    with open(agent_plan_path, "w") as f:
        json.dump({
            "version": 1,
            "agent_stack": AGENT_STACK,
            "youtube_format_taxonomy": YOUTUBE_FORMAT_TAXONOMY,
            "reference_manifest_path": str(manifest_path),
        }, f, indent=2)

    return {
        "reference_manifest_path": str(manifest_path),
        "agent_orchestration_path": str(agent_plan_path),
    }

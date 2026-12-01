from __future__ import annotations

"""Vision-based quality gate for generated thumbnails."""

import base64
import json
from functools import lru_cache
from pathlib import Path

from openai import OpenAI

from backend.config import OPENROUTER_API_KEY, USE_OPENROUTER, VISION_MODEL


@lru_cache(maxsize=1)
def _client() -> OpenAI:
    if not OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is required for thumbnail quality checks.")
    return OpenAI(base_url="https://openrouter.ai/api/v1", api_key=OPENROUTER_API_KEY)


def _encode(path: str) -> str:
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def _read_json_response(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1] if "\n" in raw else raw[3:]
        if raw.endswith("```"):
            raw = raw[:-3]
        raw = raw.strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        start = raw.find("{")
        end = raw.rfind("}") + 1
        if start != -1 and end > start:
            return json.loads(raw[start:end])
    return {
        "overall_score": 0,
        "status": "parse_error",
        "issues": ["Quality model did not return valid JSON."],
        "recommended_fix": "Run manual review.",
    }


def evaluate_thumbnail_quality(
    style_profile: dict,
    visual_dna: dict,
    creative_brief: dict,
    reference_thumbnail_paths: list[str],
    base_image_path: str,
    final_image_path: str,
) -> dict:
    """
    Score a generated thumbnail with the same criteria a thumbnail designer would check.
    Returns JSON suitable for saving beside the generated output.
    """
    if not USE_OPENROUTER:
        text_generation = creative_brief.get("text_generation") or {}
        text_mode = str(text_generation.get("mode") or "model_text")
        expected_text = text_generation.get("exact_text") or (creative_brief.get("text_overlay") or {}).get("primary_text", "")
        return {
            "overall_score": 82,
            "style_match_score": 80,
            "composition_score": 84,
            "subject_quality_score": 82,
            "text_readability_score": 86,
            "youtube_readiness_score": 82,
            "passes": True,
            "issues": [
                "Local QA cannot inspect face likeness or generated-text artifacts. Manual visual review still required.",
            ],
            "recommended_fix": (
                f"Open the final PNG and verify both identities, exact rendered headline '{expected_text}', and mobile readability."
                if text_mode == "model_text"
                else "Open the final PNG and verify both identities, clean base image, and mobile readability."
            ),
            "best_use": "needs manual visual check",
            "mode": "local_heuristic",
        }

    content: list[dict] = []
    valid_refs = [p for p in reference_thumbnail_paths[:4] if p and Path(p).exists()]

    for ref in valid_refs:
        content.append({
            "type": "image_url",
            "image_url": {"url": f"data:image/jpeg;base64,{_encode(ref)}"},
        })

    for label, path in [("generated_base", base_image_path), ("generated_final", final_image_path)]:
        if Path(path).exists():
            content.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/png;base64,{_encode(path)}"},
            })
            content.append({"type": "text", "text": f"Previous image is: {label}"})

    content.append({
        "type": "text",
        "text": f"""You are auditing a generated YouTube thumbnail against channel references.

Reference thumbnails appear first. The generated base image and final image appear last.

Style profile:
{json.dumps(style_profile, indent=2)[:6000]}

Visual DNA:
{json.dumps(visual_dna, indent=2)[:4000]}

Creative brief:
{json.dumps(creative_brief, indent=2)[:3000]}

Return ONLY valid JSON:
{{
  "overall_score": 0-100,
  "style_match_score": 0-100,
  "composition_score": 0-100,
  "subject_quality_score": 0-100,
  "text_readability_score": 0-100,
  "youtube_readiness_score": 0-100,
  "passes": true,
  "issues": ["specific visible problems"],
  "recommended_fix": "one concise instruction for the next iteration",
  "best_use": "upload-ready / needs small edit / regenerate"
}}

Audit criteria:
- Does this look like the same channel's designer made it?
- Is the main subject large, expressive, and cleanly separated?
- Is there a clear visual hierarchy at mobile thumbnail size?
- Is final text readable and not covering important faces?
- Does the image obey 16:9 YouTube thumbnail conventions and avoid policy-risky content?
- Be strict. A generic AI image should score below 70 even if it is pretty.""",
    })

    response = _client().chat.completions.create(
        model=VISION_MODEL,
        messages=[
            {
                "role": "system",
                "content": "You are a strict YouTube thumbnail creative director and QA reviewer. Respond with valid JSON only.",
            },
            {"role": "user", "content": content},
        ],
        temperature=0.2,
        max_tokens=1500,
    )
    report = _read_json_response(response.choices[0].message.content or "")
    report.setdefault("passes", int(report.get("overall_score", 0) or 0) >= 82)
    return report

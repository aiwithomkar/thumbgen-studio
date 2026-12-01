from __future__ import annotations

"""Helpers for preparing and optionally running Higgsfield CLI jobs."""

import json
import os
import re
import shlex
import subprocess
from pathlib import Path
from typing import Any

import requests

from backend.config import HIGGSFIELD_IMAGE_MODEL
from backend.orchestration import summarize_reference_manifest


PHOTO_REALISM_CLOSE = (
    "Photorealistic but graphic-designed YouTube thumbnail, composed like a finished editorial Photoshop thumbnail, "
    "real human skin with fine flattering pore texture, natural hair strands and flyaways, "
    "real fabric texture, strong cutout-style foreground-to-background separation, physically believable but deliberately edited light, "
    "crisp mobile-readable contrast, controlled shadows, polished collage depth, photographed elements composited by a professional designer. "
    "No raw podcast screenshot, no CGI, no plastic skin, no waxy AI render, no oversmoothed face, no sponsor logos, no unrelated watermark."
)


def _headline_lines(text_overlay: dict) -> list[dict[str, str]]:
    lines = text_overlay.get("lines")
    if isinstance(lines, list):
        clean_lines = []
        for line in lines:
            if not isinstance(line, dict):
                continue
            text = str(line.get("text", "")).strip()
            if text:
                clean_lines.append({
                    "text": text,
                    "color": str(line.get("color") or "").strip(),
                })
        if clean_lines:
            return clean_lines

    primary_text = str(text_overlay.get("primary_text") or "").strip()
    if not primary_text:
        return []
    return [{"text": primary_text, "color": str(text_overlay.get("text_color") or "").strip()}]


def _build_text_rule(creative_brief: dict, visual_dna: dict) -> str:
    text_generation = creative_brief.get("text_generation") or {}
    text_overlay = creative_brief.get("text_overlay") or {}
    mode = str(text_generation.get("mode") or "model_text").lower()
    text_zone = visual_dna.get("text_zone") or text_overlay.get("placement") or "large central headline zone"

    if mode == "text_free":
        return (
            f"Leave a clean high-contrast negative-space zone for later text overlay: {text_zone}. "
            "The generated image itself must contain no text, words, letters, numbers, UI, captions, logos, or watermarks."
        )

    headline_lines = _headline_lines(text_overlay)
    exact_text = str(text_generation.get("exact_text") or text_overlay.get("primary_text") or "").strip()
    line_text = "; ".join(
        f'line {index}: "{line["text"]}"' for index, line in enumerate(headline_lines, start=1)
    )
    color_text = "; ".join(
        f'{line["text"]}={line["color"]}' for line in headline_lines if line.get("color")
    )
    typography_prompt = str(text_generation.get("typography_prompt") or "").strip()
    fallback_prompt = (
        "Render the exact thumbnail headline inside the generated image. "
        f"Exact headline text: \"{exact_text}\". "
        f"Use these exact line breaks: {line_text}. "
        "Spelling, casing, punctuation, and word order must be exact. "
        "Use large all-caps condensed bold sans-serif display typography similar to Impact, Anton, or Bebas Neue; "
        "thick white stroke/backplate support, subtle black shadow, crisp edges, no warped letters. "
        "Place the headline in the main thumbnail text zone where it is readable at mobile size and does not cover faces. "
        "Render no other text, labels, captions, sponsor marks, copied reference words, third-party logos, UI, or watermark."
    )
    if color_text:
        fallback_prompt += f" Required headline colors: {color_text}."

    return typography_prompt or fallback_prompt


def build_higgsfield_thumbnail_prompt(
    creative_brief: dict,
    visual_dna: dict,
    reference_manifest: dict | None = None,
) -> str:
    """
    Convert the creative-director brief into a Higgsfield-friendly prompt.

    The image model receives reference images separately through --image args;
    the prompt focuses on composition, action, light, reference roles, and the
    selected typography mode.
    """
    image_prompt = (creative_brief.get("image_prompt") or "").strip()
    reference_summary = summarize_reference_manifest(reference_manifest) if reference_manifest else ""

    prefix = (
        "A professional YouTube thumbnail frame designed from the attached channel reference thumbnails. "
        "Use identity references for exact people, style thumbnails for visual language, and topic references for factual visual grounding. "
        "Create a new original thumbnail for the described video, not a collage of the references. "
    )
    text_rule = _build_text_rule(creative_brief, visual_dna)

    prompt = "\n\n".join(part for part in [reference_summary, prefix, image_prompt, text_rule, PHOTO_REALISM_CLOSE] if part)
    return " ".join(prompt.split())


def build_higgsfield_command(
    prompt: str,
    reference_paths: list[str],
    model: str = HIGGSFIELD_IMAGE_MODEL,
    quality: str | None = None,
    resolution: str | None = None,
    wait: bool = False,
    output_json: bool = True,
    aspect_ratio: str = "16:9",
) -> list[str]:
    cmd = ["higgsfield"]
    if output_json:
        cmd.append("--json")
    cmd.extend(["generate", "create", model, "--prompt", prompt])
    for path in reference_paths:
        if os.path.exists(path):
            cmd.extend(["--image", path])
    cmd.extend(["--aspect_ratio", aspect_ratio])
    if quality:
        cmd.extend(["--quality", quality])
    if resolution:
        cmd.extend(["--resolution", resolution])
    if wait:
        cmd.append("--wait")
    return cmd


def write_higgsfield_package(
    output_dir: str,
    creative_brief: dict,
    visual_dna: dict,
    reference_thumbnail_paths: list[str],
    reference_manifest: dict | None = None,
    model: str = HIGGSFIELD_IMAGE_MODEL,
    quality: str | None = None,
    resolution: str | None = None,
) -> dict:
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    prompt = build_higgsfield_thumbnail_prompt(creative_brief, visual_dna, reference_manifest)
    prompt_path = os.path.join(output_dir, "higgsfield_prompt.txt")
    package_path = os.path.join(output_dir, "higgsfield_job.json")

    with open(prompt_path, "w") as f:
        f.write(prompt)

    if reference_manifest:
        from backend.orchestration import reference_paths_from_manifest

        refs = reference_paths_from_manifest(reference_manifest)
    else:
        refs = [p for p in reference_thumbnail_paths if p and os.path.exists(p)]
    aspect_ratio = "16:9"
    cmd = build_higgsfield_command(
        prompt,
        refs,
        model=model,
        quality=quality,
        resolution=resolution,
        aspect_ratio=aspect_ratio,
    )
    manual_cmd = (
        f"higgsfield generate create {shlex.quote(model)} --prompt \"$(cat {shlex.quote(prompt_path)})\" "
        + " ".join(f"--image {shlex.quote(path)}" for path in refs)
        + f" --aspect_ratio {shlex.quote(aspect_ratio)}"
        + (f" --quality {shlex.quote(quality)}" if quality else "")
        + (f" --resolution {shlex.quote(resolution)}" if resolution else "")
    ).strip()
    package = {
        "provider": "higgsfield_cli",
        "model": model,
        "quality": quality,
        "resolution": resolution,
        "aspect_ratio": aspect_ratio,
        "prompt_path": prompt_path,
        "prompt": prompt,
        "reference_images": refs,
        "reference_manifest": reference_manifest,
        "command": cmd,
        "shell_command": manual_cmd,
    }
    with open(package_path, "w") as f:
        json.dump(package, f, indent=2)
    return package


def run_higgsfield_package(package: dict, wait: bool = True) -> dict[str, Any]:
    prompt = package.get("prompt", "")
    refs = package.get("reference_images", [])
    model = package.get("model") or HIGGSFIELD_IMAGE_MODEL
    quality = package.get("quality")
    resolution = package.get("resolution")
    aspect_ratio = package.get("aspect_ratio") or "16:9"
    cmd = build_higgsfield_command(
        prompt,
        refs,
        model=model,
        quality=quality,
        resolution=resolution,
        wait=wait,
        output_json=True,
        aspect_ratio=aspect_ratio,
    )

    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    result: dict[str, Any] = {
        "command": cmd,
        "returncode": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    }
    try:
        result["json"] = json.loads(proc.stdout)
    except json.JSONDecodeError:
        result["json"] = None
    return result


def _walk_urls(value: Any) -> list[str]:
    urls: list[str] = []
    if isinstance(value, str):
        urls.extend(re.findall(r"https?://[^\s\"'<>]+", value))
    elif isinstance(value, dict):
        for child in value.values():
            urls.extend(_walk_urls(child))
    elif isinstance(value, list):
        for child in value:
            urls.extend(_walk_urls(child))
    return urls


def _walk_output_urls(value: Any) -> list[str]:
    urls: list[str] = []
    if isinstance(value, dict):
        for key, child in value.items():
            if key in {"result_url", "image_url", "output_url"} and isinstance(child, str) and child.strip():
                urls.append(child.strip())
            elif key in {"result", "results", "output", "outputs", "images"}:
                urls.extend(_walk_urls(child))
            else:
                urls.extend(_walk_output_urls(child))
    elif isinstance(value, list):
        for child in value:
            urls.extend(_walk_output_urls(child))
    return urls


def extract_first_image_url(result: dict[str, Any]) -> str | None:
    candidates = []
    if result.get("json") is not None:
        candidates.extend(_walk_output_urls(result["json"]))
    if not candidates:
        candidates.extend(_walk_output_urls(result.get("stdout", "")))

    for url in candidates:
        lowered = url.lower().rstrip(".,)")
        if any(ext in lowered for ext in [".png", ".jpg", ".jpeg", ".webp"]) or "image" in lowered:
            return url.rstrip(".,)")
    return candidates[0].rstrip(".,)") if candidates else None


def download_image(url: str, output_path: str) -> str:
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    resp = requests.get(url, timeout=60)
    resp.raise_for_status()
    with open(output_path, "wb") as f:
        f.write(resp.content)
    return output_path

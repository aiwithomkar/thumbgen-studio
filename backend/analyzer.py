from __future__ import annotations

"""
Analyzer module.

Default mode is local and deterministic so the CLI workflow does not depend on
OpenRouter. Set USE_OPENROUTER=1 to enable the previous vision-model analysis.
"""

import json
import base64
from functools import lru_cache
from pathlib import Path
from PIL import Image
from openai import OpenAI
from backend.config import OPENROUTER_API_KEY, USE_OPENROUTER, VISION_MODEL


@lru_cache(maxsize=1)
def get_openrouter_client() -> OpenAI:
    """Create the OpenRouter client lazily so imports work without API keys."""
    if not OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is required for thumbnail analysis and copy generation.")
    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=OPENROUTER_API_KEY,
    )

SYSTEM_PROMPT = """You are a YouTube thumbnail design analyst with 10 years of experience studying high-CTR thumbnail patterns. You think in terms of graphic design principles: visual hierarchy, color theory, composition grids, typography systems, and emotional psychology.

When you analyze thumbnails, you don't just describe what you see — you extract the DESIGN RULES that a graphic designer would need to recreate this exact style from scratch.

You ALWAYS respond with valid JSON only. No markdown, no explanation, no code fences. Just the JSON object."""

ANALYSIS_PROMPT = """I'm showing you the 10 most recent thumbnails from a YouTube channel, along with each video's title and transcript excerpt.

Your job: Reverse-engineer this channel's thumbnail design system.

Look at ALL thumbnails together. Find the PATTERNS — not the exceptions. What stays consistent? That's the style. What changes? That's the variable.

Return a JSON object with this EXACT structure:

{
  "channel_identity": {
    "overall_vibe": "One sentence. How would a designer describe this channel's visual brand?",
    "design_sophistication": "amateur / intermediate / professional / studio-grade",
    "consistency_score": 7
  },
  "color_system": {
    "primary_colors": ["#hex", "#hex", "#hex"],
    "accent_colors": ["#hex", "#hex"],
    "background_treatment": "dark moody / bright clean / gradient / scene-based / solid color",
    "saturation": "muted / natural / boosted / hyper-saturated",
    "contrast_approach": "high contrast with dark bg / medium contrast / low contrast pastel"
  },
  "subject_composition": {
    "has_human_subject": true,
    "subject_framing": "tight headshot / shoulders-up / waist-up / full body / no person",
    "subject_position": "left-third / center / right-third / varies",
    "subject_frame_percentage": "55%",
    "background_separation": "outline / glow / blur / cutout / none",
    "typical_camera_angle": "straight-on / slight low angle / high angle / dramatic tilt"
  },
  "facial_expression_system": {
    "primary_emotion": "the expression used most often",
    "emotion_intensity": "subtle / moderate / exaggerated / extreme",
    "mouth": "open / closed / smiling / yelling / O-shape",
    "eyes": "wide / squinting / looking at camera / looking at object / looking away",
    "emotion_map": [
      {"content_type": "e.g., challenge videos", "expression": "e.g., extreme shock, mouth wide open, eyes huge"}
    ]
  },
  "typography_system": {
    "uses_text_overlay": true,
    "word_count_range": "2-5 words",
    "text_role": "adds context / creates curiosity gap / names the topic / none",
    "font_characteristics": {
      "weight": "regular / bold / extra-bold / black",
      "style": "sans-serif / serif / handwritten / mixed",
      "case": "ALL CAPS / Title Case / lowercase",
      "estimated_font": "Impact / Montserrat / Bebas Neue / etc."
    },
    "text_colors": {
      "primary_text_color": "#FFFFFF",
      "has_outline": true,
      "outline_color": "#000000",
      "has_shadow": false,
      "has_gradient": false
    },
    "text_placement": {
      "primary_zone": "top-left / top-right / bottom-center / right-half / etc.",
      "relationship_to_subject": "beside face / above head / overlapping / opposite side"
    },
    "text_sizing": "fills ~20% of the frame"
  },
  "layout_grid": {
    "dominant_composition": "face-left-text-right / face-right-text-left / centered-subject / split-screen / text-dominant / collage",
    "uses_rule_of_thirds": true,
    "negative_space": "minimal / moderate / generous",
    "visual_flow": "eye goes to face first, then text, then background element"
  },
  "graphic_elements": {
    "uses_arrows": false,
    "uses_circles_or_highlights": false,
    "uses_emoji": false,
    "uses_borders_or_frames": false,
    "uses_before_after_split": false,
    "uses_brand_elements": "logo / watermark / recurring icon / none",
    "uses_image_effects": "glow / fire / lightning / sparkles / none",
    "other_recurring_elements": "describe anything else appearing in 3+ thumbnails"
  },
  "content_to_style_mapping": [
    {"content_type": "type of video", "style_adjustments": "how thumbnail style shifts for this type"}
  ],
  "generation_rules": {
    "must_include": ["list of elements in 8+ of 10 thumbnails"],
    "never_include": ["things this channel avoids"],
    "key_differentiator": "the ONE thing making these thumbnails recognizable"
  }
}

IMPORTANT:
- Base analysis on what you SEE, not assumptions.
- Colors must be actual hex codes from the thumbnails, not generic names.
- If no consistent pattern exists in an area, say so honestly.
- The generation_rules section is critical — it feeds the image generator."""


def encode_image(path: str) -> str:
    """Base64 encode an image file."""
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def _hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def _local_palette(paths: list[str], limit: int = 6) -> list[str]:
    swatches: list[tuple[int, int, int]] = []
    for path in paths[:8]:
        try:
            img = Image.open(path).convert("RGB")
            img.thumbnail((96, 96))
            colors = img.quantize(colors=5).convert("RGB").getcolors(maxcolors=96 * 96) or []
            colors = sorted(colors, reverse=True)
            for _, rgb in colors:
                if all(abs(rgb[i] - rgb[j]) < 8 for i in range(3) for j in range(i + 1, 3)):
                    continue
                swatches.append(rgb)
        except Exception:
            continue

    unique: list[tuple[int, int, int]] = []
    for rgb in swatches:
        if all(sum(abs(rgb[i] - other[i]) for i in range(3)) > 45 for other in unique):
            unique.append(rgb)
        if len(unique) >= limit:
            break
    return [_hex(rgb) for rgb in unique] or ["#111111", "#FFFFFF", "#FFCC33", "#D72638"]


def _local_style_profile(videos: list[dict]) -> dict:
    paths = [v["thumbnail_path"] for v in videos if v.get("thumbnail_path") and Path(v["thumbnail_path"]).exists()]
    titles = " ".join(v.get("title", "") for v in videos).lower()
    palette = _local_palette(paths)

    is_podcast = any(word in titles for word in ["podcast", "interview", "conversation", "guest", "founder", "ceo"])
    is_geopolitics = any(word in titles for word in ["india", "china", "modi", "war", "world", "power", "politics"])
    primary_format = "podcast_interview" if is_podcast else "news_geopolitics" if is_geopolitics else "solo_talking_head"

    return {
        "mode": "local_heuristic",
        "channel_identity": {
            "overall_vibe": "Creator-led YouTube thumbnail system inferred locally from downloaded thumbnails and titles.",
            "design_sophistication": "professional",
            "consistency_score": 7,
        },
        "channel_format": {
            "primary": primary_format,
            "secondary": ["news_geopolitics"] if primary_format == "podcast_interview" else [],
            "evidence": "Local inference from titles and available thumbnail assets.",
        },
        "color_system": {
            "primary_colors": palette[:3],
            "accent_colors": palette[3:5] or ["#FFD43B", "#D72638"],
            "background_treatment": "scene-based / studio / dark cinematic",
            "saturation": "natural boosted accents",
            "contrast_approach": "high contrast with readable subject separation",
        },
        "subject_composition": {
            "has_human_subject": True,
            "subject_framing": "waist-up / shoulders-up",
            "subject_position": "left-third / right-third split",
            "subject_frame_percentage": "55%",
            "background_separation": "soft cutout, rim separation, shallow depth",
            "typical_camera_angle": "straight-on podcast framing",
        },
        "facial_expression_system": {
            "primary_emotion": "serious curiosity",
            "emotion_intensity": "moderate",
            "mouth": "closed or slight smile",
            "eyes": "focused toward guest or camera",
            "emotion_map": [
                {"content_type": "podcast_interview", "expression": "host listening, guest authoritative"},
                {"content_type": "geopolitics", "expression": "serious, analytical, high-stakes"},
            ],
        },
        "typography_system": {
            "uses_text_overlay": True,
            "word_count_range": "2-4 words",
            "text_role": "compresses the strongest topic conflict",
            "font_characteristics": {
                "weight": "black",
                "style": "sans-serif",
                "case": "ALL CAPS",
                "estimated_font": "Impact / condensed bold sans",
            },
            "text_colors": {
                "primary_text_color": "#FFD43B",
                "has_outline": True,
                "outline_color": "#111111",
                "has_shadow": True,
                "has_gradient": False,
            },
            "text_placement": {
                "primary_zone": "left-half",
                "relationship_to_subject": "beside faces in the clean negative-space zone",
            },
            "text_sizing": "fills ~25% of the frame",
        },
        "layout_grid": {
            "dominant_composition": "host-left-guest-right-text-left",
            "uses_rule_of_thirds": True,
            "negative_space": "moderate",
            "visual_flow": "guest face first, host face second, short text third, topic symbol last",
        },
        "graphic_elements": {
            "uses_arrows": False,
            "uses_circles_or_highlights": False,
            "uses_emoji": False,
            "uses_borders_or_frames": False,
            "uses_before_after_split": False,
            "uses_brand_elements": "none in generated base",
            "uses_image_effects": "cinematic lighting, shallow depth, subtle map or topic metaphor",
            "other_recurring_elements": "podcast microphones and premium studio context",
        },
        "content_to_style_mapping": [
            {
                "content_type": "podcast interview",
                "style_adjustments": "host and guest split composition, microphones visible, restrained serious expressions",
            },
            {
                "content_type": "geopolitics / power",
                "style_adjustments": "darker backdrop, abstract map, warm red/yellow accents, strong short text hook",
            },
        ],
        "generation_rules": {
            "must_include": ["exact identity references when supplied", "exact model-rendered headline text by default", "local text-free repair path when needed"],
            "never_include": ["fake logos", "watermarks", "invented public figure faces without references"],
            "key_differentiator": "premium interview realism with concise topic conflict typography",
        },
    }


def analyze_channel(videos: list[dict]) -> dict:
    """
    Analyze all thumbnails + transcripts in ONE API call.
    Returns the parsed style profile dict.
    """
    if not USE_OPENROUTER:
        print("[ANALYZER] USE_OPENROUTER is off. Building local heuristic style profile.")
        return _local_style_profile(videos)

    # Build the multi-modal message content
    content = [{"type": "text", "text": ANALYSIS_PROMPT}]

    for i, video in enumerate(videos):
        # Add thumbnail image if available
        if video.get("thumbnail_path"):
            img_b64 = encode_image(video["thumbnail_path"])
            content.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}
            })

        # Add video info + transcript excerpt
        transcript_excerpt = ""
        if video.get("transcript"):
            transcript_excerpt = video["transcript"][:500]

        content.append({
            "type": "text",
            "text": f"Video {i+1}: \"{video['title']}\" | Views: {video.get('views', 'N/A')} | Published: {video.get('published', 'N/A')}\nTranscript: {transcript_excerpt if transcript_excerpt else '(no transcript available)'}"
        })

    print("[ANALYZER] Sending all thumbnails + transcripts to vision model...")
    print(f"           Model: {VISION_MODEL}")
    print(f"           Images: {sum(1 for v in videos if v.get('thumbnail_path'))}")

    response = get_openrouter_client().chat.completions.create(
        model=VISION_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": content},
        ],
        temperature=0.3,
        max_tokens=4000,
    )

    raw = response.choices[0].message.content.strip()

    # Clean up: remove markdown code fences if model added them
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1] if "\n" in raw else raw[3:]
        if raw.endswith("```"):
            raw = raw[:-3]
        raw = raw.strip()

    try:
        style_profile = json.loads(raw)
    except json.JSONDecodeError:
        # Try to extract JSON from the response
        start = raw.find("{")
        end = raw.rfind("}") + 1
        if start != -1 and end > start:
            style_profile = json.loads(raw[start:end])
        else:
            print("[ANALYZER] WARNING: Could not parse JSON. Saving raw response.")
            style_profile = {"raw_response": raw, "parse_error": True}

    print("[ANALYZER] Style profile generated successfully!")
    return style_profile


def suggest_thumbnail_text(style_profile: dict, transcript: str, video_title: str = "") -> dict:
    """
    Given a style profile and new video transcript, suggest thumbnail text.
    Returns text suggestions with placement info.
    """
    if not USE_OPENROUTER:
        text = "INDIA VS CHINA" if {"india", "china"} <= set((transcript + " " + video_title).lower().split()) else "POWER GAME"
        colors = style_profile.get("typography_system", {}).get("text_colors", {})
        return {
            "options": [{
                "primary_text": text,
                "secondary_text": None,
                "text_color": colors.get("primary_text_color", "#FFD43B"),
                "outline_color": colors.get("outline_color", "#111111"),
                "text_placement": style_profile.get("typography_system", {}).get("text_placement", {}).get("primary_zone", "left-half"),
                "suggested_expression": "serious, analytical, high-stakes",
                "thumbnail_concept": "Two-person podcast thumbnail with a clean geopolitical power visual metaphor.",
                "emotional_hook": "A serious explanation of the main power conflict.",
            }]
        }

    prompt = f"""Channel style profile:
{json.dumps(style_profile, indent=2)}

New video transcript (first 2000 chars):
{transcript[:2000]}

New video title: {video_title}

Based on this channel's thumbnail style and this video's content, suggest thumbnail text options.

Return ONLY a JSON object (no markdown) with this structure:
{{
  "options": [
    {{
      "primary_text": "MAIN TEXT (2-4 words, ALL CAPS)",
      "secondary_text": "smaller text or null",
      "text_color": "#hex based on channel style",
      "outline_color": "#hex",
      "text_placement": "position based on channel layout",
      "suggested_expression": "specific facial expression for the subject",
      "thumbnail_concept": "one sentence describing the full thumbnail composition",
      "emotional_hook": "what emotion the viewer should feel"
    }}
  ]
}}

Give exactly 3 options ranked by predicted CTR impact. Use power words where the channel style supports it. The text must create a curiosity gap or emotional hook. Maximum 5 words per primary_text."""

    response = get_openrouter_client().chat.completions.create(
        model=VISION_MODEL,
        messages=[
            {"role": "system", "content": "You are a YouTube thumbnail copywriter specializing in high-CTR text overlays. Thumbnail text is NOT the video title — it COMPLEMENTS it. Maximum 5 words. Every word must earn its place. You respond with valid JSON only."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.7,
        max_tokens=2000,
    )

    raw = response.choices[0].message.content.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1] if "\n" in raw else raw[3:]
        if raw.endswith("```"):
            raw = raw[:-3]
        raw = raw.strip()

    try:
        suggestions = json.loads(raw)
    except json.JSONDecodeError:
        start = raw.find("{")
        end = raw.rfind("}") + 1
        if start != -1 and end > start:
            suggestions = json.loads(raw[start:end])
        else:
            suggestions = {"options": [{"primary_text": "MUST SEE", "secondary_text": None, "text_color": "#FFFFFF", "outline_color": "#000000", "text_placement": "right-half", "suggested_expression": "surprised", "thumbnail_concept": "Subject with surprised expression", "emotional_hook": "curiosity"}]}

    return suggestions


def get_text_placement(style_profile: dict, text_suggestion: dict, generated_image_path: str) -> dict:
    """
    Given a generated thumbnail image, determine exact pixel coordinates for text placement.
    Uses vision model to see the image and find the best clean zone.
    """
    font_chars = style_profile.get("typography_system", {}).get("font_characteristics", {})
    text_colors = style_profile.get("typography_system", {}).get("text_colors", {})
    text_zone = style_profile.get("typography_system", {}).get("text_placement", {}).get("primary_zone", "right-half")
    text_sizing = style_profile.get("typography_system", {}).get("text_sizing", "fills ~20% of the frame")

    primary_text = text_suggestion.get("primary_text", "TEXT")
    secondary_text = text_suggestion.get("secondary_text")

    if not USE_OPENROUTER:
        zone = str(text_zone).lower()
        if "left" in zone:
            x, y, anchor = 72, 292, "left"
        elif "right" in zone:
            x, y, anchor = 700, 292, "left"
        elif "top" in zone:
            x, y, anchor = 640, 86, "center"
        elif "bottom" in zone:
            x, y, anchor = 640, 520, "center"
        else:
            x, y, anchor = 640, 300, "center"
        return {
            "primary_text": {
                "text": primary_text,
                "x": x,
                "y": y,
                "font_size": 100 if len(primary_text) <= 14 else 82,
                "color": text_colors.get("primary_text_color", text_suggestion.get("text_color", "#FFD43B")),
                "outline_color": text_colors.get("outline_color", text_suggestion.get("outline_color", "#111111")),
                "outline_width": 5,
                "anchor": anchor,
            },
            "secondary_text": None,
            "add_dark_overlay": False,
            "mode": "local_heuristic",
            "source_zone": text_zone,
            "font_context": font_chars,
            "text_sizing": text_sizing,
        }

    img_b64 = encode_image(generated_image_path)

    prompt = f"""I have a generated YouTube thumbnail image (1280x720 pixels).

Channel's text style:
- Font: {json.dumps(font_chars)}
- Color: {json.dumps(text_colors)}
- Placement zone: {text_zone}
- Text size: {text_sizing}

Text to place: "{primary_text}"
Secondary text: "{secondary_text if secondary_text else 'none'}"

Looking at the attached thumbnail image, determine exact Pillow coordinates.
Return ONLY valid JSON:

{{
  "primary_text": {{
    "text": "{primary_text}",
    "x": 700,
    "y": 300,
    "font_size": 85,
    "color": "{text_colors.get('primary_text_color', '#FFFFFF')}",
    "outline_color": "{text_colors.get('outline_color', '#000000')}",
    "outline_width": 4,
    "anchor": "left"
  }},
  "secondary_text": null,
  "add_dark_overlay": false
}}

Rules:
- Text must NOT overlap the subject's face
- Text must be in a clean area with good contrast
- Text must be readable at 168x94 pixels (mobile size)
- If background is busy at text zone, set add_dark_overlay to true
- Coordinates from top-left (0,0). Image is 1280x720."""

    response = get_openrouter_client().chat.completions.create(
        model=VISION_MODEL,
        messages=[
            {"role": "system", "content": "You are a typography placement specialist for YouTube thumbnails. You determine EXACT pixel positions for text overlays. Respond with valid JSON only."},
            {"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}},
                {"type": "text", "text": prompt}
            ]},
        ],
        temperature=0.2,
        max_tokens=1000,
    )

    raw = response.choices[0].message.content.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1] if "\n" in raw else raw[3:]
        if raw.endswith("```"):
            raw = raw[:-3]
        raw = raw.strip()

    try:
        placement = json.loads(raw)
    except json.JSONDecodeError:
        start = raw.find("{")
        end = raw.rfind("}") + 1
        if start != -1 and end > start:
            placement = json.loads(raw[start:end])
        else:
            # Fallback defaults
            placement = {
                "primary_text": {"text": primary_text, "x": 700, "y": 350, "font_size": 80, "color": "#FFFFFF", "outline_color": "#000000", "outline_width": 4, "anchor": "left"},
                "secondary_text": None,
                "add_dark_overlay": False,
            }

    return placement

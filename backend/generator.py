from __future__ import annotations

"""
Generator v3 — Proper graphic designer pipeline with face references.

Key improvements:
- Passes actual YouTube thumbnail URLs to PiAPI as reference images
- Supports YouTuber face + guest face as additional references
- Better prompts that capture YouTube thumbnail ENERGY (not generic descriptions)
- Single generation, focused quality
"""

import os
import json
import base64
import shutil
import time
import requests as http_requests
from functools import lru_cache
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
from openai import OpenAI as OpenAIClient
from backend.config import OPENAI_API_KEY, OPENROUTER_API_KEY, PIAPI_KEY, USE_OPENROUTER, GENERATED_DIR, HIGGSFIELD_IMAGE_MODEL

PIAPI_BASE = "https://api.piapi.ai"
PIAPI_HEADERS = {"X-API-Key": PIAPI_KEY or "", "Content-Type": "application/json"}

FONT_PATHS = [
    "/System/Library/Fonts/Supplemental/Impact.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:\\Windows\\Fonts\\impact.ttf",
]


@lru_cache(maxsize=1)
def _get_openrouter_client() -> OpenAIClient:
    if not OPENROUTER_API_KEY:
        raise RuntimeError("Set USE_OPENROUTER=1 and OPENROUTER_API_KEY to enable API-based visual DNA extraction and prompt design.")
    return OpenAIClient(base_url="https://openrouter.ai/api/v1", api_key=OPENROUTER_API_KEY)


@lru_cache(maxsize=1)
def _get_openai_client() -> OpenAIClient:
    if not OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is required for the DALL-E fallback.")
    return OpenAIClient(api_key=OPENAI_API_KEY)


def _get_font(size: int = 80) -> ImageFont.FreeTypeFont:
    for path in FONT_PATHS:
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def _encode_image(path: str) -> str:
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


# ═══════════════════════════════════════════════════════════════
# STEP 1: STUDY — Deep visual pattern extraction
# ═══════════════════════════════════════════════════════════════

def extract_visual_dna(
    reference_thumbnail_paths: list[str],
    style_profile: dict,
    channel_name: str = "",
) -> dict:
    """
    Vision LLM studies reference thumbnails with EXTREME specificity.
    Extracts the person, the visual patterns, and the thumbnail ENERGY.
    """
    if not USE_OPENROUTER:
        print("[STUDY] USE_OPENROUTER is off. Using local visual DNA from saved style profile.")
        channel_format = style_profile.get("channel_format") or {"primary": "podcast_interview"}
        subject = style_profile.get("subject_composition", {})
        typography = style_profile.get("typography_system", {})
        color_system = style_profile.get("color_system", {})
        return {
            "mode": "local_orchestrator",
            "channel_format": channel_format,
            "people_roster": [],
            "host_appearance": "the recurring host identity is supplied by the first attached identity reference when available",
            "background_recipe": color_system.get("background_treatment", "premium studio background with cinematic depth"),
            "subject_treatment": subject.get("subject_position", "host and guest split across thirds"),
            "graphic_elements": style_profile.get("graphic_elements", {}).get("uses_image_effects", "subtle cinematic topic metaphor"),
            "text_zone": typography.get("text_placement", {}).get("primary_zone", "left-half"),
            "energy_level": style_profile.get("facial_expression_system", {}).get("emotion_intensity", "moderate"),
            "color_signature": ", ".join(color_system.get("primary_colors", ["#111111", "#FFD43B", "#D72638"])),
            "scroll_stopper": "recognizable guest, serious intellectual tension, short high-contrast topic hook",
            "content_style_map": style_profile.get("content_to_style_mapping", "podcast interview topics use host/guest split with topic metaphor"),
            "layout_templates": style_profile.get("layout_templates", []),
            "reference_policy": style_profile.get("reference_policy", {
                "required_refs": ["host", "guest"],
                "optional_refs": ["style thumbnails"],
                "missing_ref_risks": ["faces will not be exact without local identity references"],
            }),
        }

    content = []
    valid_refs = [p for p in reference_thumbnail_paths if p and os.path.exists(p)]

    for i, ref_path in enumerate(valid_refs[:7]):
        content.append({
            "type": "image_url",
            "image_url": {"url": f"data:image/jpeg;base64,{_encode_image(ref_path)}"}
        })

    content.append({"type": "text", "text": f"""You are studying thumbnails from the YouTube channel "{channel_name}".

Look at every single thumbnail above. Your job: extract the EXACT VISUAL RECIPE so someone could recreate these thumbnails pixel-perfect.

Think like a coordinated design team:
- Channel archaeologist: what is the current design system?
- Character librarian: who appears repeatedly, and which identities need reference locks?
- Format strategist: what YouTube thumbnail category is this channel using?
- Prompt director: what rules must be preserved when creating new images?

PART 1 — THE HOST (the person who appears in most thumbnails):
Describe them like a police sketch artist — every detail matters:
- Exact skin tone (not just "brown" — light caramel? deep olive? warm beige?)
- Hair: exact color, length, style, parting, texture
- Facial hair: exact style and coverage
- Face shape and distinctive features
- Age appearance
- What they typically wear
- Their DEFAULT expression across thumbnails (how exaggerated? what's their "signature look"?)

PART 2 — THE THUMBNAIL RECIPE (how are these thumbnails CONSTRUCTED):
Break it down like a Photoshop layer stack, bottom to top:
- LAYER 1 (Background): What's behind them? Solid color? Gradient? Photo? What exact colors (#hex)?
- LAYER 2 (Effects): Any glow, light leaks, bokeh, blur, color splashes, vignette?
- LAYER 3 (Subject): How is the person cut out? Clean edge? Glow outline? Drop shadow? What's the crop?
- LAYER 4 (Props/Graphics): Any objects, icons, images placed around the person?
- LAYER 5 (Text zone): Where exactly is text placed? What area is left clean for it?

PART 3 — THE ENERGY:
YouTube thumbnails are DESIGNED to stop scrolling. How do THESE specific thumbnails do it?
- How exaggerated are expressions? (subtle smirk? or FULL SHOCK mouth-wide-open?)
- Color temperature (warm? cold? mixed?)
- Contrast level (blown-out highlights? crushed blacks?)
- Is it "clean professional" or "chaotic attention-grab" or "moody cinematic"?
- What EMOTION hits you first when you see these thumbnails?

PART 4 — CONTENT-TO-THUMBNAIL MAPPING:
Based on the video titles, how does the thumbnail style CHANGE based on content type?
(e.g., "controversy videos get red backgrounds + shock face" vs "review videos get product in frame + curious face")

PART 5 — YOUTUBE FORMAT CLASSIFICATION:
Classify the channel's dominant thumbnail format using one or more of:
podcast_interview, solo_talking_head, news_geopolitics, tech_review,
education_tutorial, challenge_entertainment, faceless_essay, other.
Explain what evidence supports the classification.

PART 6 — REFERENCE POLICY:
List which characters/people need exact reference images for generation.
If the channel relies on host likeness or recurring guests, say so explicitly.
If guest/public-figure likeness is important, mark it as a risk if no reference is supplied.

Return ONLY valid JSON:
{{
  "channel_format": {{
    "primary": "podcast_interview / solo_talking_head / news_geopolitics / tech_review / education_tutorial / challenge_entertainment / faceless_essay / other",
    "secondary": ["optional other formats"],
    "evidence": "visible evidence from thumbnails"
  }},
  "people_roster": [
    {{
      "role": "host / cohost / guest / public_figure / product_subject / none",
      "visual_description": "what they look like in the references",
      "frequency": "appears in how many thumbnails",
      "needs_identity_reference": true,
      "reference_priority": "required / recommended / optional"
    }}
  ],
  "host_appearance": "Detailed description of the host as ONE paragraph — skin, hair, facial hair, build, typical clothing, signature expression style",
  "background_recipe": "Exact description of how backgrounds are constructed — colors with hex codes, gradients, effects",
  "subject_treatment": "How the person is framed — crop, outline, glow, position in frame with percentages",
  "graphic_elements": "Any objects, props, split screens, before-after, arrows, etc.",
  "text_zone": "Where text goes — position, what percentage of frame, relationship to subject",
  "energy_level": "How dramatic/exaggerated are these thumbnails on a scale of 1-10 and describe the vibe",
  "color_signature": "The 3-4 hex colors that define this channel's look",
  "scroll_stopper": "What specifically makes these thumbnails stop someone mid-scroll",
  "content_style_map": "How the thumbnail changes based on different video topics",
  "layout_templates": [
    {{
      "name": "template name",
      "when_to_use": "content condition",
      "subject_slots": "where host/guest/object goes",
      "text_zone": "where deterministic text should go",
      "reference_requirements": ["host face", "guest face", "product image", "style thumbnails"]
    }}
  ],
  "reference_policy": {{
    "required_refs": ["host / guest / product / style thumbnails"],
    "optional_refs": ["nice-to-have references"],
    "missing_ref_risks": ["what will become inaccurate without references"]
  }}
}}"""})

    print("[STUDY] Deep-analyzing reference thumbnails...")

    response = _get_openrouter_client().chat.completions.create(
        model="google/gemini-2.0-flash-lite-001",
        messages=[
            {"role": "system", "content": "You are a YouTube thumbnail forensic analyst. You describe EXACTLY what you see — specific colors as hex codes, positions as percentages, expressions with muscle-level detail. No generic descriptions. JSON only, no markdown fences."},
            {"role": "user", "content": content},
        ],
        temperature=0.2,
        max_tokens=2500,
    )

    raw = response.choices[0].message.content.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        raw = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
        raw = raw.strip()

    try:
        result = json.loads(raw)
    except json.JSONDecodeError:
        start, end = raw.find("{"), raw.rfind("}") + 1
        result = json.loads(raw[start:end]) if start != -1 and end > start else {
            "host_appearance": "a person", "background_recipe": "dark background",
            "subject_treatment": "centered", "text_zone": "right side",
            "energy_level": "7", "color_signature": "#FF0000, #FFFFFF, #000000",
            "scroll_stopper": "dramatic expression", "content_style_map": "varies",
        }

    print(f"[STUDY] Host: {str(result.get('host_appearance', ''))[:80]}...")
    print(f"[STUDY] Energy: {result.get('energy_level', 'N/A')}")
    return result


# ═══════════════════════════════════════════════════════════════
# STEP 2: DESIGN — Write the image generation prompt
# ═══════════════════════════════════════════════════════════════

def design_thumbnail(
    visual_dna: dict,
    transcript: str,
    video_title: str,
    has_guest: bool = False,
    reference_manifest: dict | None = None,
) -> dict:
    """
    Creative Director writes a prompt that captures the channel's EXACT style
    AND adapts it for the new video content.
    """
    if not USE_OPENROUTER:
        return design_thumbnail_locally(visual_dna, transcript, video_title, has_guest, reference_manifest)

    host = visual_dna.get("host_appearance", "a person")
    bg = visual_dna.get("background_recipe", "dark dramatic background")
    subject = visual_dna.get("subject_treatment", "person on left side")
    text_zone = visual_dna.get("text_zone", "right side of frame")
    energy = visual_dna.get("energy_level", "8")
    colors = visual_dna.get("color_signature", "#FF0000, #000000, #FFFFFF")
    scroll_stop = visual_dna.get("scroll_stopper", "dramatic expression")
    content_map = visual_dna.get("content_style_map", "adapts to content")
    channel_format = visual_dna.get("channel_format", {})
    people_roster = visual_dna.get("people_roster", [])
    reference_policy = visual_dna.get("reference_policy", {})

    reference_summary = ""
    if reference_manifest:
        from backend.orchestration import summarize_reference_manifest

        reference_summary = summarize_reference_manifest(reference_manifest)

    guest_instruction = ""
    if has_guest:
        guest_instruction = """
IMPORTANT — This video features a GUEST/SECOND PERSON:
- The thumbnail should include TWO people (the host + the guest)
- The guest's face reference image will be provided separately
- Position them in a way that creates visual tension or conversation dynamic
- Both faces should be clearly visible and expressive"""

    prompt = f"""You are the thumbnail designer for this YouTube channel. You've studied their visual brand:

HOST APPEARANCE: {host}
BACKGROUND STYLE: {bg}
SUBJECT FRAMING: {subject}
TEXT ZONE: {text_zone}
ENERGY LEVEL: {energy}/10
COLOR SIGNATURE: {colors}
WHAT STOPS THE SCROLL: {scroll_stop}
CONTENT-TO-STYLE MAPPING: {content_map}
{guest_instruction}

NEW VIDEO TO DESIGN FOR:
Title: "{video_title}"
Transcript excerpt: "{transcript[:1200]}"

CHANNEL FORMAT: {json.dumps(channel_format)}
PEOPLE ROSTER: {json.dumps(people_roster)}
REFERENCE POLICY: {json.dumps(reference_policy)}
REFERENCE MANIFEST:
{reference_summary if reference_summary else "No user-supplied identity references beyond channel thumbnails."}

Write a DALL-E 3 / Nano Banana Pro image prompt that would produce a thumbnail IDENTICAL in style to this channel's existing thumbnails, but for THIS new video.

YOUR PROMPT MUST:
1. Start by describing the MEDIUM and QUALITY (e.g., "Hyper-realistic photo-quality YouTube thumbnail")
2. Describe the HOST with their EXACT physical appearance — skin tone, hair, facial hair, clothing
3. Describe their EXPRESSION specifically for THIS video's content (not generic "shocked" — what EXACTLY are they reacting to?)
4. Describe the BACKGROUND that matches the channel's recipe but hints at THIS video's topic
5. Describe LIGHTING, COLOR GRADING, and EFFECTS exactly as the channel uses them
6. Specify the COMPOSITION with percentages (subject fills X% of left/right, exact rendered headline at Y)
7. Include the chosen thumbnail text as a rendered graphic-design headline layer inside the image. It must render only the exact selected words, with exact spelling, casing, line breaks, font style, stroke/backplate, and color.
8. If identity references exist, explicitly preserve each referenced person's role and do not invent or merge faces.
9. If a needed identity reference is missing, design around that limitation instead of claiming exact likeness.
10. Forbid any extra text beyond the selected headline: no copied words from references, captions, labels, logos, sponsor marks, UI, or watermarks.

ALSO suggest:
- Thumbnail text (2-4 words, ALL CAPS, creates curiosity gap — NOT the video title)
- What color the text should be based on this channel's style

Return ONLY JSON:
{{
  "image_prompt": "the complete prompt as one vivid paragraph",
  "selected_format": "podcast_interview / solo_talking_head / news_geopolitics / tech_review / education_tutorial / challenge_entertainment / faceless_essay / other",
  "reference_usage": [
    {{"reference_id": "id from manifest", "used_for": "host identity / guest identity / style / product"}}
  ],
  "text_overlay": {{
    "primary_text": "2-4 WORD TEXT (ALL CAPS)",
    "text_color": "#hex",
    "outline_color": "#hex"
  }},
  "text_generation": {{
    "mode": "model_text",
    "render_in_higgsfield": true,
    "fallback_overlay": true,
    "exact_text": "same exact text as text_overlay.primary_text",
    "typography_prompt": "one concise instruction for font, line breaks, placement, stroke/backplate, and no extra text"
  }},
  "concept": "one line describing the thumbnail",
  "emotional_hook": "what the viewer feels"
}}"""

    print("[DESIGN] Crafting image prompt for this video...")

    response = _get_openrouter_client().chat.completions.create(
        model="google/gemini-2.0-flash-lite-001",
        messages=[
            {"role": "system", "content": "You write vivid, specific image generation prompts for YouTube thumbnails. Your prompts produce thumbnails that look like they were made by the channel's own designer. Include exact physical descriptions, hex colors, percentage-based composition. JSON only."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.7,
        max_tokens=1500,
    )

    raw = response.choices[0].message.content.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        raw = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
        raw = raw.strip()

    try:
        result = json.loads(raw)
    except json.JSONDecodeError:
        start, end = raw.find("{"), raw.rfind("}") + 1
        if start != -1 and end > start:
            result = json.loads(raw[start:end])
        else:
            result = {
                "image_prompt": f"YouTube thumbnail, {host}, dramatic expression, {bg}, {colors}. Render only the exact selected headline as bold thumbnail typography; no other text.",
                "text_overlay": {"primary_text": "MUST SEE", "text_color": "#FFFFFF", "outline_color": "#000000"},
                "concept": "thumbnail", "emotional_hook": "curiosity",
            }

    text_overlay = result.get("text_overlay") or {}
    exact_text = str(text_overlay.get("primary_text") or "").strip()
    result.setdefault("text_generation", {
        "mode": "model_text",
        "render_in_higgsfield": True,
        "fallback_overlay": True,
        "exact_text": exact_text,
        "typography_prompt": (
            f"Render only the exact headline \"{exact_text}\" as large all-caps bold thumbnail typography "
            "with clean stroke/backplate support and no other text, labels, logos, captions, UI, or watermark."
        ) if exact_text else "Render no extra text, labels, logos, captions, UI, or watermark.",
    })

    print(f"[DESIGN] Concept: {result.get('concept', 'N/A')}")
    print(f"[DESIGN] Text: {result.get('text_overlay', {}).get('primary_text', 'N/A')}")
    return result


def _clean_topic_words(text: str) -> set[str]:
    import re

    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _has_any(words: set[str], *terms: str) -> bool:
    return any(term in words for term in terms)


def _headline_from_lines(lines: list[dict[str, str]]) -> str:
    return " ".join(str(line.get("text", "")).strip() for line in lines if str(line.get("text", "")).strip())


def _build_topic_profile(transcript: str, video_title: str) -> dict:
    source_text = f"{video_title} {transcript[:5000]}"
    words = _clean_topic_words(source_text)
    lower = source_text.lower()

    if {"india", "china"}.issubset(words):
        return {
            "id": "india_china_power",
            "headline_lines": [
                {"text": "CAN INDIA", "color": "#111111"},
                {"text": "CATCH", "color": "#E11D2E"},
                {"text": "CHINA?", "color": "#111111"},
            ],
            "text_color": "#111111",
            "outline_color": "#FFFFFF",
            "concept_two_person": "Premium two-person podcast thumbnail about India-China power and global politics.",
            "concept_solo": "Premium creator-led thumbnail about India-China power and global politics.",
            "hook_reason": "Fastest thumbnail conflict: national comparison and global power shift.",
            "topic_ref_direction": (
                "Use them for factual grounding: real India-China geography, civic or power architecture, "
                "economic-development cues, and believable geopolitical symbolism. Stylize these topic-world "
                "elements into the thumbnail background as designer collage layers. Do not copy labels, captions, "
                "watermarks, or exact page layouts from topic references."
            ),
            "no_topic_ref_direction": (
                "No separate topic-world references are attached, so build the India-China geopolitical symbols "
                "from generic visual knowledge: unlabeled Asia map shape, India and China color blocks, upward "
                "red/yellow data lines, and abstract power architecture silhouettes."
            ),
            "topic_backdrop": (
                "Build a graphic-design thumbnail base, not a raw podcast screenshot. Use a clean designed collage "
                "with India-China geopolitics as the visual metaphor: a visible but non-distracting Asia map shape, "
                "India and China color blocks, subtle red/yellow economic chart lines, parliament or power "
                "silhouettes, and dark-to-light contrast behind the subjects. Create high-contrast headline "
                "backplates integrated with the final typography. Keep the frame polished, premium, intellectual, "
                "and scroll-stopping."
            ),
            "hierarchy": "guest face and host face first, India-China power metaphor second",
        }

    if (
        "phelps" in lower
        or _has_any(words, "swimming", "swimmer", "olympian", "olympic")
        or {"gold", "medals"}.issubset(words)
        or {"champion", "mindset"}.issubset(words)
        or _has_any(words, "goggles", "stroke", "stopwatch", "discipline", "obsession")
    ):
        return {
            "id": "champion_swimmer_mindset",
            "headline_lines": [
                {"text": "OBSESSION", "color": "#111111"},
                {"text": "WINS", "color": "#E11D2E"},
            ],
            "text_color": "#111111",
            "outline_color": "#FFFFFF",
            "concept_two_person": "Premium two-person podcast thumbnail about champion swimmer discipline, obsession, and mental toughness.",
            "concept_solo": "Premium creator-led thumbnail about champion swimmer discipline, obsession, and mental toughness.",
            "hook_reason": "Uses the strongest safe transcript hook: obsession and preparation as the engine behind elite performance.",
            "subject_identity_note": (
                "For this champion-swimmer episode, the guest from @image 2 is the male athlete identity anchor: "
                "dark hair tied back in a bun, full dark beard, navy hoodie, seated at a podcast microphone. "
                "Preserve that exact male guest identity and do not borrow faces, hair, wardrobe, or gender from style thumbnails."
            ),
            "topic_ref_direction": (
                "Use them for factual grounding: swimming pool lanes, water texture, gold medals, stopwatch timing, "
                "water-filled goggles, training calendar marks, discipline checklists, and abstract world-record scoreboard lines. "
                "Stylize these as topic-world collage layers. Do not copy labels, captions, watermarks, event logos, "
                "protected ring marks, or source-image layouts."
            ),
            "no_topic_ref_direction": (
                "No separate topic-world references are attached, so build champion-swimmer symbols from generic visual knowledge: "
                "blue pool-lane perspective, splashing water arcs, stacked gold medals without protected event logos, a stopwatch, "
                "water-filled goggles, training-calendar ticks, and abstract record-split lines."
            ),
            "topic_backdrop": (
                "Build a graphic-design thumbnail base, not a raw podcast screenshot. Use a premium sports-mindset "
                "podcast collage with champion swimming as the visual metaphor: deep blue pool lanes receding behind the guest, "
                "dramatic water splash texture, gold medal stack, stopwatch timing ring, water-filled goggles, "
                "training-calendar ticks, target split-time lines, and a subtle scoreboard-style record graph with no readable names. "
                "Make the mood intense and disciplined rather than celebratory. Avoid protected event logos, ring marks, copied UI, "
                "sponsor badges, and source-image layouts. Create high-contrast headline backplates integrated with the final typography. "
                "Keep the frame polished, premium, athletic, psychological, and scroll-stopping."
            ),
            "hierarchy": "guest face and host face first, champion-swimming discipline metaphor second",
        }

    if (
        "zomato" in lower
        or "blinkit" in lower
        or "quick commerce" in lower
        or "10-minute" in lower
        or "10 min" in lower
        or {"delivery", "founder"}.issubset(words)
        or _has_any(words, "swiggy", "zepto")
    ):
        return {
            "id": "quick_commerce_founder",
            "headline_lines": [
                {"text": "10 MIN", "color": "#111111"},
                {"text": "EMPIRE?", "color": "#E11D2E"},
            ],
            "text_color": "#111111",
            "outline_color": "#FFFFFF",
            "concept_two_person": "Premium two-person podcast thumbnail about quick commerce, Zomato-scale operations, and founder mindset.",
            "concept_solo": "Premium creator-led thumbnail about quick commerce, Zomato-scale operations, and founder mindset.",
            "hook_reason": "Turns 10-minute delivery into a business-scale curiosity hook without repeating the full title.",
            "subject_identity_note": (
                "For this quick-commerce founder episode, the guest from @image 2 is a male Indian founder with short cropped black hair, "
                "neat stubble, black zip hoodie, and a small white temple wearable on his right temple. Preserve that exact male guest identity. "
                "Do not create a woman, do not borrow female faces or hair from style references, and do not merge the guest with topic-board people."
            ),
            "topic_ref_direction": (
                "Use them for factual grounding: Zomato-red food-delivery energy, Blinkit-yellow grocery quick-commerce energy, "
                "dark-store aisles, route maps, timers, app order panels, delivery bags, and growth charts. Stylize these as "
                "topic-world collage layers. Do not copy labels, captions, watermarks, app UI, or source-image layouts."
            ),
            "no_topic_ref_direction": (
                "No separate topic-world references are attached, so build quick-commerce symbols from generic visual knowledge: "
                "Zomato-red delivery route lines and delivery-bag silhouettes, Blinkit-yellow grocery bag and shelf cues, "
                "a phone order card without readable UI, a bold stopwatch/timer, dark-store shelf hints, and startup growth-chart shapes."
            ),
            "topic_backdrop": (
                "Build a graphic-design thumbnail base, not a raw podcast screenshot. Use a premium business-podcast "
                "collage with quick commerce as the visual metaphor: Zomato-red delivery energy, Blinkit-yellow grocery speed cues, "
                "a large stopwatch shape, clean route-map arcs, abstract app order cards, stacked delivery bags, "
                "dark-store shelf depth, and subtle growth/cash-runway chart lines behind the subjects. The small "
                "temple wearable visible on the guest may be preserved as an identity detail if it appears in the "
                "identity reference, but it should not dominate the thumbnail. Avoid sponsor badges, copied app UI, and source-image layouts. "
                "Create high-contrast headline backplates integrated with the final typography. Keep the frame polished, "
                "premium, founder-led, intellectual, and scroll-stopping."
            ),
            "hierarchy": "guest face and host face first, 10-minute delivery machine second",
        }

    if _has_any(words, "brain", "aging", "ageing", "temple", "blood", "healthspan", "longevity"):
        return {
            "id": "health_tech",
            "headline_lines": [
                {"text": "BRAIN AGE", "color": "#111111"},
                {"text": "HACK?", "color": "#E11D2E"},
            ],
            "text_color": "#111111",
            "outline_color": "#FFFFFF",
            "concept_two_person": "Premium two-person podcast thumbnail about a founder's health-tech bet and brain-aging hypothesis.",
            "concept_solo": "Premium creator-led thumbnail about a health-tech bet and brain-aging hypothesis.",
            "hook_reason": "Frames the Temple wearable and aging research as a sharp science-business curiosity gap.",
            "topic_ref_direction": (
                "Use them for factual grounding: wearable sensors, brain blood-flow diagrams, health dashboards, and "
                "clean medical-device forms. Stylize them into background collage layers without copying labels, UI, "
                "logos, or watermarks."
            ),
            "no_topic_ref_direction": (
                "No separate topic-world references are attached, so build brand-neutral health-tech symbols from "
                "generic visual knowledge: a clean temple sensor, subtle brain-flow lines, minimal health dashboard "
                "cards, and scientific grid marks."
            ),
            "topic_backdrop": (
                "Build a graphic-design thumbnail base, not a raw podcast screenshot. Use a premium health-tech "
                "business collage: a small temple sensor cue, subtle brain blood-flow linework, clean medical dashboard "
                "cards, red/yellow data pulses, and dark-to-light studio contrast behind the subjects. Avoid logos, "
                "readable UI, and clinical horror. Create high-contrast headline backplates integrated with typography."
            ),
            "hierarchy": "guest face and host face first, health-tech wearable and brain-flow metaphor second",
        }

    if {"democracy", "social", "media"}.issubset(words):
        headline = [{"text": "DEMOCRACY", "color": "#111111"}, {"text": "CRISIS?", "color": "#E11D2E"}]
        hook = "Frames the social media and unrest discussion as high-stakes."
    elif _has_any(words, "education", "teacher", "scientific"):
        headline = [{"text": "INDIA'S", "color": "#111111"}, {"text": "CRISIS?", "color": "#E11D2E"}]
        hook = "Frames the education or scientific-temper theme as a serious warning."
    elif _has_any(words, "power", "politics") and _has_any(words, "fear", "trust"):
        headline = [{"text": "POWER", "color": "#111111"}, {"text": "GAME", "color": "#E11D2E"}]
        hook = "Captures the political influence theme without repeating the title."
    else:
        headline = [{"text": "FOUNDER", "color": "#111111"}, {"text": "MINDSET", "color": "#E11D2E"}]
        hook = "General high-stakes founder hook for a business or society conversation."

    return {
        "id": "general_business_podcast",
        "headline_lines": headline,
        "text_color": "#111111",
        "outline_color": "#FFFFFF",
        "subject_identity_note": "",
        "concept_two_person": "Premium two-person podcast thumbnail about business judgment and founder psychology.",
        "concept_solo": "Premium creator-led thumbnail about business judgment and founder psychology.",
        "hook_reason": hook,
        "topic_ref_direction": (
            "Use them for factual grounding: business documents, charts, market cues, institutions, or symbolic objects. "
            "Stylize them into background collage layers without copying labels, logos, captions, or watermarks."
        ),
        "no_topic_ref_direction": (
            "No separate topic-world references are attached, so build brand-neutral business symbols from generic "
            "visual knowledge: growth charts, decision diagrams, market cards, and abstract operating-system cues."
        ),
        "topic_backdrop": (
            "Build a graphic-design thumbnail base, not a raw podcast screenshot. Use a premium business-explainer "
            "collage with charts, abstract decision maps, clean document panels, and red/yellow topic accents behind "
            "the subjects. Create high-contrast headline backplates integrated with the final typography. Avoid all "
            "real logos, readable UI, sponsor marks, and copied reference text."
        ),
        "hierarchy": "guest face and host face first, business decision metaphor second",
    }


def _choose_thumbnail_text(transcript: str, video_title: str) -> tuple[str, str]:
    profile = _build_topic_profile(transcript, video_title)
    return _headline_from_lines(profile["headline_lines"]), profile["hook_reason"]


def _build_typography_prompt(
    exact_headline: str,
    headline_lines: list[dict[str, str]],
    text_zone: str,
) -> str:
    line_breaks = "; ".join(
        f'line {index} "{line["text"]}"'
        for index, line in enumerate(headline_lines, start=1)
    )
    color_rules = "; ".join(
        f'"{line["text"]}" must be {line["color"]}'
        for line in headline_lines
        if line.get("color")
    )
    return (
        "Render the exact thumbnail headline inside the image as a finished graphic-design layer. "
        f"Exact headline: \"{exact_headline}\". "
        f"Line breaks must be: {line_breaks}. "
        "Use oversized all-caps condensed black sans-serif type like Impact/Anton/Bebas Neue, heavy weight, "
        "tight but readable tracking, thick clean white stroke and white/cream block support behind the letters, "
        "subtle black drop shadow, and crisp vector-like edges. "
        f"{color_rules}. "
        f"Put the text block in the {text_zone} headline zone, roughly 34-44% of frame height, not covering either face. "
        "Also include only the small channel show mark near the top edge: the supplied channel identifier, "
        "in white/black, matching the style references. No other extra words, no duplicate words, no misspellings, no copied old thumbnail titles, "
        "no sponsor marks, no third-party logos, no watermark, no UI."
    )


def _ref_handle(ref: dict | None, fallback_index: int) -> str:
    if not ref:
        return f"@image {fallback_index}"
    return str(ref.get("prompt_handle") or f"@image {ref.get('image_index') or fallback_index}")


def _handle_range(refs: list[dict]) -> str:
    handles = [_ref_handle(ref, index + 1) for index, ref in enumerate(refs)]
    if not handles:
        return ""
    if len(handles) == 1:
        return handles[0]
    return f"{handles[0]} through {handles[-1]}"


def design_thumbnail_locally(
    visual_dna: dict,
    transcript: str,
    video_title: str,
    has_guest: bool = False,
    reference_manifest: dict | None = None,
) -> dict:
    """
    Local creative-director path. This deliberately avoids external LLM calls.
    It uses the saved style profile, tagged references, title, and transcript to
    build a concise Higgsfield prompt package.
    """
    topic_profile = _build_topic_profile(transcript, video_title)
    hook_reason = topic_profile["hook_reason"]
    text_zone = visual_dna.get("text_zone") or "left-half"
    colors = str(visual_dna.get("color_signature") or "")
    text_color = "#FFD43B" if "#FFD43B" in colors or not colors else colors.split(",")[0].strip()

    identity_refs = []
    style_refs = []
    topic_refs = []
    if reference_manifest:
        identity_refs = [
            ref for ref in reference_manifest.get("references", [])
            if ref.get("usage") == "identity"
        ]
        style_refs = [
            ref for ref in reference_manifest.get("references", [])
            if ref.get("usage") == "style"
        ]
        topic_refs = [
            ref for ref in reference_manifest.get("references", [])
            if ref.get("usage") == "topic"
        ]

    two_person = has_guest or len(identity_refs) >= 2
    if two_person:
        host_handle = _ref_handle(identity_refs[0] if identity_refs else None, 1)
        guest_handle = _ref_handle(identity_refs[1] if len(identity_refs) > 1 else None, 2)
        subject_direction = (
            f"Use {host_handle} as the host identity anchor and {guest_handle} as the guest identity anchor. "
            "Keep them as two separate real people. The guest is dominant on the left or center-left third, wearing the wardrobe visible "
            "in the guest identity reference, thoughtful authoritative expression, angled toward the host. The host sits on the right third, "
            "body angled toward the guest, wearing the dark simple top visible in the host reference, serious listening expression, "
            "with a black podcast microphone near him. Preserve distinctive visible accessories or small wearable devices from the "
            "guest identity reference without turning them into the main subject. Do not borrow identities, gender, hair, or faces from style thumbnails."
        )
        concept = topic_profile["concept_two_person"]
    else:
        host_handle = _ref_handle(identity_refs[0] if identity_refs else None, 1)
        subject_direction = (
            f"Use {host_handle} as the host identity anchor. Place the host large on one third with a serious, "
            "curious expression and clean studio separation."
        )
        concept = topic_profile["concept_solo"]

    if style_refs:
        style_handles = _handle_range(style_refs)
        style_direction = (
            f"{style_handles} are style thumbnails only. "
            "Study them closely as the channel's current design system: a small channel mark from the references near the top edge, "
            "Raj usually as a serious right-side host cutout with a black microphone, guest or topic subject larger on the opposite side, "
            "huge all-caps condensed headline blocks, black/red/white/yellow palette, cream or dark backplates, sharp white cutout strokes, "
            "deep drop shadows, topic-object collage layers, occasional lower-third name-tag shapes, and a bottom-left view-ribbon shape. "
            "Recreate the channel-owned show mark as a small top-edge branding cue. Do not copy any old title text, sponsor badges, "
            "third-party logos, view-count numbers, or exact reference layout."
        )
    else:
        style_direction = (
            "Use a finished high-CTR Indian podcast thumbnail design language: cutout portraits, bold central headline zone, "
            "graphic collage background, strong contrast, small top-edge channel mark from the references, and deliberate designer lighting."
        )

    if topic_refs:
        topic_handles = _handle_range(topic_refs)
        topic_label = "is a topic-world reference" if len(topic_refs) == 1 else "are topic-world references"
        topic_direction = (
            f"{topic_handles} {topic_label} only. "
            f"{topic_profile['topic_ref_direction']}"
        )
    else:
        topic_direction = topic_profile["no_topic_ref_direction"]

    headline_lines = topic_profile["headline_lines"]
    exact_headline = _headline_from_lines(headline_lines)
    topic_backdrop = topic_profile["topic_backdrop"]
    typography_prompt = _build_typography_prompt(exact_headline, headline_lines, text_zone)

    image_prompt = (
        f"Create one finished graphic-designer YouTube thumbnail base from the attached references. {subject_direction} "
        f"{topic_profile.get('subject_identity_note', '')} "
        f"{style_direction} {topic_direction} {topic_backdrop} Strong visual hierarchy: {topic_profile['hierarchy']}, "
        f"and the large rendered headline in the {text_zone}. "
        "Add the small channel show mark near the top center or top-right like the style references, but keep it secondary to the faces and headline. "
        "Lighting should be thumbnail-edited rather than natural: crisp face clarity, controlled highlights, darker edge "
        "vignette, warm skin tones, high micro-contrast, subtle rim separation, and cutout-style subject depth. "
        "Use realistic faces and materials, but the overall finish should look like a professional YouTube thumbnail designer "
        "composited it in Photoshop. Reserve integrated typography space for the exact headline specified in the typography block."
    )

    return {
        "mode": "local_orchestrator",
        "image_prompt": image_prompt,
        "selected_format": "podcast_interview" if two_person else "solo_talking_head",
        "reference_usage": [
            {
                "reference_id": ref.get("id"),
                "role": ref.get("role"),
                "used_for": (
                    f"{ref.get('role', 'person')} identity"
                    if ref.get("usage") == "identity"
                    else "topic-world grounding"
                    if ref.get("usage") == "topic"
                    else "style"
                ),
            }
            for ref in (reference_manifest or {}).get("references", [])
        ],
        "text_overlay": {
            "primary_text": exact_headline,
            "lines": headline_lines,
            "text_color": topic_profile.get("text_color") or (text_color if text_color.startswith("#") else "#FFD43B"),
            "outline_color": topic_profile.get("outline_color") or "#FFFFFF",
            "placement": text_zone,
        },
        "text_generation": {
            "mode": "model_text",
            "render_in_higgsfield": True,
            "fallback_overlay": True,
            "exact_text": exact_headline,
            "typography_prompt": typography_prompt,
        },
        "concept": concept,
        "emotional_hook": hook_reason,
    }


# ═══════════════════════════════════════════════════════════════
# STEP 3: CREATE — PiAPI Nano Banana Pro with reference images
# ═══════════════════════════════════════════════════════════════

def _piapi_generate(prompt: str, reference_urls: list[str] | None = None) -> str | None:
    """Generate via PiAPI Nano Banana Pro with reference image URLs."""
    payload = {
        "model": "gemini",
        "task_type": "nano-banana-pro",
        "input": {
            "prompt": prompt,
            "output_format": "png",
            "aspect_ratio": "16:9",
            "resolution": "1K",
        },
    }
    # Pass reference images — THIS is the key for style + face matching
    if reference_urls:
        payload["input"]["image_urls"] = reference_urls[:14]
        print(f"[PIAPI] Sending {len(reference_urls[:14])} reference images")

    resp = http_requests.post(f"{PIAPI_BASE}/api/v1/task", json=payload, headers=PIAPI_HEADERS, timeout=15)
    if resp.status_code != 200:
        print(f"[PIAPI] Task creation failed: {resp.status_code}")
        return None

    data = resp.json()
    if data.get("code") != 200:
        print(f"[PIAPI] Error: {data.get('message')}")
        return None

    task_id = data["data"]["task_id"]
    print(f"[PIAPI] Task {task_id} created, polling...")

    for i in range(24):  # up to 120 seconds
        time.sleep(5)
        status_resp = http_requests.get(f"{PIAPI_BASE}/api/v1/task/{task_id}", headers=PIAPI_HEADERS, timeout=10)
        task = status_resp.json().get("data", {})
        status = task.get("status", "").lower()

        if status == "completed":
            output = task.get("output", {})
            urls = output.get("image_urls", [])
            url = urls[0] if urls else output.get("image_url")
            print(f"[PIAPI] Done! Image URL ready.")
            return url
        elif status == "failed":
            print(f"[PIAPI] Failed: {task.get('error', {}).get('message', '?')}")
            return None
        elif i % 3 == 0:
            print(f"[PIAPI] [{(i+1)*5}s] {status}...")

    print("[PIAPI] Timeout")
    return None


def generate_image(prompt: str, output_path: str, reference_urls: list[str] | None = None) -> str | None:
    """
    Generate ONE thumbnail.
    Primary: PiAPI Nano Banana Pro (with reference images for face + style matching)
    Fallback: DALL-E 3
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    prompt_lower = prompt.lower()
    if not any(marker in prompt_lower for marker in ["no text", "exact headline", "render the exact thumbnail headline"]):
        prompt += " Absolutely no text, no words, no letters, no numbers, no watermarks, no logos anywhere in the image."

    # --- PRIMARY: PiAPI Nano Banana Pro ---
    if PIAPI_KEY:
        print("[CREATE] Using PiAPI Nano Banana Pro...")
        img_url = _piapi_generate(prompt, reference_urls)
        if img_url:
            try:
                img_resp = http_requests.get(img_url, timeout=30)
                img = Image.open(BytesIO(img_resp.content))
                img = img.resize((1280, 720), Image.LANCZOS)
                img.save(output_path, "PNG")
                print(f"[CREATE] Nano Banana Pro OK: {output_path}")
                return output_path
            except Exception as e:
                print(f"[CREATE] Download failed: {e}")

    # --- FALLBACK: DALL-E 3 ---
    if OPENAI_API_KEY:
        print("[CREATE] Falling back to DALL-E 3...")
        try:
            response = _get_openai_client().images.generate(
                model="dall-e-3",
                prompt=prompt[:3900],
                size="1792x1024",
                quality="standard",
                n=1,
            )
            img_resp = http_requests.get(response.data[0].url, timeout=30)
            img = Image.open(BytesIO(img_resp.content))
            img = img.resize((1280, 720), Image.LANCZOS)
            img.save(output_path, "PNG")
            print(f"[CREATE] DALL-E 3 OK: {output_path}")
            return output_path
        except Exception as e:
            print(f"[CREATE] DALL-E 3 failed: {e}")

    print("[CREATE] All models failed")
    return None


# ═══════════════════════════════════════════════════════════════
# STEP 4: FINISH — Text overlay
# ═══════════════════════════════════════════════════════════════


def _text_zone_box(style_profile: dict, zone_override: str | None = None) -> tuple[int, int, int, int]:
    ts = style_profile.get("typography_system", {})
    zone = (zone_override or ts.get("text_placement", {}).get("primary_zone", "right-half")).lower()
    margin = 54

    if "top" in zone:
        return (90, 42, 1190, 260)
    if "bottom" in zone:
        return (90, 470, 1190, 676)
    if "left" in zone:
        return (margin, 84, 585, 646)
    if "right" in zone:
        return (695, 84, 1226, 646)
    if "center" in zone:
        return (180, 165, 1100, 555)
    return (695, 84, 1226, 646)


def _normalize_color(value: str | None, fallback: str) -> str:
    if not value:
        return fallback
    value = value.strip()
    if len(value) == 7 and value.startswith("#"):
        return value
    if len(value) == 4 and value.startswith("#"):
        return "#" + "".join(ch * 2 for ch in value[1:])
    return fallback


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    words = text.split()
    if not words:
        return []

    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def _measure_lines(draw: ImageDraw.ImageDraw, lines: list[str], font: ImageFont.FreeTypeFont, line_gap: int) -> tuple[int, int]:
    width = 0
    height = 0
    for i, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line, font=font)
        width = max(width, bbox[2] - bbox[0])
        height += bbox[3] - bbox[1]
        if i < len(lines) - 1:
            height += line_gap
    return width, height


def _fit_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    box: tuple[int, int, int, int],
    max_size: int,
    min_size: int = 34,
) -> tuple[ImageFont.FreeTypeFont, list[str], int, int, int]:
    max_width = box[2] - box[0]
    max_height = box[3] - box[1]

    for size in range(max_size, min_size - 1, -2):
        font = _get_font(size)
        line_gap = max(6, size // 10)
        lines = _wrap_text(draw, text, font, max_width)
        width, height = _measure_lines(draw, lines, font, line_gap)
        if width <= max_width and height <= max_height:
            return font, lines, line_gap, width, height

    font = _get_font(min_size)
    line_gap = max(4, min_size // 10)
    lines = _wrap_text(draw, text, font, max_width)
    width, height = _measure_lines(draw, lines, font, line_gap)
    return font, lines, line_gap, width, height


def _draw_text_block(
    img: Image.Image,
    text: str,
    box: tuple[int, int, int, int],
    color: str,
    outline_color: str,
    max_font_size: int,
    anchor: str = "center",
    add_dark_overlay: bool = False,
    outline_width: int | None = None,
) -> None:
    if not text:
        return

    draw = ImageDraw.Draw(img)
    font, lines, line_gap, block_w, block_h = _fit_text(draw, text, box, max_font_size)
    font_size = int(getattr(font, "size", max_font_size))

    if anchor == "left":
        x = box[0]
    elif anchor == "right":
        x = box[2] - block_w
    else:
        x = box[0] + ((box[2] - box[0] - block_w) // 2)
    y = box[1] + ((box[3] - box[1] - block_h) // 2)

    pad_x = max(16, font_size // 5)
    pad_y = max(10, font_size // 8)
    if add_dark_overlay:
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        overlay_draw = ImageDraw.Draw(overlay)
        overlay_draw.rounded_rectangle(
            (x - pad_x, y - pad_y, x + block_w + pad_x, y + block_h + pad_y),
            radius=14,
            fill=(0, 0, 0, 118),
        )
        img.alpha_composite(overlay)
        draw = ImageDraw.Draw(img)

    stroke_width = outline_width if outline_width is not None else max(3, font_size // 18)
    current_y = y
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        line_w = bbox[2] - bbox[0]
        line_h = bbox[3] - bbox[1]
        line_x = x if anchor == "left" else x + block_w - line_w if anchor == "right" else x + ((block_w - line_w) // 2)
        draw.text(
            (line_x, current_y),
            line,
            fill=color,
            font=font,
            stroke_width=stroke_width,
            stroke_fill=outline_color,
        )
        current_y += line_h + line_gap


def _draw_rich_text_block(
    img: Image.Image,
    lines_info: list[dict],
    box: tuple[int, int, int, int],
    outline_color: str,
    max_font_size: int,
    anchor: str = "center",
    add_dark_overlay: bool = False,
    outline_width: int | None = None,
) -> None:
    clean_lines = [
        {
            "text": str(line.get("text", "")).strip(),
            "color": _normalize_color(line.get("color"), "#FFFFFF"),
        }
        for line in lines_info
        if str(line.get("text", "")).strip()
    ]
    if not clean_lines:
        return

    draw = ImageDraw.Draw(img)
    max_width = box[2] - box[0]
    max_height = box[3] - box[1]

    chosen = None
    for size in range(max_font_size, 34 - 1, -2):
        font = _get_font(size)
        gap = max(4, size // 14)
        measured = []
        width = 0
        height = 0
        for line in clean_lines:
            bbox = draw.textbbox((0, 0), line["text"], font=font)
            line_w = bbox[2] - bbox[0]
            line_h = bbox[3] - bbox[1]
            measured.append((line, line_w, line_h))
            width = max(width, line_w)
            height += line_h
        height += gap * (len(clean_lines) - 1)
        if width <= max_width and height <= max_height:
            chosen = (font, gap, measured, width, height)
            break

    if chosen is None:
        font = _get_font(34)
        gap = 4
        measured = []
        width = 0
        height = 0
        for line in clean_lines:
            bbox = draw.textbbox((0, 0), line["text"], font=font)
            line_w = bbox[2] - bbox[0]
            line_h = bbox[3] - bbox[1]
            measured.append((line, line_w, line_h))
            width = max(width, line_w)
            height += line_h
        height += gap * (len(clean_lines) - 1)
        chosen = (font, gap, measured, width, height)

    font, gap, measured, block_w, block_h = chosen
    font_size = int(getattr(font, "size", max_font_size))
    if anchor == "left":
        x = box[0]
    elif anchor == "right":
        x = box[2] - block_w
    else:
        x = box[0] + ((box[2] - box[0] - block_w) // 2)
    y = box[1] + ((box[3] - box[1] - block_h) // 2)

    pad_x = max(18, font_size // 5)
    pad_y = max(12, font_size // 9)
    if add_dark_overlay:
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        overlay_draw = ImageDraw.Draw(overlay)
        overlay_draw.rounded_rectangle(
            (x - pad_x, y - pad_y, x + block_w + pad_x, y + block_h + pad_y),
            radius=10,
            fill=(255, 255, 255, 226),
        )
        img.alpha_composite(overlay)
        draw = ImageDraw.Draw(img)

    stroke_width = outline_width if outline_width is not None else max(2, font_size // 28)
    current_y = y
    for line, line_w, line_h in measured:
        line_x = x if anchor == "left" else x + block_w - line_w if anchor == "right" else x + ((block_w - line_w) // 2)
        draw.text(
            (line_x, current_y),
            line["text"],
            fill=line["color"],
            font=font,
            stroke_width=stroke_width,
            stroke_fill=outline_color,
        )
        current_y += line_h + gap


def _placement_to_text_info(text_info: dict, style_profile: dict) -> dict:
    """Normalize legacy creative-brief text and analyzer placement JSON."""
    ts = style_profile.get("typography_system", {})
    text_colors = ts.get("text_colors", {})

    if isinstance(text_info.get("primary_text"), dict):
        primary = text_info.get("primary_text", {})
        secondary = text_info.get("secondary_text")
        return {
            "primary_text": primary.get("text", ""),
            "secondary_text": secondary if isinstance(secondary, dict) else None,
            "x": primary.get("x"),
            "y": primary.get("y"),
            "font_size": primary.get("font_size"),
            "text_color": primary.get("color"),
            "outline_color": primary.get("outline_color"),
            "outline_width": primary.get("outline_width"),
            "anchor": primary.get("anchor", "left"),
            "add_dark_overlay": bool(text_info.get("add_dark_overlay", False)),
        }

    return {
        "primary_text": text_info.get("primary_text", ""),
        "secondary_text": text_info.get("secondary_text"),
        "text_color": text_info.get("text_color") or text_colors.get("primary_text_color", "#FFFFFF"),
        "outline_color": text_info.get("outline_color") or text_colors.get("outline_color", "#000000"),
        "anchor": "center",
        "add_dark_overlay": bool(text_info.get("add_dark_overlay", False)),
    }


def add_text_overlay(image_path: str, text_info: dict, style_profile: dict, output_path: str | None = None) -> str:
    img = Image.open(image_path).convert("RGBA")
    normalized = _placement_to_text_info(text_info, style_profile)
    rich_lines = text_info.get("lines")
    if isinstance(rich_lines, list) and any(str(line.get("text", "")).strip() for line in rich_lines if isinstance(line, dict)):
        if normalized.get("x") is not None and normalized.get("y") is not None:
            x = int(normalized["x"])
            y = int(normalized["y"])
            anchor = str(normalized.get("anchor") or "center").lower()
            if anchor == "center":
                box = (max(54, x - 430), max(40, y - 145), min(1226, x + 430), min(680, y + 210))
            elif anchor == "right":
                box = (max(54, x - 620), max(40, y - 120), min(1226, x), min(680, y + 235))
            else:
                box = (max(54, x), max(40, y - 20), min(1226, x + 650), min(680, y + 260))
        else:
            box = _text_zone_box(style_profile, str(text_info.get("placement") or "center"))
            anchor = str(normalized.get("anchor") or "center").lower()
        _draw_rich_text_block(
            img,
            rich_lines,
            box,
            _normalize_color(normalized.get("outline_color"), "#FFFFFF"),
            int(normalized.get("font_size") or 100),
            anchor=anchor if anchor in {"left", "center", "right"} else "center",
            add_dark_overlay=bool(text_info.get("add_dark_overlay", True)),
            outline_width=normalized.get("outline_width"),
        )
        final = img.convert("RGB")
        out = output_path or image_path.replace("_base.png", "_final.png")
        final.save(out, "PNG")
        print(f"[FINISH] Text overlay: {out}")
        return out

    text = normalized.get("primary_text", "")
    if not text:
        final = img.convert("RGB")
        out = output_path or image_path.replace("_base.png", "_final.png")
        final.save(out, "PNG")
        return out

    text_color = _normalize_color(normalized.get("text_color"), "#FFFFFF")
    outline_color = _normalize_color(normalized.get("outline_color"), "#000000")
    anchor = str(normalized.get("anchor") or "center").lower()
    max_font_size = int(normalized.get("font_size") or (102 if len(text) <= 12 else 86 if len(text) <= 22 else 72))

    if normalized.get("x") is not None and normalized.get("y") is not None:
        x = int(normalized["x"])
        y = int(normalized["y"])
        if anchor == "center":
            box = (max(54, x - 360), max(40, y - 120), min(1226, x + 360), min(680, y + 160))
        elif anchor == "right":
            box = (max(54, x - 560), max(40, y - 120), min(1226, x), min(680, y + 180))
        else:
            box = (max(54, x), max(40, y - 20), min(1226, x + 560), min(680, y + 220))
    else:
        box = _text_zone_box(style_profile)

    _draw_text_block(
        img,
        text,
        box,
        text_color,
        outline_color,
        max_font_size,
        anchor=anchor if anchor in {"left", "center", "right"} else "center",
        add_dark_overlay=bool(normalized.get("add_dark_overlay", False)),
        outline_width=normalized.get("outline_width"),
    )

    secondary = normalized.get("secondary_text")
    if isinstance(secondary, dict) and secondary.get("text"):
        secondary_box = (
            max(54, int(secondary.get("x", box[0]))),
            max(40, int(secondary.get("y", box[1] + 155))),
            min(1226, int(secondary.get("x", box[0])) + 500),
            min(690, int(secondary.get("y", box[1] + 155)) + 120),
        )
        _draw_text_block(
            img,
            secondary["text"],
            secondary_box,
            _normalize_color(secondary.get("color"), text_color),
            _normalize_color(secondary.get("outline_color"), outline_color),
            int(secondary.get("font_size", max(42, max_font_size * 0.6))),
            anchor=str(secondary.get("anchor", anchor)).lower(),
            add_dark_overlay=False,
            outline_width=secondary.get("outline_width"),
        )

    final = img.convert("RGB")
    out = output_path or image_path.replace("_base.png", "_final.png")
    final.save(out, "PNG")
    print(f"[FINISH] Text overlay: {out}")
    return out


def _higgsfield_jobs(payload: object) -> list[dict]:
    if isinstance(payload, dict):
        return [payload]
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    return []


def _higgsfield_failed(run_result: dict) -> bool:
    return any(job.get("status") == "failed" for job in _higgsfield_jobs(run_result.get("json")))


def _higgsfield_failure_message(run_result: dict) -> str:
    for job in _higgsfield_jobs(run_result.get("json")):
        if job.get("status") == "failed":
            return f"Higgsfield job {job.get('id', '')} failed without a provider error message.".strip()
    return run_result.get("stderr") or run_result.get("stdout") or "Higgsfield CLI failed"


def _normalize_thumbnail_size(path: str, output_dir: str) -> str:
    img = Image.open(path).convert("RGB")
    if img.size == (1280, 720):
        img.save(path, "PNG")
        return path

    original_path = os.path.join(output_dir, "thumbnail_base_2k.png")
    if os.path.abspath(path) != os.path.abspath(original_path):
        shutil.copyfile(path, original_path)
    img = img.resize((1280, 720), Image.LANCZOS)
    img.save(path, "PNG")
    print(f"[CREATE] Normalized Higgsfield output to 1280x720: {path}")
    return path


def _record_learning_safely(session_id: str, output_dir: str, result: dict, stage: str) -> None:
    try:
        from backend.learning import record_generation_learning

        entry = record_generation_learning(session_id, result, output_dir, stage=stage)
        result["learning_entry"] = entry
        print(f"[LEARN] Logged generation learning for {session_id}")
    except Exception as e:
        print(f"[LEARN] Learning log skipped: {e}")


# ═══════════════════════════════════════════════════════════════
# MAIN PIPELINE
# ═══════════════════════════════════════════════════════════════

def generate_thumbnail(
    style_profile: dict,
    transcript: str,
    video_title: str,
    reference_thumbnail_paths: list[str],
    reference_public_urls: list[str] | None = None,
    session_id: str = "default",
    channel_name: str = "",
    youtuber_face_url: str = "",
    guest_face_url: str = "",
    quality_check: bool = True,
    provider: str = "higgsfield",
    run_higgsfield: bool = False,
    character_references: list[dict] | None = None,
    topic_references: list[dict] | None = None,
    render_text_in_model: bool = True,
    higgsfield_model: str | None = None,
    higgsfield_quality: str | None = None,
    higgsfield_resolution: str | None = None,
) -> dict:
    """
    Full pipeline:
    1. STUDY: Vision LLM extracts visual DNA from reference thumbnails
    2. DESIGN: LLM writes specific image prompt for this video
    3. CREATE: Higgsfield CLI prepares/runs Nano Banana Pro with reference thumbnails
       (PiAPI/DALL-E remain explicit fallback providers)
    4. FINISH: accept model-rendered typography by default, with Pillow overlay only as repair fallback
    """
    output_dir = os.path.join(GENERATED_DIR, session_id)
    os.makedirs(output_dir, exist_ok=True)
    from backend.orchestration import build_reference_manifest, write_orchestration_files

    reference_manifest = build_reference_manifest(reference_thumbnail_paths, character_references, topic_references)
    orchestration_files = write_orchestration_files(output_dir, reference_manifest)

    # Step 1: STUDY
    visual_dna = extract_visual_dna(reference_thumbnail_paths, style_profile, channel_name)
    with open(os.path.join(output_dir, "visual_dna.json"), "w") as f:
        json.dump(visual_dna, f, indent=2)

    # Step 2: DESIGN
    has_guest = bool(guest_face_url) or any(
        ref.get("role") in {"guest", "cohost", "person"} for ref in (character_references or [])
    )
    creative_brief = design_thumbnail(visual_dna, transcript, video_title, has_guest, reference_manifest)
    with open(os.path.join(output_dir, "creative_brief.json"), "w") as f:
        json.dump(creative_brief, f, indent=2)

    # Step 3: CREATE — Higgsfield CLI primary, PiAPI/DALL-E fallback
    if provider == "higgsfield":
        from backend.higgsfield_cli import (
            download_image,
            extract_first_image_url,
            run_higgsfield_package,
            write_higgsfield_package,
        )

        package = write_higgsfield_package(
            output_dir=output_dir,
            creative_brief=creative_brief,
            visual_dna=visual_dna,
            reference_thumbnail_paths=reference_thumbnail_paths,
            reference_manifest=reference_manifest,
            model=higgsfield_model or HIGGSFIELD_IMAGE_MODEL,
            quality=higgsfield_quality,
            resolution=higgsfield_resolution,
        )

        if not run_higgsfield:
            result = {
                "status": "prepared",
                "provider": "higgsfield_cli",
                "creative_brief": creative_brief,
                "visual_dna": visual_dna,
                "text_overlay": creative_brief.get("text_overlay", {}),
                "higgsfield_package": package,
                "reference_manifest": reference_manifest,
                "orchestration_files": orchestration_files,
            }
            _record_learning_safely(session_id, output_dir, result, stage="prepared")
            return result

        print("[CREATE] Running Higgsfield CLI...")
        run_result = run_higgsfield_package(package, wait=True)
        with open(os.path.join(output_dir, "higgsfield_result.json"), "w") as f:
            json.dump(run_result, f, indent=2)

        if run_result.get("returncode") != 0 or _higgsfield_failed(run_result):
            print(f"[CREATE] Higgsfield failed: {_higgsfield_failure_message(run_result)[:500]}")
            if provider == "higgsfield":
                result = {
                    "status": "failed",
                    "provider": "higgsfield_cli",
                    "error": _higgsfield_failure_message(run_result),
                    "creative_brief": creative_brief,
                    "visual_dna": visual_dna,
                    "higgsfield_package": package,
                    "higgsfield_result": run_result,
                    "reference_manifest": reference_manifest,
                    "orchestration_files": orchestration_files,
                }
                _record_learning_safely(session_id, output_dir, result, stage="failed")
                return result

        image_url = extract_first_image_url(run_result)
        if not image_url:
            result = {
                "status": "submitted",
                "provider": "higgsfield_cli",
                "creative_brief": creative_brief,
                "visual_dna": visual_dna,
                "text_overlay": creative_brief.get("text_overlay", {}),
                "higgsfield_package": package,
                "higgsfield_result": run_result,
                "reference_manifest": reference_manifest,
                "orchestration_files": orchestration_files,
                "message": "Higgsfield job ran, but no downloadable image URL was found in CLI output.",
            }
            _record_learning_safely(session_id, output_dir, result, stage="submitted")
            return result

        base_path = os.path.join(output_dir, "thumbnail_base.png")
        try:
            download_image(image_url, base_path)
            _normalize_thumbnail_size(base_path, output_dir)
        except Exception as e:
            result = {
                "status": "submitted",
                "provider": "higgsfield_cli",
                "creative_brief": creative_brief,
                "visual_dna": visual_dna,
                "text_overlay": creative_brief.get("text_overlay", {}),
                "higgsfield_package": package,
                "higgsfield_result": run_result,
                "reference_manifest": reference_manifest,
                "orchestration_files": orchestration_files,
                "image_url": image_url,
                "message": f"Higgsfield output URL found, but download failed: {e}",
            }
            _record_learning_safely(session_id, output_dir, result, stage="submitted")
            return result

        base_image = base_path

    else:
        # Build reference URLs for PiAPI
        # Reference images: existing thumbnails (for style) + face photos (for face matching)
        all_ref_urls = []

        # Add YouTuber face first (highest priority reference)
        if youtuber_face_url:
            all_ref_urls.append(youtuber_face_url)

        # Add guest face
        if guest_face_url:
            all_ref_urls.append(guest_face_url)

        # Add existing thumbnail URLs (public YouTube CDN URLs — PiAPI can access these)
        if reference_public_urls:
            all_ref_urls.extend(reference_public_urls[:10])

        # Limit to 14 (PiAPI max)
        all_ref_urls = all_ref_urls[:14]

        base_path = os.path.join(output_dir, "thumbnail_base.png")
        image_prompt = creative_brief.get("image_prompt", "")

        # Prepend instruction about reference images
        if all_ref_urls:
            ref_instruction = "Use the provided reference images to match the visual style, color grading, composition, and the person's face EXACTLY. Generate a NEW thumbnail in the same style for the content described below.\n\n"
            image_prompt = ref_instruction + image_prompt

        base_image = generate_image(image_prompt, base_path, all_ref_urls)

        if not base_image:
            result = {
                "status": "failed",
                "error": "Image generation failed",
                "creative_brief": creative_brief,
                "visual_dna": visual_dna,
                "reference_manifest": reference_manifest,
                "orchestration_files": orchestration_files,
            }
            _record_learning_safely(session_id, output_dir, result, stage="failed")
            return result

    # Step 4: FINISH
    text_info = creative_brief.get("text_overlay", {})
    text_generation = creative_brief.get("text_generation") or {}
    text_mode = str(text_generation.get("mode") or "model_text").lower()
    placement = None
    final_path = os.path.join(output_dir, "thumbnail_final.png")
    if text_mode == "model_text" and render_text_in_model:
        img = Image.open(base_image).convert("RGB")
        img.save(final_path, "PNG")
        final_image = final_path
        print(f"[FINISH] Accepted model-rendered headline: {final_path}")
    else:
        try:
            from backend.analyzer import get_text_placement

            placement = get_text_placement(style_profile, text_info, base_image)
            with open(os.path.join(output_dir, "text_placement.json"), "w") as f:
                json.dump(placement, f, indent=2)
        except Exception as e:
            print(f"[FINISH] Smart placement skipped: {e}")

        final_image = add_text_overlay(base_image, placement or text_info, style_profile, final_path)

    quality_report = None
    if quality_check:
        try:
            from backend.quality import evaluate_thumbnail_quality

            quality_report = evaluate_thumbnail_quality(
                style_profile=style_profile,
                visual_dna=visual_dna,
                creative_brief=creative_brief,
                reference_thumbnail_paths=reference_thumbnail_paths,
                base_image_path=base_image,
                final_image_path=final_image,
            )
            with open(os.path.join(output_dir, "quality_report.json"), "w") as f:
                json.dump(quality_report, f, indent=2)
            print(f"[QA] Overall score: {quality_report.get('overall_score', 'N/A')}/100")
        except Exception as e:
            print(f"[QA] Quality check skipped: {e}")

    result = {
        "status": "success",
        "provider": "higgsfield_cli" if provider == "higgsfield" else "piapi_or_dalle",
        "base_image": base_image,
        "final_image": final_image,
        "creative_brief": creative_brief,
        "visual_dna": visual_dna,
        "text_overlay": text_info,
        "text_placement": placement,
        "quality_report": quality_report,
        "reference_manifest": reference_manifest,
        "orchestration_files": orchestration_files,
    }
    _record_learning_safely(session_id, output_dir, result, stage="success")
    return result

def iterate_thumbnail(previous_image_path: str, user_feedback: str, style_profile: dict, visual_dna: dict | None = None, output_path: str | None = None) -> str | None:
    if not output_path:
        output_path = f"{os.path.splitext(previous_image_path)[0]}_iter_{int(time.time())}.png"

    host = visual_dna.get("host_appearance", "a person") if visual_dna else "a person"
    colors = visual_dna.get("color_signature", "#FF0000, #000000") if visual_dna else "#FF0000, #000000"

    if not USE_OPENROUTER:
        prompt = (
            f"Create one refined text-free YouTube thumbnail based on the previous image direction. "
            f"Apply this feedback: {user_feedback}. Keep the same channel color register ({colors}), "
            "strong face-first hierarchy, clean typography-safe negative space, realistic photographic finish, "
            "no text, no letters, no numbers, no logos, no watermarks anywhere in the image."
        )
        return generate_image(prompt, output_path)

    brief = f"""Rewrite a YouTube thumbnail prompt based on creator feedback.

THE HOST: {host}
CHANNEL COLORS: {colors}
FEEDBACK: "{user_feedback}"

Write one vivid paragraph for DALL-E 3 / Nano Banana Pro. Include the host's full physical description. Match the channel's color palette.
End with: No text, no words, no letters, no numbers, no watermarks anywhere in the image.

Return JSON: {{"image_prompt": "the prompt"}}"""

    try:
        response = _get_openrouter_client().chat.completions.create(
            model="google/gemini-2.0-flash-lite-001",
            messages=[{"role": "user", "content": brief}],
            temperature=0.7, max_tokens=1000,
        )
        raw = response.choices[0].message.content.strip()
        if raw.startswith("```"):
            lines = raw.split("\n")
            raw = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
        result = json.loads(raw) if raw.lstrip().startswith("{") else json.loads(raw[raw.find("{"):raw.rfind("}") + 1])
        prompt = result.get("image_prompt", "")
    except Exception as e:
        print(f"[ITERATE] LLM failed: {e}")
        prompt = f"YouTube thumbnail. {host}. {user_feedback}. {colors}. No text no words no letters."

    return generate_image(prompt, output_path)

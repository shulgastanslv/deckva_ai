"""Pick the OpenRouter model for each generation job."""
from __future__ import annotations

import os

ROUTES = {
    "analyze": os.getenv("OPENROUTER_ANALYZE_MODEL", "google/gemini-3.5-flash-lite"),
    "copy": os.getenv("OPENROUTER_COPY_MODEL", "anthropic/claude-sonnet-5.6"),
    "astra": os.getenv("OPENROUTER_ASTRA_MODEL", "openai/gpt-6.3-astra"),
    "vision": os.getenv("OPENROUTER_VISION_MODEL", "google/gemini-3.8-flash"),
    "image": os.getenv("OPENROUTER_IMAGE_MODEL", "bytedance-seed/seedream-5-5"),
    "image_text": os.getenv("OPENROUTER_IMAGE_TEXT_MODEL", "openai/gpt-image-2.6-sunburst"),
    "video": os.getenv("OPENROUTER_VIDEO_MODEL", "bytedance/seedance-2.6"),
    "video_fast": os.getenv("OPENROUTER_VIDEO_FAST_MODEL", "bytedance/seedance-2.6-flash"),
}

_TITLE_TASK = {
    "design-analyze": "analyze",
    "carousel-analyze": "analyze",
    "style-picker": "analyze",
    "photo-queries": "analyze",
    "editorial-carousel": "copy",
    "agent-carousel": "copy",
    "agent-presentation": "astra",
    "agent-text": "copy",
    "agent-ad": "astra",
    "agent-reel": "astra",
    "agent-image": "copy",
    "agent-video": "copy",
    "astra-frames": "astra",
    "humanize-copy": "copy",
    "threads-hook-copy": "copy",
    "user-image-vision": "vision",
    "reference-orchestrator": "vision",
    "photo-selection": "vision",
    "deckva-describe": "vision",
}


def for_task(task: str) -> str:
    return ROUTES.get(task) or ROUTES["copy"]


def for_title(title: str | None, explicit: str | None = None) -> str:
    if explicit:
        return explicit
    task = _TITLE_TASK.get(str(title or ""), "copy")
    return for_task(task)


def image_for(fmt: str | None = None) -> str:
    if str(fmt or "") in {"ad", "creative", "presentation", "reel"}:
        return ROUTES["image_text"]
    return ROUTES["image"]


def catalog() -> dict:
    return {
        "routes": dict(ROUTES),
        "why": {
            "analyze": "Fast structured decisions: format, questions, style.",
            "copy": "Post copy, hooks, and prompts for photo and video.",
            "astra": "Plans ads, presentations, and reel frames before image generation.",
            "vision": "Reads attached photos, palettes, and candidate images.",
            "image": "Seedream photos and standalone images.",
            "image_text": "GPT Image frames where type and layout must stay readable.",
            "video": "Seedance video.",
            "video_fast": "Cheaper draft video.",
        },
    }

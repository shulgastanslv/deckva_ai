"""Pick the OpenRouter model for each generation job."""
from __future__ import annotations

import os

ROUTES = {
    "analyze": os.getenv("OPENROUTER_ANALYZE_MODEL", "google/gemini-3.5-flash-lite"),
    "copy": os.getenv("OPENROUTER_COPY_MODEL", "anthropic/claude-sonnet-5.6"),
    "vision": os.getenv("OPENROUTER_VISION_MODEL", "google/gemini-3.8-flash"),
    "image": os.getenv("OPENROUTER_IMAGE_MODEL", "google/gemini-nano-banana-3"),
    "image_text": os.getenv("OPENROUTER_IMAGE_TEXT_MODEL", "openai/gpt-image-2.6-flare"),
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
    "agent-presentation": "copy",
    "agent-text": "copy",
    "agent-ad": "copy",
    "agent-reel": "copy",
    "agent-image": "copy",
    "agent-video": "copy",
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
    if str(fmt or "") in {"ad", "creative"}:
        return ROUTES["image_text"]
    return ROUTES["image"]


def catalog() -> dict:
    return {
        "routes": dict(ROUTES),
        "why": {
            "analyze": "Fast structured decisions: format, questions, style.",
            "copy": "Best practical writing quality for hooks, slides, ads, and presentations.",
            "vision": "Reads attached photos, palettes, and candidate images.",
            "image": "Photoreal social images.",
            "image_text": "Ad creatives where type and layout must stay readable.",
            "video": "Photoreal reels and short video.",
            "video_fast": "Cheaper draft video.",
        },
    }

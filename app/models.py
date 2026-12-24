"""OpenRouter models for analysis, design, images, and video."""
from __future__ import annotations

import os

ROUTES = {
    "analyze": os.getenv("OPENROUTER_ANALYZE_MODEL", "google/gemini-3.5-flash-lite"),
    "copy": os.getenv("OPENROUTER_COPY_MODEL", "anthropic/claude-sonnet-5.6"),
    "astra": os.getenv("OPENROUTER_ASTRA_MODEL", "anthropic/claude-sonnet-5.6"),
    "orchestrator": os.getenv("OPENROUTER_ORCHESTRATOR_MODEL", "anthropic/claude-sonnet-5.6"),
    "vision": os.getenv("OPENROUTER_VISION_MODEL", "google/gemini-3.8-flash"),
    "fallback": os.getenv("OPENROUTER_FALLBACK_MODEL", "google/gemini-3.8-flash"),
    "image": os.getenv("OPENROUTER_IMAGE_MODEL", "google/gemini-nano-banana-3"),
    "image_fast": os.getenv("OPENROUTER_IMAGE_FAST_MODEL", "google/gemini-nano-banana-2.1"),
    "video": os.getenv("OPENROUTER_VIDEO_MODEL", "bytedance/seedance-2.6"),
    "video_fast": os.getenv("OPENROUTER_VIDEO_FAST_MODEL", "bytedance/seedance-2.6-flash"),
}

_TITLE_TASK = {
    "design-analyze": "analyze",
    "carousel-analyze": "analyze",
    "orchestrator-design": "orchestrator",
    "astra-copy": "astra",
    "orchestrator-place": "orchestrator",
    "agent-text": "copy",
    "agent-image": "copy",
    "agent-ad": "copy",
    "agent-video": "copy",
    "user-image-vision": "vision",
    "deckva-describe": "vision",
    "carousel-pin-convert": "vision",
    "carousel-bg-check": "vision",
    "style-reference-queries": "analyze",
    "style-reference-read": "vision",
}


def for_task(task: str) -> str:
    return ROUTES.get(task) or ROUTES["copy"]


def for_title(title: str | None, explicit: str | None = None) -> str:
    if explicit:
        return explicit
    task = _TITLE_TASK.get(str(title or ""), "copy")
    return for_task(task)


def image_for(fmt: str | None = None) -> str:
    del fmt
    return ROUTES["image"]


def catalog() -> dict:
    return {
        "routes": dict(ROUTES),
        "why": {
            "analyze": "Fast structured decisions: format and clarifying questions.",
            "copy": "Post copy and media prompts.",
            "astra": "Writes slide groups, cards, and image prompts step by step.",
            "orchestrator": "Chooses the design system, layouts, and final text placement.",
            "vision": "Reads attached photos and library images.",
            "fallback": "Used when the primary chat model is blocked in the region.",
            "image": "Nano Banana 3 photos, slide visuals, and finished ad creatives.",
            "image_fast": "Same-price Nano Banana fallback.",
            "video": "Seedance 2.6 video.",
            "video_fast": "Cheaper Seedance draft video.",
        },
    }

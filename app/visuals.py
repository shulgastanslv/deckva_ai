"""Pick a supporting image from Are.na or generate one."""
from __future__ import annotations

import logging
import random
from typing import Any

import config
import media
from search import search_arena_for_images

_LOG = logging.getLogger(__name__)


def choose_source(*, arena_chance: float = 0.65) -> str:
    return "arena" if random.random() < arena_chance else "generate"


def pick_image(
    topic: str,
    *,
    heading: str = "",
    queries: list[str] | None = None,
    arena_chance: float = 0.65,
) -> dict[str, Any]:
    source = choose_source(arena_chance=arena_chance)
    url = ""
    used = source
    if source == "arena":
        url = _from_arena(topic, heading=heading, queries=queries)
        if not url:
            used = "generate"
            url = _from_model(topic, heading)
    else:
        url = _from_model(topic, heading)
        if not url:
            used = "arena"
            url = _from_arena(topic, heading=heading, queries=queries)
    return {"source": used if url else "none", "url": url}


def _from_arena(topic: str, *, heading: str, queries: list[str] | None) -> str:
    token = config.optional_env("ARENA_TOKEN")
    if not token:
        return ""
    try:
        urls = search_arena_for_images(
            topic=topic,
            count=1,
            bearer_token=token,
            queries=queries,
            heading=heading,
            image_prompt=topic,
        )
    except Exception as exc:  # noqa: BLE001
        _LOG.warning("Are.na image skipped: %s", type(exc).__name__)
        return ""
    return urls[0] if urls else ""


def _from_model(topic: str, heading: str) -> str:
    prompt = (
        f"Editorial photograph for a social post. {heading or topic}. "
        "Natural light, no text, no logo, no watermark."
    )
    try:
        result = media.generate_image(prompt, aspect_ratio="3:4", n=1)
    except Exception as exc:  # noqa: BLE001
        _LOG.warning("Image generation skipped: %s", type(exc).__name__)
        return ""
    images = result.get("images") if isinstance(result, dict) else None
    if not isinstance(images, list) or not images:
        return ""
    first = images[0]
    if isinstance(first, dict):
        return str(first.get("url") or first.get("b64_json") or "")
    return str(first or "")

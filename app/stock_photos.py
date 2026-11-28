"""Stock image search is disabled.

Empty photo slots are drawn as designed placeholders by the templates.
User uploads still pass through as their own image sources.
"""

from __future__ import annotations

from typing import Any


def stock_photos_enabled() -> bool:
    return False


async def search_stock_photo(
    prompt: str,
    *,
    salt: str = "",
    slide_index: int = 0,
    orientation: str = "portrait",
    used_ids: set[str] | None = None,
) -> str | None:
    del prompt, salt, slide_index, orientation, used_ids
    return None


async def fill_slide_photos_from_prompts(
    *,
    slides: list[Any],
    slide_photos: list[str],
    topic: str,
    salt: str,
    has_cover: bool,
    orientation: str = "portrait",
) -> list[str]:
    del topic, salt, has_cover, orientation
    n = len(slides)
    photos = list(slide_photos) + [""] * max(0, n - len(slide_photos))
    return photos[:n]

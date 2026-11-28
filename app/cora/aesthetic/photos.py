"""User photos for aesthetic slots. Empty slots stay as drawn placeholders."""

from __future__ import annotations

from typing import Any

from app.cover_media import resolve_cover_src
from app.schemas import SlideContent
from app.templates.aesthetic import aesthetic_variant_for, photo_slot_count, pick_cover_variant


async def _resolve_row(row: list[str]) -> list[str]:
    out: list[str] = []
    for src in row:
        if not (src or "").strip():
            out.append("")
            continue
        try:
            out.append(await resolve_cover_src(src))
        except Exception:
            out.append("")
    return out


async def build_aesthetic_photo_sets(
    *,
    slides: list[SlideContent],
    slide_photos: list[str],
    topic: str,
    salt: str,
    seed: int | str | None = None,
    design: dict[str, Any] | None = None,
    orientation: str = "portrait",
    use_stock: bool = False,
) -> list[list[str]]:
    """One photo list per slide. Only images the user already provided are filled in."""
    del topic, orientation, use_stock
    design = dict(design or {})
    if not str(design.get("aestheticCoverVariant") or "").strip():
        design["aestheticCoverVariant"] = pick_cover_variant(seed if seed is not None else salt)

    n = len(slides)
    sets: list[list[str]] = []
    for i, _slide in enumerate(slides):
        variant = aesthetic_variant_for(index=i, total=n, design=design)
        slots = photo_slot_count(variant)
        row = [""] * slots
        primary = slide_photos[i] if i < len(slide_photos) else ""
        if slots and (primary or "").strip():
            row[0] = primary.strip()
        sets.append(row)

    return [await _resolve_row(row) for row in sets]

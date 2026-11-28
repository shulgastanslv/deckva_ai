"""Aesthetic skill — paper cards, rounded photo tiles, friendly sans.

Layouts follow the editorial wireframes:
1. collage — 2×2 rounded tiles, short title in the cross
2. stack   — paired eyebrows, big heading, two supporting lines, // footer
3. trio    — three staggered rounded tiles, heading in the pocket, // footer
4. cta     — same type stack, invitation as the big line

LLM only fills SlideContent. Geometry lives here. No stock-photo search.
"""

from __future__ import annotations

import random
from typing import Any, ClassVar

from app.fonts import Typography, current_font, current_typography, scaled_size
from app.palette import Palette
from app.schemas import CarouselContent, SlideContent
from app.templates.base import (
    SIZE_META,
    L,
    clip,
    image,
    rect,
    slide,
    text_h,
    textbox,
)
from app.templates.default import DefaultTemplate

PAPER = "#F7F4F0"
INK = "#1C1B19"
MUTED = "#6E6862"
LINE = "#D4CEC6"
TILES = (
    "#E6D9CC",
    "#D5E3DA",
    "#E4D7E6",
    "#D5DEEA",
    "#F0E0CC",
    "#E5DCD4",
)

COVER_VARIANTS = ("collage", "stack", "trio")
MID_VARIANTS = ("trio", "stack", "collage")
CTA_VARIANT = "cta"

_LEGACY = {
    "portrait": "trio",
    "editorial": "stack",
    "diptych": "trio",
    "manifesto": "stack",
    "niches": "stack",
    "lookbook": "trio",
    "lifestyle": "stack",
    "cta_soft": "cta",
}

PHOTO_SLOTS: dict[str, int] = {
    "collage": 4,
    "trio": 3,
    "stack": 0,
    "cta": 0,
    "portrait": 3,
    "editorial": 0,
    "diptych": 3,
    "manifesto": 0,
    "niches": 0,
    "cta_soft": 0,
}


def _tile_fill(slot: int) -> str:
    return TILES[slot % len(TILES)]


def _radius(size: float) -> float:
    return max(18.0, min(40.0, size * 0.12))


def _font() -> str:
    return current_font()


def _show_handle() -> bool:
    return bool(current_typography().show_handle)


def _stroke(obj: dict[str, Any], *, color: str = LINE, width: float = 1.75) -> dict[str, Any]:
    obj["stroke"] = color
    obj["strokeWidth"] = width
    return obj


def _tile(
    src: str,
    *,
    left: float,
    top: float,
    width: float,
    height: float,
    slot: int,
) -> list[dict[str, Any]]:
    radius = _radius(min(width, height))
    if (src or "").strip():
        frame = rect(
            left=left,
            top=top,
            width=width,
            height=height,
            fill="",
            rx=radius,
            ry=radius,
            swibp_slot="accent",
        )
        frame["fill"] = ""
        return [
            image(
                src.strip(),
                left=left,
                top=top,
                width=width,
                height=height,
                rx=radius,
                ry=radius,
                swibp_slot="image",
            ),
            _stroke(frame),
        ]
    return [
        _stroke(
            rect(
                left=left,
                top=top,
                width=width,
                height=height,
                fill=_tile_fill(slot),
                rx=radius,
                ry=radius,
                swibp_slot="image",
            )
        )
    ]


def _label(
    text: str,
    *,
    left: float,
    top: float,
    width: float,
    size: int,
    weight: str = "600",
    align: str = "left",
    fill: str = INK,
    role: str | None = None,
    height: float | None = None,
) -> dict[str, Any]:
    return textbox(
        text,
        left=left,
        top=top,
        width=width,
        height=height,
        font_size=size,
        font_family=_font(),
        fill=fill,
        font_weight=weight,
        text_align=align,
        line_height=1.12,
        swibp_style="heading" if weight in {"600", "700"} else "body",
        swibp_role=role,
    )


def _footer(
    lay: L,
    tag: str,
    *,
    handle: str = "",
    dash: bool = False,
) -> list[dict[str, Any]]:
    meta = max(16, scaled_size(SIZE_META, kind="meta") - 1)
    caption = clip(tag, 46).strip().lstrip("/").strip() or "заметка"
    top = lay.h - lay.pad * 0.72 - meta
    objs: list[dict[str, Any]] = [
        _label(
            f"// {caption}",
            left=lay.pad * 0.85,
            top=top,
            width=lay.w * 0.46,
            size=meta,
            weight="500",
            fill=INK,
        )
    ]
    if _show_handle() and handle:
        objs.append(
            _label(
                handle,
                left=lay.w * 0.42,
                top=top,
                width=lay.w * 0.28,
                size=meta,
                weight="500",
                align="center",
                fill=MUTED,
                role="handle",
            )
        )
    elif dash:
        mark_w = 28.0
        objs.append(
            rect(
                left=(lay.w - mark_w) / 2,
                top=top + meta * 0.42,
                width=mark_w,
                height=2.5,
                fill=LINE,
                rx=2,
                ry=2,
                swibp_slot="accent",
            )
        )
    objs.append(
        _label(
            "→",
            left=lay.w - lay.pad * 0.85 - 56,
            top=top - 4,
            width=56,
            size=meta + 10,
            weight="500",
            align="right",
            fill=INK,
        )
    )
    return objs


def _bits(values: list[str], *, limit: int, n: int = 2) -> list[str]:
    out = [clip(v, limit) for v in values if str(v).strip()]
    return out[:n]


def pick_cover_variant(key: str | int | None = None) -> str:
    if key is None or key == "":
        return COVER_VARIANTS[0]
    if isinstance(key, int):
        return COVER_VARIANTS[key % len(COVER_VARIANTS)]
    name = str(key).strip()
    if name in COVER_VARIANTS:
        return name
    if name in _LEGACY:
        return _LEGACY[name]
    return COVER_VARIANTS[sum(ord(c) for c in name) % len(COVER_VARIANTS)]


def aesthetic_variant_for(
    *,
    index: int,
    total: int,
    rng: random.Random | None = None,
    design: dict[str, Any] | None = None,
) -> str:
    design = design or {}
    if index == total - 1 and total > 1:
        return CTA_VARIANT
    if index == 0:
        forced = str(design.get("aestheticCoverVariant") or "").strip()
        if forced:
            return pick_cover_variant(forced)
        if rng is not None:
            return COVER_VARIANTS[rng.randrange(len(COVER_VARIANTS))]
        return COVER_VARIANTS[0]
    # Stable cycle so photo-slot counts and the drawn frame stay the same.
    return MID_VARIANTS[(index - 1) % len(MID_VARIANTS)]


def photo_slot_count(variant: str) -> int:
    name = str(variant or "").strip()
    if name in _LEGACY:
        name = _LEGACY[name]
    return PHOTO_SLOTS.get(name, 0)


class AestheticTemplate(DefaultTemplate):
    """Paper editorial cards. Cover family is chosen per run."""

    skill_id: ClassVar[str | None] = "aesthetic"
    head_size: ClassVar[int] = 46

    def design_defaults(self) -> dict[str, Any]:
        return {
            **super().design_defaults(),
            "photoRatio": 1.0,
            "gridMode": "none",
            "accentBias": 0.15,
            "hasCover": True,
            "mood": "paper_editorial",
        }

    def build_slide(
        self,
        s: SlideContent,
        *,
        index: int,
        total: int,
        lay: L,
        handle: str,
        category: str,
        cover_src: str,
        palette: Palette,
        rng: random.Random,
        design: dict[str, Any] | None = None,
        slide_photo: str = "",
    ) -> dict[str, Any]:
        del palette
        design = self.merge_design(design)
        variant = aesthetic_variant_for(index=index, total=total, rng=rng, design=design)
        sets = design.get("slidePhotoSets") or []
        photos: list[str] = []
        if isinstance(sets, list) and index < len(sets) and isinstance(sets[index], list):
            photos = [str(p or "") for p in sets[index]]
        primary = (slide_photo or "").strip() or ((cover_src or "").strip() if index == 0 else "")
        if photos and primary and not (photos[0] or "").strip():
            photos[0] = primary
        elif not photos and primary:
            photos = [primary]

        has_photo = any((p or "").strip() for p in photos)
        if has_photo and variant == "stack":
            variant = "trio" if index % 2 == 0 else "collage"

        if variant == "collage":
            return self._lay_collage(s, lay, handle, category, photos)
        if variant == "trio":
            return self._lay_trio(s, lay, handle, category, photos)
        return self._lay_stack(s, lay, handle, category, cta=variant == "cta")

    def build_carousel(
        self,
        content: CarouselContent,
        *,
        aspect_ratio: str,
        palette: Palette,
        seed: int | None = None,
        design: dict[str, Any] | None = None,
        slide_photos: list[str] | None = None,
        typography: Typography | None = None,
    ) -> dict[str, Any]:
        out = super().build_carousel(
            content,
            aspect_ratio=aspect_ratio,
            palette=palette,
            seed=seed,
            design=design,
            slide_photos=slide_photos,
            typography=typography,
        )
        out["templateId"] = "aesthetic"
        if isinstance(out.get("design"), dict):
            out["design"]["templateId"] = "aesthetic"
            out["design"].pop("engine", None)
        return out

    def _lay_collage(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        photos: list[str],
    ) -> dict[str, Any]:
        """Four rounded tiles and a short title sitting in the cross."""
        margin = max(36.0, lay.pad * 0.78)
        gap = max(18.0, min(lay.w, lay.h) * 0.022)
        handle_band = 0.0
        if _show_handle() and handle:
            handle_band = scaled_size(SIZE_META, kind="meta") + 16
        cell_w = (lay.w - margin * 2 - gap) / 2
        cell_h = (lay.h - margin - (margin * 0.85 + handle_band) - gap) / 2
        slots = (
            (margin, margin),
            (margin + cell_w + gap, margin),
            (margin, margin + cell_h + gap),
            (margin + cell_w + gap, margin + cell_h + gap),
        )
        objs: list[dict[str, Any]] = []
        for i, (x, y) in enumerate(slots):
            src = photos[i] if i < len(photos) else ""
            objs.extend(_tile(src, left=x, top=y, width=cell_w, height=cell_h, slot=i))

        label = clip(s.heading or category or "заметка", 42)
        size = max(24, min(36, self.head_px - 8))
        chip_w = min(lay.w * 0.62, max(168.0, len(label) * size * 0.56 + 44))
        th = text_h(label, size, chip_w - 36)
        chip_h = th + 22
        left = (lay.w - chip_w) / 2
        top = (margin + cell_h + gap / 2) - chip_h / 2
        chip = rect(
            left=left,
            top=top,
            width=chip_w,
            height=chip_h,
            fill=PAPER,
            rx=16,
            ry=16,
            swibp_slot="accent",
        )
        objs.append(chip)
        objs.append(
            _label(
                label,
                left=left + 18,
                top=top + (chip_h - th) / 2 - 1,
                width=chip_w - 36,
                size=size,
                weight="600",
                align="center",
                height=th,
            )
        )
        if _show_handle() and handle:
            meta = scaled_size(SIZE_META, kind="meta")
            objs.append(
                _label(
                    handle,
                    left=margin,
                    top=lay.h - margin * 0.55 - meta,
                    width=lay.w - margin * 2,
                    size=meta,
                    weight="500",
                    align="right",
                    fill=MUTED,
                    role="handle",
                )
            )
        return slide(PAPER, objs, width=lay.w, height=lay.h)

    def _lay_stack(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        *,
        cta: bool = False,
    ) -> dict[str, Any]:
        """Eyebrows, a large heading, two supporting lines, // footer."""
        pad = lay.pad
        eye = max(18, scaled_size(SIZE_META, kind="meta") + 1)
        head = max(34, min(52, self.head_px + (2 if cta else 0)))
        sub_size = max(20, head - 16)

        heading = clip((s.callout or s.heading) if cta else s.heading, 72)
        if not heading:
            heading = clip(category or "заметка", 48)

        brows = _bits(list(s.badges), limit=28, n=2)
        if cta and s.heading and s.callout:
            hook = clip(s.heading, 28)
            brows = [hook, *[b for b in brows if b != hook]][:2]

        subs = _bits(list(s.items), limit=36, n=2)
        if len(subs) < 2 and (s.body or "").strip():
            parts = [p.strip() for p in s.body.replace(";", "\n").replace(".", "\n").split("\n") if p.strip()]
            for part in parts:
                bit = clip(part, 36)
                if bit and bit not in subs:
                    subs.append(bit)
                if len(subs) >= 2:
                    break
        subs = subs[:2]
        if cta and (s.body or "").strip() and not subs:
            subs = [clip(s.body, 64)]

        title_w = lay.w - pad * 2
        head_h = text_h(heading, head, title_w * 0.86)
        block = 0.0
        if brows:
            block += eye * 1.25 + 26
        block += head_h
        if subs:
            block += 26 + sub_size * 1.35
        footer_reserve = pad + eye
        y = max(pad * 1.15, (lay.h - footer_reserve - block) / 2)

        mid = lay.w / 2
        col_w = lay.w * 0.30
        pair_gap = max(28.0, lay.w * 0.04)
        left_x = mid - pair_gap / 2 - col_w
        right_x = mid + pair_gap / 2

        objs: list[dict[str, Any]] = []
        if len(brows) == 1:
            objs.append(
                _label(
                    brows[0],
                    left=pad,
                    top=y,
                    width=title_w,
                    size=eye,
                    weight="500",
                    align="center",
                    fill=MUTED,
                )
            )
            y += eye * 1.25 + 26
        elif len(brows) >= 2:
            objs.append(_label(brows[0], left=left_x, top=y, width=col_w, size=eye, weight="500", fill=MUTED))
            objs.append(
                _label(brows[1], left=right_x, top=y, width=col_w, size=eye, weight="500", align="right", fill=MUTED)
            )
            y += eye * 1.25 + 26

        objs.append(
            _label(
                heading,
                left=pad + title_w * 0.07,
                top=y,
                width=title_w * 0.86,
                size=head,
                weight="600",
                align="center",
                height=head_h,
            )
        )
        y += head_h + 26

        if len(subs) == 1:
            sub_h = text_h(subs[0], sub_size, title_w * 0.76)
            objs.append(
                _label(
                    subs[0],
                    left=pad + title_w * 0.12,
                    top=y,
                    width=title_w * 0.76,
                    size=sub_size,
                    weight="500",
                    align="center",
                    fill=INK,
                    height=sub_h,
                )
            )
        elif len(subs) >= 2:
            left_h = text_h(subs[0], sub_size, col_w)
            right_h = text_h(subs[1], sub_size, col_w)
            objs.append(
                _label(
                    subs[0],
                    left=left_x,
                    top=y,
                    width=col_w,
                    size=sub_size,
                    weight="600",
                    height=left_h,
                )
            )
            objs.append(
                _label(
                    subs[1],
                    left=right_x,
                    top=y,
                    width=col_w,
                    size=sub_size,
                    weight="600",
                    align="right",
                    height=right_h,
                )
            )

        tag = s.tag or (s.body if not cta else "") or category
        if cta and s.callout and tag == s.callout:
            tag = category
        objs.extend(_footer(lay, tag or category, handle=handle, dash=False))
        return slide(PAPER, objs, width=lay.w, height=lay.h)

    def _lay_trio(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        photos: list[str],
    ) -> dict[str, Any]:
        """Two stacked tiles on the left, one offset on the right, heading in the pocket."""
        side_m = max(36.0, lay.pad * 0.72)
        top_m = max(36.0, lay.pad * 0.7)
        footer_h = lay.pad + scaled_size(SIZE_META, kind="meta") + 8
        avail_w = lay.w - side_m * 2
        avail_h = lay.h - top_m - footer_h
        gap = max(18.0, min(avail_w, avail_h) * 0.04)
        side = min(avail_w * 0.40, (avail_h - gap) / 2.08)
        side = max(96.0, side)

        lx = side_m
        stack_h = side * 2 + gap
        ty = top_m + max(0.0, (avail_h - stack_h) / 2)
        by = ty + side + gap
        rx = lx + side + gap * 1.45
        if rx + side > lay.w - side_m:
            rx = lay.w - side_m - side
        ry = min(ty + side * 0.58, top_m + avail_h - side)
        ry = max(top_m, ry)

        objs: list[dict[str, Any]] = []
        boxes = ((lx, ty, 0), (lx, by, 1), (rx, ry, 2))
        for x, y, slot in boxes:
            src = photos[slot] if slot < len(photos) else ""
            objs.extend(_tile(src, left=x, top=y, width=side, height=side, slot=slot))

        heading = clip(s.heading or category, 36)
        size = max(22, min(32, self.head_px - 12))
        hx = lx + side + gap * 0.65
        hy = ty + side * 0.28
        hw = max(80.0, lay.w - side_m - hx)
        pocket = max(size * 1.3, ry - hy - 8)
        th = min(pocket, text_h(heading, size, hw))
        objs.append(
            _label(
                heading,
                left=hx,
                top=hy,
                width=hw,
                size=size,
                weight="600",
                height=th,
            )
        )
        objs.extend(
            _footer(
                lay,
                s.tag or s.callout or category,
                handle=handle,
                dash=not (_show_handle() and bool(handle)),
            )
        )
        return slide(PAPER, objs, width=lay.w, height=lay.h)

    def layout_cover(self, s, lay, handle, category, palette, *, index, with_grid, cover_src, photo_ratio=1.0, cover_placement="top", cover_rounded=False):
        del palette, with_grid, photo_ratio, cover_placement, cover_rounded
        return self._lay_collage(s, lay, handle, category, [cover_src] if cover_src else [])

    def layout_content(self, s, lay, handle, category, palette, *, index, with_grid):
        del palette, with_grid
        return self._lay_stack(s, lay, handle, category)

    def layout_accent_quote(self, s, lay, handle, category, palette, *, index):
        del palette
        return self._lay_stack(s, lay, handle, category)

    def layout_cta(self, s, lay, handle, category, palette, *, index, with_grid):
        del palette, with_grid
        return self._lay_stack(s, lay, handle, category, cta=True)

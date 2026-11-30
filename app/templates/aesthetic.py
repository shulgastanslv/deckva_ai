"""Aesthetic skill — full-bleed frames.

Photos are one placeholder or a side-by-side pair. Empty slots use one of
25 pastel colors. The heading and paragraph sit near the first slide's spot.
Series stays top-left, @handle or the slide number stays top-right.
"""

from __future__ import annotations

import random
from typing import Any, ClassVar

from app.fabric import group
from app.fonts import Typography, current_font, current_typography
from app.palette import Palette
from app.schemas import CarouselContent, SlideContent
from app.templates.base import L, clip, image, rect, slide, text_h, textbox
from app.templates.default import DefaultTemplate

INK = "#2C2824"
_PASTELS = (
    "#F4D6D8",
    "#E7C3C8",
    "#F6D5C4",
    "#F2C6AE",
    "#E8D3BE",
    "#F4E4CC",
    "#F6E6B6",
    "#EFE3A4",
    "#D7E2CF",
    "#C9E3D4",
    "#D8E6C2",
    "#D5D8C2",
    "#D2E3F0",
    "#C8D6EA",
    "#D4D3ED",
    "#E4D3EB",
    "#E8D0DE",
    "#DDD4F1",
    "#D8DDE4",
    "#E6DDD4",
    "#E9D0C2",
    "#C8E1DC",
    "#C9E4E3",
    "#F0D4CB",
    "#E4D3C8",
)
# 5 × 4 points inside the frame, away from the edges.
# The first slide picks one; the rest stay near it.
_POSITIONS = tuple((x, y) for y in (0.34, 0.44, 0.54, 0.64) for x in (0.42, 0.47, 0.50, 0.55, 0.60))
CYCLE = ("split", "full", "full", "center", "full")

_LEGACY = {
    "collage": "split",
    "two_top": "split",
    "two_left": "split",
    "two_diagonal": "split",
    "diptych": "split",
    "trio": "split",
    "portrait": "full",
    "pin_top": "full",
    "pin_bottom": "full",
    "pin_left": "full",
    "pin_right": "full",
    "stack": "center",
    "editorial": "center",
    "manifesto": "center",
    "type_center": "center",
    "cta": "center",
    "cta_soft": "center",
    "niches": "full",
    "lookbook": "full",
    "lifestyle": "full",
}


def _font() -> str:
    return current_font()


def _show_handle() -> bool:
    return bool(current_typography().show_handle)


def _variant(name: str) -> str:
    key = _LEGACY.get((name or "").strip(), (name or "").strip())
    return key if key in {"split", "full", "center"} else "full"


def pick_cover_variant(key: str | int | None = None) -> str:
    if isinstance(key, int):
        return CYCLE[key % len(CYCLE)]
    return _variant(str(key or "")) if key else CYCLE[0]


_FRAMES = ("split", "full", "center")
_MARKS = (
    lambda t: f"[{t}]",
    lambda t: f"({t})",
    lambda t: f"// {t}",
    lambda t: f"/ {t} /",
    lambda t: f"— {t}",
    lambda t: f"«{t}»",
)
# Arrow marks are shapes, not font glyphs. Each part is
# (center x, center y, length, thickness, angle) inside the box.
_ARROW_BOX = (84.0, 40.0)
_ARROW_SCALE = 0.6
_ARROW_KINDS: dict[str, tuple[tuple[float, float, float, float, float], ...]] = {
    "line": (
        (28, 20, 46, 5, 0),
        (54, 11, 28, 5, 38),
        (54, 29, 28, 5, -38),
    ),
    "chevron": (
        (42, 11, 32, 6, 40),
        (42, 29, 32, 6, -40),
    ),
    "bold": (
        (30, 20, 52, 8, 0),
        (52, 11, 30, 8, 40),
        (52, 29, 30, 8, -40),
    ),
    "double": (
        (28, 12, 28, 5, 40),
        (28, 28, 28, 5, -40),
        (50, 12, 28, 5, 40),
        (50, 28, 28, 5, -40),
    ),
}


def _salt(design: dict[str, Any] | None) -> str:
    return str((design or {}).get("aestheticSeed") or "aesthetic")


def _slide_rng(design: dict[str, Any] | None, index: int) -> random.Random:
    return random.Random(f"{_salt(design)}:{index}")


def aesthetic_variant_for(
    *,
    index: int,
    total: int,
    rng: random.Random | None = None,
    design: dict[str, Any] | None = None,
) -> str:
    del total, rng
    chosen = ""
    for step in range(max(0, index) + 1):
        pool = [name for name in _FRAMES if name != chosen] or list(_FRAMES)
        chosen = random.Random(f"{_salt(design)}:frame:{step}").choice(pool)
    return chosen


def _maybe_wrap(text: str, rng: random.Random, *, chance: float) -> str:
    """Wrap the first line in brackets, slashes or dashes. Sometimes leave it plain."""
    if not text.strip() or rng.random() > chance:
        return text
    lines = text.split("\n")
    for i, line in enumerate(lines):
        raw = line.strip()
        if raw:
            lines[i] = rng.choice(_MARKS)(raw)
            break
    return "\n".join(lines)


def _series_line(raw: str) -> str:
    """One series label. Drop a second line that only repeats the first."""
    lines: list[str] = []
    seen: set[str] = set()
    for line in (raw or "").replace("\r", "").split("\n"):
        clean = " ".join(line.split())
        key = clean.casefold().strip("[]()«»/—-·. ")
        if not key or key in seen:
            continue
        seen.add(key)
        lines.append(clean)
    return "\n".join(lines[:2])


def _carousel_choice(design: dict[str, Any] | None, key: str, options: tuple[str, ...]) -> str:
    return random.Random(f"{_salt(design)}:{key}").choice(options)


def _pick_index(design: dict[str, Any] | None, key: str, count: int, index: int) -> int:
    """Stable per slide, and not the same choice as the previous slide."""
    chosen = -1
    for step in range(max(0, index) + 1):
        pool = [n for n in range(count) if n != chosen] or list(range(count))
        chosen = random.Random(f"{_salt(design)}:{key}:{step}").choice(pool)
    return chosen


def _pos_dist(a: int, b: int) -> float:
    ax, ay = _POSITIONS[a]
    bx, by = _POSITIONS[b]
    return ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5


def _position_index(design: dict[str, Any] | None, index: int, total: int) -> int:
    """Slide 0 picks a home. Later slides sit next to it; one or two sit far away."""
    rng = random.Random(f"{_salt(design)}:cluster")
    home = rng.randrange(len(_POSITIONS))
    count = max(1, total)
    if index <= 0 or count <= 1:
        return home
    far_n = 1 if count < 4 else rng.choice((1, 2))
    far_n = min(far_n, count - 1)
    slots = list(range(1, count))
    rng.shuffle(slots)
    far_at = set(slots[:far_n])
    used = {home}
    chosen = home
    for step in range(1, index + 1):
        if step in far_at:
            pool = [n for n in range(len(_POSITIONS)) if n not in used and _pos_dist(n, home) >= 0.20]
        else:
            pool = [n for n in range(len(_POSITIONS)) if n not in used and 0 < _pos_dist(n, home) <= 0.14]
        if not pool:
            pool = [n for n in range(len(_POSITIONS)) if n not in used] or [home]
        chosen = rng.choice(pool)
        used.add(chosen)
    return chosen


def _copy_metrics(
    lay: L,
    *,
    nx: float,
    ny: float,
    pad: float,
    reserve_right: float,
) -> tuple[float, float, str]:
    """Place the text block by its center, kept off the edges."""
    margin = max(pad + 36, lay.w * 0.14)
    right_limit = lay.w - margin - reserve_right
    width = min(lay.w * 0.52, max(180.0, right_limit - margin))
    half = width / 2
    center_x = min(max(nx * lay.w, margin + half), right_limit - half)
    if nx < 0.48:
        align = "left"
    elif nx > 0.54:
        align = "right"
    else:
        align = "center"
    return center_x - half, width, align


def _placeholder_colors(design: dict[str, Any] | None, index: int, count: int) -> list[str]:
    first = _pick_index(design, "place", len(_PASTELS), index)
    colors = [_PASTELS[first]]
    if count > 1:
        rest = [n for n in range(len(_PASTELS)) if n != first]
        second = random.Random(f"{_salt(design)}:place2:{index}").choice(rest)
        colors.append(_PASTELS[second])
    return colors


def _arrow_mark(kind: str, *, left: float, top: float) -> dict[str, Any]:
    kind = kind if kind in _ARROW_KINDS else "line"
    scale = _ARROW_SCALE
    width, height = _ARROW_BOX[0] * scale, _ARROW_BOX[1] * scale
    parts: list[dict[str, Any]] = []
    for cx, cy, length, thick, angle in _ARROW_KINDS[kind]:
        bar = rect(
            left=cx * scale,
            top=cy * scale,
            width=length * scale,
            height=thick * scale,
            fill=INK,
            rx=thick * scale / 2,
            ry=thick * scale / 2,
            swibp_slot="accent",
            angle=angle,
        )
        bar["originX"] = "center"
        bar["originY"] = "center"
        parts.append(bar)
    return group(
        parts,
        left=left,
        top=top,
        width=width,
        height=height,
        swibp_role="arrow",
        swibp_name="Arrow",
        swibp_slot="accent",
    )


def photo_slot_count(variant: str) -> int:
    return 2 if _variant(variant) == "split" else 1


def _text(
    text: str,
    *,
    left: float,
    top: float,
    width: float,
    size: int,
    align: str = "left",
    weight: str = "600",
    role: str | None = None,
    style: str = "body",
) -> dict[str, Any]:
    return textbox(
        text,
        left=left,
        top=top,
        width=width,
        font_size=size,
        font_family=_font(),
        fill=INK,
        font_weight=weight,
        text_align=align,
        line_height=1.15,
        swibp_style=style,
        swibp_role=role,
    )


def _frame(src: str, *, left: float, top: float, width: float, height: float, fill: str) -> list[dict[str, Any]]:
    objs: list[dict[str, Any]] = [
        rect(
            left=left,
            top=top,
            width=width,
            height=height,
            fill=fill,
            swibp_slot="image",
        )
    ]
    if (src or "").strip():
        objs.append(
            image(
                src.strip(),
                left=left,
                top=top,
                width=width,
                height=height,
                swibp_slot="image",
            )
        )
    return objs


class AestheticTemplate(DefaultTemplate):
    """Full-bleed editorial frames. Placeholders stand in for photos."""

    skill_id: ClassVar[str | None] = "aesthetic"
    head_size: ClassVar[int] = 40

    def design_defaults(self) -> dict[str, Any]:
        return {
            **super().design_defaults(),
            "photoRatio": 1.0,
            "gridMode": "none",
            "accentBias": 0.0,
            "hasCover": True,
            "mood": "pinterest_editorial",
        }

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
        design = dict(design or {})
        line = _series_line(content.tagline or content.title or "")
        if line:
            design["seriesLine"] = line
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
        del palette, rng
        design = self.merge_design(design)
        variant = aesthetic_variant_for(index=index, total=total, design=design)
        sets = design.get("slidePhotoSets") or []
        photos: list[str] = []
        if isinstance(sets, list) and index < len(sets) and isinstance(sets[index], list):
            photos = [str(p or "") for p in sets[index]]
        primary = (slide_photo or "").strip() or ((cover_src or "").strip() if index == 0 else "")
        series = str(design.get("seriesLine") or category or "").strip()
        return self._draw(
            s,
            lay,
            handle,
            photos=photos,
            primary=primary,
            variant=variant,
            series=series,
            rng=_slide_rng(design, index),
            last=index == total - 1 and total > 1,
            index=index,
            arrow=_carousel_choice(design, "arrow", tuple(_ARROW_KINDS)),
            count_mark=_carousel_choice(design, "count", ("()", "[]")),
            design=design,
            total=total,
        )

    def _draw(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        *,
        photos: list[str],
        primary: str,
        variant: str,
        series: str,
        rng: random.Random | None = None,
        last: bool = False,
        index: int = 0,
        arrow: str = "line",
        count_mark: str = "()",
        design: dict[str, Any] | None = None,
        total: int = 1,
    ) -> dict[str, Any]:
        name = _variant(variant)
        rng = rng or random.Random(f"{name}:{series}")
        need = 2 if name == "split" else 1
        shots = list(photos[:need]) + [""] * max(0, need - len(photos))
        if primary and not (shots[0] or "").strip():
            shots[0] = primary

        pad = max(40.0, min(lay.w, lay.h) * 0.05)
        head = 40
        text = 20
        body_size = 20
        colors = _placeholder_colors(design, index, need)
        nx, ny = _POSITIONS[_position_index(design, index, total)]
        mark_w = _ARROW_BOX[0] * _ARROW_SCALE
        mark_h = _ARROW_BOX[1] * _ARROW_SCALE
        reserve = mark_w + 18 if ny >= 0.58 and not last else 0
        text_left, text_w, text_align = _copy_metrics(
            lay, nx=nx, ny=ny, pad=pad, reserve_right=reserve
        )
        objs: list[dict[str, Any]] = []
        if name == "split":
            half = lay.w / 2
            objs.extend(_frame(shots[0], left=0, top=0, width=half, height=lay.h, fill=colors[0]))
            objs.extend(
                _frame(
                    shots[1] if len(shots) > 1 else "",
                    left=half,
                    top=0,
                    width=half,
                    height=lay.h,
                    fill=colors[1] if len(colors) > 1 else colors[0],
                )
            )
        else:
            objs.extend(_frame(shots[0], left=0, top=0, width=lay.w, height=lay.h, fill=colors[0]))

        if series:
            objs.append(
                _text(
                    _maybe_wrap(clip(series, 64), rng, chance=0.4),
                    left=pad,
                    top=pad,
                    width=min(lay.w * 0.46, lay.w - pad * 2 - lay.w * 0.36),
                    size=text,
                    weight="500",
                    role="series",
                    style="meta",
                )
            )
        if _show_handle() and handle.strip():
            corner = handle.strip()
            corner_role = "handle"
        else:
            number = str(index + 1)
            corner = f"({number})" if count_mark == "()" else f"[{number}]"
            corner_role = "counter"
        objs.append(
            _text(
                corner,
                left=lay.w - pad - lay.w * 0.34,
                top=pad,
                width=lay.w * 0.34,
                size=text,
                weight="500",
                align="right",
                role=corner_role,
                style="meta",
            )
        )

        heading_raw = clip(s.heading or series or "заметка", 64)
        heading = (
            heading_raw
            if text_align == "center" and len(heading_raw) > 28
            else _maybe_wrap(heading_raw, rng, chance=0.65)
        )
        body = _maybe_wrap(clip((s.body or "").strip(), 180), rng, chance=0.5)
        head_h = text_h(heading, head, text_w)
        body_h = text_h(body, body_size, text_w) if body else 0
        gap = 10 if body else 0
        block_h = head_h + gap + body_h
        safe_top = pad + 72
        safe_bottom = lay.h - pad - (mark_h + 12 if not last and ny >= 0.58 else 0)
        top = min(max(ny * lay.h - block_h / 2, safe_top), max(safe_top, safe_bottom - block_h))
        objs.append(
            _text(
                heading,
                left=text_left,
                top=top,
                width=text_w,
                size=head,
                align=text_align,
                weight="600",
                role="headline",
                style="heading",
            )
        )
        if body:
            objs.append(
                _text(
                    body,
                    left=text_left,
                    top=top + head_h + gap,
                    width=text_w,
                    size=body_size,
                    align=text_align,
                    weight="500",
                    role="body",
                    style="body",
                )
            )
        if not last:
            objs.append(
                _arrow_mark(
                    arrow,
                    left=lay.w - pad - mark_w,
                    top=lay.h - pad - mark_h,
                )
            )
        return slide(colors[0], objs, width=lay.w, height=lay.h)

    def layout_cover(self, s, lay, handle, category, palette, *, index, with_grid, cover_src, photo_ratio=1.0, cover_placement="top", cover_rounded=False):
        del palette, index, with_grid, photo_ratio, cover_placement, cover_rounded
        return self._draw(s, lay, handle, photos=[cover_src] if cover_src else [], primary=cover_src or "", variant="center", series=category)

    def layout_content(self, s, lay, handle, category, palette, *, index, with_grid):
        del palette, index, with_grid
        return self._draw(s, lay, handle, photos=[], primary="", variant="full", series=category)

    def layout_accent_quote(self, s, lay, handle, category, palette, *, index):
        del palette, index
        return self._draw(s, lay, handle, photos=[], primary="", variant="full", series=category)

    def layout_cta(self, s, lay, handle, category, palette, *, index, with_grid):
        del palette, index, with_grid
        return self._draw(s, lay, handle, photos=[], primary="", variant="center", series=category)

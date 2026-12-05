"""Aesthetic skill — full-bleed frames.

Photos are one placeholder or a side-by-side pair. Empty slots use one of
25 pastel colors. The heading and paragraph sit near the first slide's spot.
Series stays top-left, @handle or the slide number stays top-right.
"""

from __future__ import annotations

import base64
import hashlib
import io
import random
from typing import Any, ClassVar

from PIL import Image

from app.fonts import Typography, current_font, current_typography
from app.palette import Palette
from app.schemas import CarouselContent, SlideContent
from app.templates.base import L, clip, image, rect, slide, text_h, textbox
from app.templates.default import DefaultTemplate

INK = "#2C2824"
PAPER = "#F6F3EE"
_INK_RGB = (0x2C, 0x28, 0x24)
_PAPER_RGB = (0xF6, 0xF3, 0xEE)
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
# One glyph for the whole carousel. Segoe UI Symbol covers the set.
_ARROW_GLYPHS = ("→", "➔", "⇾", "↪")
_ARROW_FONT = "Segoe UI Symbol"
_ARROW_SIZE = 34
_PHRASE_MARKS = (
    lambda t: f"[{t}]",
    lambda t: f"// {t}",
    lambda t: f"({t})",
)
_THUMBS: dict[str, Image.Image | None] = {}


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


def _rel_lum(r: int, g: int, b: int) -> float:
    def lin(channel: int) -> float:
        x = channel / 255.0
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4

    red, green, blue = lin(r), lin(g), lin(b)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _parse_hex(color: str) -> tuple[int, int, int]:
    raw = (color or "").strip().lstrip("#")
    if len(raw) != 6:
        return _INK_RGB
    try:
        return (int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16))
    except ValueError:
        return _INK_RGB


_DARK_INK = "#141210"
_LIGHT_HALO = "#FFFFFFB8"


def _ink_from_samples(samples: list[tuple[int, int, int]]) -> tuple[str, str | None]:
    """Dark ground gets light type. Light ground gets near-black type and a faint halo."""
    if not samples:
        return _DARK_INK, _LIGHT_HALO
    lumas = sorted(_rel_lum(*px) for px in samples)
    median = lumas[len(lumas) // 2]
    if median < 0.45:
        return PAPER, None
    return _DARK_INK, _LIGHT_HALO


def _thumb(src: str) -> Image.Image | None:
    src = (src or "").strip()
    if not src or src.startswith(("http://", "https://")):
        return None
    key = hashlib.sha1(src.encode("utf-8", "surrogateescape")).hexdigest()
    if key in _THUMBS:
        return _THUMBS[key]
    image = _decode_thumb(src)
    if len(_THUMBS) > 48:
        _THUMBS.pop(next(iter(_THUMBS)))
    _THUMBS[key] = image
    return image


def _decode_thumb(src: str) -> Image.Image | None:
    try:
        if src.startswith("data:"):
            comma = src.find(",")
            if comma < 0:
                return None
            raw = base64.b64decode(src[comma + 1 :], validate=False)
            opened = Image.open(io.BytesIO(raw))
        else:
            opened = Image.open(src)
        thumb = opened.convert("RGB")
        thumb.thumbnail((64, 64))
        return thumb
    except Exception:
        return None


def _pixel_at(
    frames: list[tuple[float, float, float, float, str, str]],
    x: float,
    y: float,
) -> tuple[int, int, int] | None:
    for left, top, width, height, src, fill in frames:
        if width <= 0 or height <= 0:
            continue
        if not (left <= x < left + width and top <= y < top + height):
            continue
        thumb = _thumb(src)
        if thumb is None:
            return _parse_hex(fill)
        tw, th = thumb.size
        if tw < 1 or th < 1:
            return _parse_hex(fill)
        px = thumb.getpixel(
            (
                min(tw - 1, int((x - left) / width * tw)),
                min(th - 1, int((y - top) / height * th)),
            )
        )
        return (int(px[0]), int(px[1]), int(px[2]))
    return None


def _samples(
    frames: list[tuple[float, float, float, float, str, str]],
    box: tuple[float, float, float, float],
) -> list[tuple[int, int, int]]:
    left, top, width, height = box
    if width < 4 or height < 4:
        return []
    found: list[tuple[int, int, int]] = []
    for iy in range(6):
        for ix in range(6):
            px = _pixel_at(
                frames,
                left + width * (ix + 0.5) / 6,
                top + height * (iy + 0.5) / 6,
            )
            if px is not None:
                found.append(px)
    return found


def _ink_for(
    frames: list[tuple[float, float, float, float, str, str]],
    box: tuple[float, float, float, float],
) -> tuple[str, str | None]:
    """Ink for the frame under the text. Dark ground is light type; light ground is dark type."""
    left, top, width, height = box
    cx = left + max(width, 0) / 2
    cy = top + max(height, 0) / 2
    host = [
        frame
        for frame in frames
        if frame[2] > 0
        and frame[3] > 0
        and frame[0] <= cx < frame[0] + frame[2]
        and frame[1] <= cy < frame[1] + frame[3]
    ] or frames
    fl, ft, fw, fh = host[0][:4]
    clipped_left = max(left, fl)
    clipped_top = max(top, ft)
    clipped = (
        clipped_left,
        clipped_top,
        min(left + width, fl + fw) - clipped_left,
        min(top + height, ft + fh) - clipped_top,
    )
    if clipped[2] < 4 or clipped[3] < 4:
        clipped = box
    return _ink_from_samples(_samples(host, clipped))


def _plain_phrase(raw: str) -> str:
    text = " ".join((raw or "").split())
    return text.strip("[](){}«»\"'/\\—–-·. ")


def _corner_source(s: SlideContent, design: dict[str, Any] | None, index: int) -> str:
    phrases = (design or {}).get("cornerPhrases")
    raw = ""
    if isinstance(phrases, list) and 0 <= index < len(phrases):
        raw = str(phrases[index] or "")
    if not raw.strip():
        raw = str(s.tag or "")
    return _plain_phrase(raw)


def _arrow_glyph(kind: str) -> str:
    return kind if kind in _ARROW_GLYPHS else _ARROW_GLYPHS[0]


def _arrow_mark(kind: str, *, left: float, top: float, fill: str, halo: str | None = None) -> dict[str, Any]:
    return _with_halo(
        textbox(
            _arrow_glyph(kind),
            left=left,
            top=top,
            width=72,
            font_size=_ARROW_SIZE,
            font_family=_ARROW_FONT,
            fill=fill,
            font_weight="400",
            text_align="right",
            line_height=1.0,
            swibp_style="meta",
            swibp_role="arrow",
            swibp_slot="accent",
        ),
        halo,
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
    fill: str = INK,
    halo: str | None = None,
) -> dict[str, Any]:
    return _with_halo(
        textbox(
            text,
            left=left,
            top=top,
            width=width,
            font_size=size,
            font_family=_font(),
            fill=fill,
            font_weight=weight,
            text_align=align,
            line_height=1.15,
            swibp_style=style,
            swibp_role=role,
        ),
        halo,
    )


def _with_halo(obj: dict[str, Any], halo: str | None) -> dict[str, Any]:
    """A thin light edge so dark type still separates from a bright photo."""
    if not halo:
        return obj
    obj["stroke"] = halo
    obj["strokeWidth"] = 1
    obj["paintFirst"] = "stroke"
    obj["shadow"] = {"color": "rgba(255,255,255,0.4)", "blur": 3, "offsetX": 0, "offsetY": 0}
    return obj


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
            corner=_carousel_choice(design, "corner", ("phrase", "arrow")),
            arrow=_carousel_choice(design, "arrow", _ARROW_GLYPHS),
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
        corner: str = "arrow",
        arrow: str = "→",
        count_mark: str = "()",
        design: dict[str, Any] | None = None,
        total: int = 1,
    ) -> dict[str, Any]:
        del last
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
        phrase = _corner_source(s, design, index)
        use_phrase = corner == "phrase" and bool(phrase)
        if use_phrase:
            phrase = clip(
                _PHRASE_MARKS[random.Random(f"{_salt(design)}:phraseMark").randrange(len(_PHRASE_MARKS))](phrase),
                42,
            )
        show_arrow = corner != "phrase"
        mark_w = min(lay.w * 0.46, 240.0) if use_phrase else 72.0
        mark_h = 28.0 if use_phrase else float(_ARROW_SIZE)
        reserve = mark_w + 18 if ny >= 0.58 and (use_phrase or show_arrow) else 0
        text_left, text_w, text_align = _copy_metrics(
            lay, nx=nx, ny=ny, pad=pad, reserve_right=reserve
        )
        if name == "split":
            # Keep the block on one half so the ink matches the photo behind it.
            half = lay.w / 2
            gutter = 18.0
            text_w = min(text_w, half - pad - gutter)
            if nx < 0.5:
                text_left = pad
                text_align = "left"
            else:
                text_left = lay.w - pad - text_w
                text_align = "right"
        if name == "split":
            half = lay.w / 2
            frames = [
                (0.0, 0.0, half, float(lay.h), shots[0], colors[0]),
                (
                    half,
                    0.0,
                    half,
                    float(lay.h),
                    shots[1] if len(shots) > 1 else "",
                    colors[1] if len(colors) > 1 else colors[0],
                ),
            ]
        else:
            frames = [(0.0, 0.0, float(lay.w), float(lay.h), shots[0], colors[0])]

        series_w = min(lay.w * 0.46, lay.w - pad * 2 - lay.w * 0.36)
        if name == "split":
            series_w = min(series_w, lay.w / 2 - pad - 18)
        corner_w = lay.w * 0.34
        heading_raw = clip(s.heading or series, 64)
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
        safe_bottom = lay.h - pad - (mark_h + 12 if ny >= 0.58 and (use_phrase or show_arrow) else 0)
        top = min(max(ny * lay.h - block_h / 2, safe_top), max(safe_top, safe_bottom - block_h))

        series_box = (pad, pad, series_w, text * 2.4)
        corner_box = (lay.w - pad - corner_w, pad, corner_w, text * 1.4)
        copy_box = (text_left, top, text_w, block_h)
        mark_box = (lay.w - pad - mark_w, lay.h - pad - mark_h, mark_w, mark_h)
        series_ink, series_halo = _ink_for(frames, series_box)
        corner_ink, corner_halo = _ink_for(frames, corner_box)
        copy_ink, copy_halo = _ink_for(frames, copy_box)
        mark_ink, mark_halo = _ink_for(frames, mark_box)

        objs: list[dict[str, Any]] = []
        for left, frame_top, width, height, src, fill in frames:
            objs.extend(_frame(src, left=left, top=frame_top, width=width, height=height, fill=fill))

        if series:
            objs.append(
                _text(
                    _maybe_wrap(clip(series, 64), rng, chance=0.4),
                    left=pad,
                    top=pad,
                    width=series_w,
                    size=text,
                    weight="500",
                    role="series",
                    style="meta",
                    fill=series_ink,
                    halo=series_halo,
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
                left=lay.w - pad - corner_w,
                top=pad,
                width=corner_w,
                size=text,
                weight="500",
                align="right",
                role=corner_role,
                style="meta",
                fill=corner_ink,
                halo=corner_halo,
            )
        )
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
                fill=copy_ink,
                halo=copy_halo,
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
                    fill=copy_ink,
                    halo=copy_halo,
                )
            )
        if use_phrase:
            objs.append(
                _text(
                    phrase,
                    left=lay.w - pad - mark_w,
                    top=lay.h - pad - mark_h,
                    width=mark_w,
                    size=text,
                    weight="500",
                    align="right",
                    role="aside",
                    style="meta",
                    fill=mark_ink,
                    halo=mark_halo,
                )
            )
        elif show_arrow:
            objs.append(
                _arrow_mark(
                    arrow,
                    left=lay.w - pad - 72,
                    top=lay.h - pad - _ARROW_SIZE,
                    fill=mark_ink,
                    halo=mark_halo,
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

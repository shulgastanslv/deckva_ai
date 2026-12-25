"""Turn planned groups into editable Fabric layers."""
from __future__ import annotations

import base64
import io
import re
from functools import lru_cache
from typing import Any

import requests
from PIL import Image

import config
import styles

FORMATS = {
    "pin": {"label": "Pin 4:5", "width": 1080, "height": 1350},
    "story": {"label": "Story 9:16", "width": 1080, "height": 1920},
    "square": {"label": "Square 1:1", "width": 1080, "height": 1080},
    "wide": {"label": "Wide 16:9", "width": 1920, "height": 1080},
}
CANVAS_FOR = {
    "carousel": "pin",
    "presentation": "wide",
    "ad": "square",
    "reel": "story",
    "image": "pin",
}
ASPECT_FOR = {
    "carousel": "3:4",
    "presentation": "16:9",
    "ad": "1:1",
    "reel": "9:16",
    "image": "3:4",
}
FONTS = (
    "Inter",
    "Manrope",
    "Onest",
    "Unbounded",
    "Montserrat",
    "Rubik",
    "Nunito",
    "Playfair Display",
    "Cormorant Garamond",
    "Literata",
)
LAYOUTS = (
    "cover",
    "split",
    "stack",
    "columns",
    "cards",
    "metrics",
    "quote",
    "close",
    "fullbleed",
)
_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
_FALLBACK = {
    "bg": "#F4F1EA",
    "text": "#171717",
    "secondary": "#6B6560",
    "accent": "#C4531A",
    "surface": "transparent",
}
_BLOCK = "transparent"
_TIGHT_FORMATS = {"carousel", "presentation"}
_TEXT_KINDS = {"kicker", "heading", "body", "list", "caption", "metric", "label", "cta", "quote", "code"}
_COPY_GROUP_IDS = {"copy", "heading", "paragraph", "list"}
_LIST_LINE = re.compile(r"^(?:[-*•–—]|\d+[.)])\s+")
_CODE_LINE = re.compile(r"^(?:\$ |>>> |cargo |rustc |rustup |npm |pnpm |pip |python |git |curl )", re.I)
_FENCE = re.compile(r"```(?:\w+)?\n?(.*?)```", re.S)
_SIZE = {
    "presentation": {"heading": 92, "body": 32, "list": 32, "kicker": 32, "metric": 84, "quote": 48},
    "carousel": {"heading": 56, "body": 28, "list": 28, "kicker": 20, "metric": 72, "quote": 36},
    "reel": {"heading": 64, "body": 28, "list": 28, "kicker": 22, "metric": 72, "quote": 44},
}


def canvas_id(fmt: str) -> str:
    return CANVAS_FOR.get(fmt, "pin")


def canvas_size(fmt: str) -> tuple[int, int]:
    item = FORMATS[canvas_id(fmt)]
    return int(item["width"]), int(item["height"])


def aspect_for(fmt: str) -> str:
    return ASPECT_FOR.get(fmt, "3:4")


def hex_color(value: object, fallback: str) -> str:
    raw = str(value or "").strip()
    if not raw:
        return fallback
    if not raw.startswith("#"):
        raw = f"#{raw}"
    if len(raw) == 4:
        raw = f"#{raw[1] * 2}{raw[2] * 2}{raw[3] * 2}"
    if not _HEX.match(raw):
        return fallback
    return raw.upper()


def font_name(value: object, fallback: str) -> str:
    name = config.font_family_name(value or fallback)
    return name if name in FONTS else fallback


def _num(value: object, fallback: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback


def _frac(value: object, fallback: float) -> float:
    return min(1.0, max(0.0, _num(value, fallback)))


def _luma(color: str) -> float:
    raw = color.lstrip("#")
    r, g, b = int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def palette_of(raw: object) -> dict[str, str]:
    data = raw if isinstance(raw, dict) else {}
    palette = {key: hex_color(data.get(key), fallback) for key, fallback in _FALLBACK.items() if key != "surface"}
    if abs(_luma(palette["text"]) - _luma(palette["bg"])) < 70:
        palette["text"] = "#F7F5F0" if _luma(palette["bg"]) < 140 else "#171717"
    if abs(_luma(palette["secondary"]) - _luma(palette["bg"])) < 40:
        palette["secondary"] = palette["text"]
    if abs(_luma(palette["accent"]) - _luma(palette["bg"])) < 70:
        palette["accent"] = palette["text"]
    palette["surface"] = _BLOCK
    return palette


def fonts_of(raw: object) -> dict[str, str]:
    data = raw if isinstance(raw, dict) else {}
    display = font_name(data.get("display") or data.get("displayFont"), "Manrope")
    body = font_name(data.get("body") or data.get("bodyFont"), display)
    return {"display": display, "body": body}


def box_of(raw: object, fallback: tuple[float, float, float, float]) -> dict[str, float]:
    data = raw if isinstance(raw, dict) else {}
    x = _frac(data.get("x"), fallback[0])
    y = _frac(data.get("y"), fallback[1])
    w = min(1.0, max(0.12, _frac(data.get("w"), fallback[2])))
    h = min(1.0, max(0.08, _frac(data.get("h"), fallback[3])))
    x = min(x, max(0.0, 1.0 - w))
    y = min(y, max(0.0, 1.0 - h))
    return {"x": x, "y": y, "w": w, "h": h}


def preset_groups(layout: str, fmt: str) -> list[dict[str, Any]]:
    layout = layout if layout in LAYOUTS else "stack"
    wide = fmt == "presentation"
    if layout == "cover":
        return [
            {"id": "copy", "box": {"x": 0.06, "y": 0.2, "w": 0.5 if wide else 0.88, "h": 0.62}},
            {"id": "media", "box": {"x": 0.58, "y": 0.12, "w": 0.36, "h": 0.76}} if wide else {"id": "media", "box": {"x": 0.08, "y": 0.58, "w": 0.84, "h": 0.3}},
        ]
    if layout == "split":
        if wide:
            return [
                {"id": "media", "box": {"x": 0.05, "y": 0.14, "w": 0.44, "h": 0.72}},
                {"id": "copy", "box": {"x": 0.53, "y": 0.18, "w": 0.42, "h": 0.66}},
            ]
        return [
            {"id": "media", "box": {"x": 0.08, "y": 0.12, "w": 0.84, "h": 0.4}},
            {"id": "copy", "box": {"x": 0.08, "y": 0.56, "w": 0.84, "h": 0.32}},
        ]
    if layout == "fullbleed":
        return [
            {"id": "media", "box": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}},
            {"id": "copy", "box": {"x": 0.07, "y": 0.58, "w": 0.86, "h": 0.32}},
        ]
    if layout in {"columns", "cards"}:
        count = 3 if wide else 2
        gap = 0.025
        width = (0.88 - gap * (count - 1)) / count
        top = 0.12 if wide else 0.1
        copy_h = 0.22 if wide else 0.2
        card_y = top + copy_h + 0.03
        card_h = 0.5 if wide else 0.54
        return [
            {"id": "copy", "box": {"x": 0.06, "y": top, "w": 0.88, "h": copy_h}},
            *[
                {"id": f"card-{index}", "box": {"x": 0.06 + index * (width + gap), "y": card_y, "w": width, "h": card_h}}
                for index in range(count)
            ],
        ]
    if layout == "metrics":
        count = 3 if wide else 2
        gap = 0.025
        width = (0.88 - gap * (count - 1)) / count
        return [
            {"id": "copy", "box": {"x": 0.06, "y": 0.12, "w": 0.88, "h": 0.24}},
            *[
                {"id": f"metric-{index}", "box": {"x": 0.06 + index * (width + gap), "y": 0.42, "w": width, "h": 0.4}}
                for index in range(count)
            ],
        ]
    if layout == "quote":
        return [{"id": "copy", "box": {"x": 0.1, "y": 0.28, "w": 0.8, "h": 0.44}}]
    if layout == "close":
        return [{"id": "copy", "box": {"x": 0.1, "y": 0.3, "w": 0.8, "h": 0.4}}]
    return [{"id": "copy", "box": {"x": 0.08, "y": 0.16, "w": 0.84, "h": 0.68}}]


def _looks_like_list(text: str) -> bool:
    lines = [line.strip() for line in str(text or "").splitlines() if line.strip()]
    return len(lines) >= 2 and sum(1 for line in lines if _LIST_LINE.match(line)) >= 2


def _list_text(text: str) -> str:
    lines = []
    for raw in str(text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        lines.append(line if _LIST_LINE.match(line) else f"• {line}")
    return "\n".join(lines)[:480]


def _item(raw: object, fmt: str) -> dict[str, Any] | None:
    data = raw if isinstance(raw, dict) else {}
    kind = str(data.get("kind") or data.get("type") or "").strip().lower()
    if kind in {"title", "headline"}:
        kind = "heading"
    if kind in {"text", "about", "paragraph"}:
        kind = "body"
    if kind in {"bullets", "bullet", "items"}:
        kind = "list"
    if kind in {"photo", "imageUrl"}:
        kind = "image"
    if kind in {"pre", "codeblock", "code_block"}:
        kind = "code"
    if kind not in _TEXT_KINDS | {"image", "card", "shape"}:
        return None
    sizes = _SIZE.get(fmt) or _SIZE["carousel"]
    text = str(data.get("text") or data.get("title") or data.get("code") or "").strip()
    about = str(data.get("about") or data.get("body") or "").strip()
    code_like = kind == "code" or bool(_FENCE.search(text) or _CODE_LINE.search(text))
    item = {
        "kind": kind,
        "text": text[:480] if code_like or kind == "list" or _looks_like_list(text) else text[:240],
        "about": about[:320],
        "prompt": str(data.get("prompt") or "").strip()[:800],
        "src": str(data.get("src") or data.get("url") or "").strip(),
        "size": int(max(14, min(180, _num(data.get("size") or data.get("fontSize"), sizes.get(kind, sizes["body"]))))),
        "align": str(data.get("align") or "left") if str(data.get("align") or "") in {"left", "center", "right"} else "left",
        "weight": "bold" if kind in {"heading", "metric", "cta", "quote"} else "normal",
        "font": "code" if kind == "code" else "display" if kind in {"heading", "metric", "quote"} else "body",
        "color": str(data.get("color") or "").strip(),
    }
    if kind == "image" and not item["prompt"] and not item["src"]:
        return None
    if kind in _TEXT_KINDS and not item["text"]:
        return None
    if kind == "body" and _looks_like_list(item["text"]):
        item["kind"] = "list"
        item["text"] = _list_text(item["text"])
    if kind == "list":
        item["text"] = _list_text(item["text"])
    if kind == "body" and (_FENCE.search(item["text"]) or _CODE_LINE.search(item["text"])):
        item["kind"] = "code"
        item["font"] = "code"
        item["text"] = _FENCE.sub(lambda match: match.group(1).strip(), item["text"]).strip()[:480]
    if kind == "card" and not item["text"] and not item["about"]:
        return None
    return item


def normalize_slide(raw: object, index: int, fmt: str) -> dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    layout = str(data.get("layout") or "").strip().lower()
    if layout not in LAYOUTS:
        layout = "cover" if index == 0 else "stack"
    presets = {item["id"]: item["box"] for item in preset_groups(layout, fmt)}
    groups_in = data.get("groups") if isinstance(data.get("groups"), list) else []
    groups: list[dict[str, Any]] = []
    for offset, group_raw in enumerate(groups_in):
        group = group_raw if isinstance(group_raw, dict) else {}
        group_id = str(group.get("id") or f"group-{offset + 1}").strip() or f"group-{offset + 1}"
        fallback = presets.get(group_id) or next(iter(presets.values()), {"x": 0.08, "y": 0.16, "w": 0.84, "h": 0.68})
        items = [item for item in (_item(entry, fmt) for entry in (group.get("items") or [])) if item]
        if not items and not group_id.startswith("media"):
            continue
        groups.append({
            "id": group_id,
            "box": box_of(group.get("box"), (fallback["x"], fallback["y"], fallback["w"], fallback["h"])),
            "items": items,
        })
    if not groups:
        heading = str(data.get("heading") or data.get("text") or "").strip()
        about = str(data.get("about") or "").strip()
        items = []
        if heading:
            items.append(_item({"kind": "heading", "text": heading}, fmt))
        if about:
            items.append(_item({"kind": "body", "text": about}, fmt))
        prompt = str(data.get("prompt") or data.get("imagePrompt") or "").strip()
        src = str(data.get("imageUrl") or data.get("src") or "").strip()
        built = preset_groups(layout, fmt)
        groups = []
        for preset in built:
            group_items = items if preset["id"] == "copy" else []
            if preset["id"] == "media" and (prompt or src):
                group_items = [_item({"kind": "image", "prompt": prompt, "src": src}, fmt)]
            groups.append({"id": preset["id"], "box": preset["box"], "items": [item for item in group_items if item]})
    heading = next((item["text"] for group in groups for item in group["items"] if item["kind"] == "heading"), "")
    about = next((item["text"] for group in groups for item in group["items"] if item["kind"] in {"body", "quote", "list"}), "")
    image = next((item for group in groups for item in group["items"] if item["kind"] == "image"), None)
    return {
        "layout": layout,
        "heading": heading or str(data.get("heading") or "").strip(),
        "about": about or str(data.get("about") or "").strip(),
        "imageUrl": (image or {}).get("src") or "",
        "imagePrompt": (image or {}).get("prompt") or "",
        "groups": groups,
    }


def _is_media(group: dict[str, Any]) -> bool:
    items = group.get("items") or []
    return bool(items) and all(item.get("kind") == "image" for item in items)


def _group_content_px(group: dict[str, Any], fmt: str, width: int, height: int) -> float:
    box = group["box"]
    _gx, _gy, gw, gh = _px(box, width, height)
    items = list(group.get("items") or [])
    if not items or _is_media(group):
        return gh
    pad = 18 if fmt == "presentation" else 16
    inner_w = max(40.0, gw - pad * 2)
    cursor = float(pad)
    for item in items:
        if item["kind"] == "image":
            cursor += max(120.0, gh * 0.42)
            continue
        if item["kind"] == "shape":
            cursor += 18
            continue
        if item["kind"] == "card":
            title_size = max(28, int(item.get("size") or 32) - 2)
            cursor += _text_height(item.get("text") or "", title_size, inner_w) + 8
            if item.get("about"):
                about_size = max(30 if fmt == "presentation" else 26, int(item.get("size") or 28) - 10)
                cursor += _text_height(item["about"], about_size, inner_w) + 12
            continue
        size = int(item.get("size") or 28)
        cursor += _text_height(item.get("text") or "", size, inner_w) + 10
    return cursor + pad


def _rows(groups: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    ordered = sorted(groups, key=lambda group: (group["box"]["y"], group["box"]["x"]))
    rows: list[list[dict[str, Any]]] = []
    for group in ordered:
        if rows and abs(group["box"]["y"] - rows[-1][0]["box"]["y"]) < 0.06:
            rows[-1].append(group)
            continue
        rows.append([group])
    return rows


def _bump_type(groups: list[dict[str, Any]], scale: float, fmt: str) -> None:
    caps = {
        "presentation": {"heading": 132, "quote": 88, "metric": 112, "card": 40, "body": 36, "list": 36},
        "carousel": {"heading": 76, "quote": 56, "metric": 84, "card": 36, "body": 32, "list": 32},
    }
    limits = caps.get(fmt) or caps["carousel"]
    for group in groups:
        if _is_media(group):
            continue
        for item in group.get("items") or []:
            kind = str(item.get("kind") or "body")
            if kind in {"image", "shape", "body", "list", "code", "card"}:
                continue
            cap = limits.get(kind, limits["heading"])
            current = int(item.get("size") or 24)
            item["size"] = int(min(cap, max(current, round(current * scale))))


def _stack_rows(groups: list[dict[str, Any]], fmt: str) -> tuple[list[dict[str, Any]], float]:
    y = 0.1 if fmt == "presentation" else 0.08
    gap = 0.022
    placed: list[dict[str, Any]] = []
    for row in _rows(groups):
        row_h = max(group["box"]["h"] for group in row)
        media_row = all(_is_media(group) or not group.get("items") for group in row)
        for group in row:
            group["box"]["y"] = y
            if not media_row and not _is_media(group):
                group["box"]["h"] = row_h
            placed.append(group)
        y += row_h + gap
    return placed, y


def _style_pack(slide: dict[str, Any], fmt: str, style: styles.Style) -> dict[str, Any]:
    groups = [{**group, "box": dict(group["box"]), "items": [dict(item) for item in group.get("items") or []]} for group in slide.get("groups") or []]
    media = [group for group in groups if _is_media(group)]
    copy = [group for group in groups if group not in media]
    pack = style["pack"]
    if pack == "bleed" and media:
        media[0]["box"] = {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}
        for extra in media[1:]:
            extra["box"] = {"x": 0.62, "y": 0.12, "w": 0.3, "h": 0.28}
        if copy:
            copy[0]["box"] = {"x": 0.07, "y": 0.58 if fmt == "carousel" else 0.62, "w": 0.86, "h": 0.32}
        return {**slide, "groups": _fit_groups([*media, *copy])}
    if pack == "collage":
        if media:
            media[0]["box"] = {"x": 0.06, "y": 0.1, "w": 0.7, "h": 0.52 if fmt == "carousel" else 0.72}
        if len(media) > 1:
            media[1]["box"] = {"x": 0.48, "y": 0.28, "w": 0.44, "h": 0.34 if fmt == "carousel" else 0.42}
        if len(media) > 2:
            media[2]["box"] = {"x": 0.1, "y": 0.48, "w": 0.36, "h": 0.24}
        if copy:
            copy[0]["box"] = {"x": 0.08, "y": 0.64 if fmt == "carousel" else 0.7, "w": 0.84, "h": 0.26}
        return {**slide, "groups": _fit_groups([*media, *copy])}
    if pack == "poster":
        if copy:
            copy[0]["box"] = {"x": 0.06, "y": 0.1, "w": 0.88, "h": 0.42 if media else 0.78}
        if media:
            media[0]["box"] = {"x": 0.06, "y": 0.54, "w": 0.88, "h": 0.36 if fmt == "carousel" else 0.32}
        return {**slide, "groups": _fit_groups([*copy, *media])}
    return tighten_slide(slide, fmt, None)


def _clone_groups(slide: dict[str, Any]) -> list[dict[str, Any]]:
    return [{**group, "box": dict(group["box"]), "items": [dict(item) for item in group.get("items") or []]} for group in slide.get("groups") or []]


def _has_cards(group: dict[str, Any]) -> bool:
    return any(item.get("kind") in {"card", "metric"} for item in group.get("items") or [])


def _column_metrics(fmt: str) -> tuple[int, float, float]:
    cols = 12 if fmt == "presentation" else 6
    margin = 0.055
    gutter = 0.028
    return cols, margin, gutter


def _span_box(col: int, span: int, cols: int, margin: float, gutter: float, y: float, h: float) -> dict[str, float]:
    usable = 1.0 - margin * 2
    col_w = (usable - gutter * (cols - 1)) / cols
    x = margin + col * (col_w + gutter)
    w = span * col_w + (span - 1) * gutter
    return {"x": x, "y": y, "w": w, "h": h}


def separate_columns(slide: dict[str, Any], fmt: str) -> dict[str, Any]:
    groups = _clone_groups(slide)
    if not groups:
        return slide
    cols, margin, gutter = _column_metrics(fmt)
    media = [group for group in groups if _is_media(group)]
    cards = [group for group in groups if _has_cards(group)]
    copy = [group for group in groups if group not in media and group not in cards]
    top = 0.08
    height = 0.84
    if cards:
        if copy:
            copy[0]["box"] = _span_box(0, cols, cols, margin, gutter, top, 0.18)
        span = max(1, cols // max(1, len(cards)))
        for index, card in enumerate(cards):
            card["box"] = _span_box(index * span, span, cols, margin, gutter, 0.30, 0.60)
        return {**slide, "groups": [*copy, *cards]}
    if media and copy:
        media_span = 5 if fmt == "presentation" else 2
        photo_left = str(slide.get("layout") or "") == "split" or media[0]["box"]["x"] <= copy[0]["box"]["x"]
        media_col = 0 if photo_left else cols - media_span
        copy_col = media_span if photo_left else 0
        copy_span = cols - media_span
        if len(media) == 1:
            media[0]["box"] = _span_box(media_col, media_span, cols, margin, gutter, top, height)
        else:
            row_h = (height - gutter) / 2
            for index, frame in enumerate(media[:4]):
                frame["box"] = _span_box(media_col + (index % 2) * max(1, media_span // 2), max(1, media_span // 2), cols, margin, gutter, top + (index // 2) * (row_h + gutter), row_h)
        copy_box = _span_box(copy_col, copy_span, cols, margin, gutter, top, height)
        copy = _stack_groups(copy, copy_box)
        return {**slide, "groups": [*media, *copy]}
    if media:
        for frame in media:
            frame["box"] = _span_box(0, cols, cols, margin, gutter, top, height)
        return {**slide, "groups": media}
    if copy:
        copy[0]["box"] = _span_box(0, cols, cols, margin, gutter, top, height)
        return {**slide, "groups": copy}
    return {**slide, "groups": groups}


_CARD_LAYOUTS = {"cards", "columns", "metrics"}
_PHOTO_LAYOUTS = {"cover", "split"}
_PRESENTATION_RHYTHM = ("cover", "split", "stack", "columns", "quote", "metrics", "close")
_MINOR_KINDS = {"kicker", "caption", "label"}
_WORD = re.compile(r"[^\W\d_]+", re.U)
_PRESENTATION_MIN = {"heading": 64, "quote": 40, "metric": 56, "card": 28, "body": 28, "list": 28, "code": 22, "cta": 32}
_CAROUSEL_MIN = {"body": 28, "list": 28, "card": 28, "cta": 28}


def _card_item(item: dict[str, Any]) -> dict[str, Any]:
    text = str(item.get("text") or "").strip()
    about = str(item.get("about") or "").strip()
    body = ": ".join(part for part in (text, about) if part)
    return {
        "kind": "body",
        "text": body[:240],
        "about": "",
        "prompt": "",
        "src": "",
        "size": 48,
        "align": "left",
        "weight": "normal",
        "font": "body",
        "color": "",
    }


def _words(text: object) -> list[str]:
    return _WORD.findall(str(text or ""))


def _stray_label(item: dict[str, Any], heading: str, about: str) -> bool:
    kind = str(item.get("kind") or "")
    if kind in _MINOR_KINDS:
        return True
    if kind not in {"heading", "body", "quote"}:
        return False
    text = str(item.get("text") or "").strip()
    words = _words(text)
    if len(words) != 1 or any(ch.isdigit() for ch in text):
        return False
    folded = text.casefold()
    if folded in {heading.casefold(), about.casefold()}:
        return False
    return bool(heading or about)


def _drop_minor_items(groups: list[dict[str, Any]], heading: str = "", about: str = "") -> list[dict[str, Any]]:
    cleaned = []
    for group in groups:
        items = [item for item in group.get("items") or [] if not _stray_label(item, heading, about)]
        if items or _is_media(group):
            cleaned.append({**group, "items": items})
    return cleaned


def _copy_anchor(slide: dict[str, Any]) -> tuple[str, str]:
    heading = str(slide.get("heading") or "").strip()
    if not heading:
        heading = next((str(item.get("text") or "") for group in slide.get("groups") or [] for item in group.get("items") or [] if item.get("kind") == "heading"), "")
    bodies = [
        str(item.get("text") or "").strip()
        for group in slide.get("groups") or []
        for item in group.get("items") or []
        if item.get("kind") in {"body", "quote", "list"} and str(item.get("text") or "").strip()
    ]
    about = max(bodies, key=lambda text: (len(_words(text)), len(text)), default=str(slide.get("about") or "").strip())
    return heading, about


def drop_noise_slide(slide: dict[str, Any]) -> dict[str, Any]:
    heading, about = _copy_anchor(slide)
    return {**slide, "groups": _drop_minor_items(_clone_groups(slide), heading, about)}


def _text_box(fmt: str) -> dict[str, float]:
    if fmt == "presentation":
        return {"x": 0.06, "y": 0.14, "w": 0.44, "h": 0.72}
    return {"x": 0.08, "y": 0.56, "w": 0.84, "h": 0.32}


def _stack_groups(groups: list[dict[str, Any]], box: dict[str, float]) -> list[dict[str, Any]]:
    if not groups:
        return []
    weights = []
    for group in groups:
        kinds = {str(item.get("kind") or "") for item in group.get("items") or []}
        if kinds <= {"heading", "quote"}:
            weights.append(0.34)
        elif "list" in kinds:
            weights.append(0.40)
        else:
            weights.append(0.36)
    total = sum(weights) or 1.0
    gap = 0.018
    usable = max(0.12, box["h"] - gap * (len(groups) - 1))
    y = box["y"]
    placed = []
    for group, weight in zip(groups, weights):
        height = usable * weight / total
        placed.append({**group, "box": {"x": box["x"], "y": y, "w": box["w"], "h": height}})
        y += height + gap
    return placed


def ensure_slide_copy(slide: dict[str, Any], fmt: str) -> dict[str, Any]:
    groups = _clone_groups(slide)
    heading = str(slide.get("heading") or "").strip()
    about = str(slide.get("about") or "").strip()
    has_heading = any(item.get("kind") == "heading" and str(item.get("text") or "").strip() for group in groups for item in group.get("items") or [])
    has_thought = any(item.get("kind") in {"body", "list", "quote", "card"} and str(item.get("text") or item.get("about") or "").strip() for group in groups for item in group.get("items") or [])
    target = next((group for group in groups if group.get("id") in _COPY_GROUP_IDS or not _is_media(group)), None)
    if heading and not has_heading:
        item = _item({"kind": "heading", "text": heading, "size": 72 if fmt == "presentation" else 64}, fmt)
        if item:
            if target:
                target["items"].insert(0, item)
            else:
                groups.append({"id": "heading", "box": _text_box(fmt), "items": [item]})
                target = groups[-1]
    if about and not has_thought:
        kind = "list" if _looks_like_list(about) else "body"
        item = _item({"kind": kind, "text": about, "size": 32 if fmt == "presentation" else 28}, fmt)
        if item:
            if target:
                target["items"].append(item)
            else:
                groups.append({"id": "paragraph" if kind == "body" else "list", "box": _text_box(fmt), "items": [item]})
    return {**slide, "groups": groups}


def fit_copy_stack(slide: dict[str, Any], fmt: str) -> dict[str, Any]:
    groups = _clone_groups(slide)
    media = [group for group in groups if _is_media(group)]
    cards = [group for group in groups if _has_cards(group) and group not in media]
    texts = [group for group in groups if group not in media and group not in cards and group.get("items")]
    if not texts:
        return slide
    width, height = canvas_size(fmt)
    x = min(float(group["box"]["x"]) for group in texts)
    y = min(float(group["box"]["y"]) for group in texts)
    right = max(float(group["box"]["x"]) + float(group["box"]["w"]) for group in texts)
    box_w = max(0.18, right - x)
    gap = 0.016
    needed = [max(0.07, _group_content_px(group, fmt, width, height) / height) for group in texts]
    total = sum(needed) + gap * (len(texts) - 1)
    floor = 0.94
    if cards:
        floor = min(floor, min(float(card["box"]["y"]) for card in cards) - gap)
    if y + total > floor:
        y = max(0.06, floor - total)
    if y + total > floor:
        scale = max(0.72, (floor - y) / total)
        needed = [max(0.06, value * scale) for value in needed]
        total = sum(needed) + gap * (len(texts) - 1)
        y = max(0.06, min(y, floor - total))
    cursor = y
    for index, (group, group_h) in enumerate(zip(texts, needed)):
        height_fit = min(group_h, max(0.06, floor - cursor))
        has_code = any(item.get("kind") == "code" for item in group.get("items") or [])
        last = index == len(texts) - 1
        if has_code and last:
            height_fit = max(height_fit, floor - cursor)
        group["box"] = {"x": x, "y": cursor, "w": box_w, "h": height_fit}
        cursor += height_fit + gap
    return {**slide, "groups": [*texts, *cards, *media]}


def _sorted_copy_items(items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    heading_items: list[dict[str, Any]] = []
    paragraph_items: list[dict[str, Any]] = []
    list_items: list[dict[str, Any]] = []
    leftover: list[dict[str, Any]] = []
    for item in items:
        kind = str(item.get("kind") or "")
        if kind == "image":
            continue
        if kind == "heading":
            heading_items.append(dict(item))
        elif kind == "list" or (kind in {"body", "quote"} and _looks_like_list(str(item.get("text") or ""))):
            next_item = dict(item)
            next_item["kind"] = "list"
            next_item["text"] = _list_text(str(item.get("text") or ""))
            list_items.append(next_item)
        elif kind in {"body", "quote", "cta", "code"}:
            paragraph_items.append(dict(item))
        else:
            leftover.append(dict(item))
    return heading_items, paragraph_items, list_items, leftover


def _split_group_in_place(group: dict[str, Any]) -> list[dict[str, Any]]:
    heading_items, paragraph_items, list_items, leftover = _sorted_copy_items(list(group.get("items") or []))
    box = dict(group["box"])
    parts = []
    if heading_items:
        parts.append({"id": "heading" if group.get("id") in _COPY_GROUP_IDS else f"{group.get('id')}-heading", "box": dict(box), "items": heading_items})
    if paragraph_items:
        parts.append({"id": "paragraph" if group.get("id") in _COPY_GROUP_IDS else f"{group.get('id')}-paragraph", "box": dict(box), "items": paragraph_items})
    if list_items:
        parts.append({"id": "list" if group.get("id") in _COPY_GROUP_IDS else f"{group.get('id')}-list", "box": dict(box), "items": list_items})
    if leftover:
        parts.append({**group, "items": leftover})
    if len(parts) <= 1:
        return parts or [{**group, "items": []}]
    return _stack_groups(parts, box)


def split_copy_groups(slide: dict[str, Any], fmt: str, keep_boxes: bool = False) -> dict[str, Any]:
    groups = _clone_groups(slide)
    media = [group for group in groups if _is_media(group)]
    cards = [group for group in groups if _has_cards(group) and group not in media]
    if keep_boxes:
        text_groups = []
        for group in groups:
            if group in media or group in cards:
                continue
            text_groups.extend(_split_group_in_place(group))
        return {**slide, "groups": [*text_groups, *cards, *media]}
    heading_items: list[dict[str, Any]] = []
    paragraph_items: list[dict[str, Any]] = []
    list_items: list[dict[str, Any]] = []
    extras: list[dict[str, Any]] = []
    text_box = None
    for group in groups:
        if group in media or group in cards:
            continue
        text_box = text_box or dict(group["box"])
        found_heading, found_paragraph, found_list, leftover = _sorted_copy_items(list(group.get("items") or []))
        heading_items.extend(found_heading)
        paragraph_items.extend(found_paragraph)
        list_items.extend(found_list)
        if leftover:
            extras.append({**group, "items": leftover})
    box = text_box or _text_box(fmt)
    text_groups = []
    if heading_items:
        text_groups.append({"id": "heading", "box": dict(box), "items": heading_items})
    if paragraph_items:
        text_groups.append({"id": "paragraph", "box": dict(box), "items": paragraph_items})
    if list_items:
        text_groups.append({"id": "list", "box": dict(box), "items": list_items})
    text_groups.extend(extras)
    return {**slide, "groups": [*_stack_groups(text_groups, box), *cards, *media]}


def align_presentation_slide(slide: dict[str, Any]) -> dict[str, Any]:
    layout = str(slide.get("layout") or "stack")
    heading, about = _copy_anchor(slide)
    groups = _drop_minor_items(_clone_groups(slide), heading, about)
    cleaned = []
    for group in groups:
        items = []
        for item in group.get("items") or []:
            if item.get("kind") in {"card", "metric"} and layout not in _CARD_LAYOUTS:
                items.append(_card_item(item))
            else:
                items.append(dict(item))
        cleaned.append({**group, "items": items})
    return split_copy_groups({**slide, "groups": cleaned}, "presentation")


def settle_layout(slide: dict[str, Any], fmt: str) -> dict[str, Any]:
    groups = _clone_groups(slide)
    if not groups:
        return slide
    copy = [group for group in groups if not _is_media(group) and group.get("items")]
    usable = any(float(group["box"].get("w") or 0) >= 0.28 and float(group["box"].get("h") or 0) >= 0.12 for group in copy)
    if not usable and fmt == "presentation":
        return pack_presentation(slide, "photo-right")
    if fmt == "presentation":
        for group in groups:
            for item in group.get("items") or []:
                kind = str(item.get("kind") or "")
                if kind in {"heading", "quote"}:
                    item["size"] = max(int(item.get("size") or 72), 64)
                elif kind in {"body", "list", "cta"}:
                    item["size"] = min(36, max(28, int(item.get("size") or 32)))
                    item["weight"] = "normal"
    return {**slide, "groups": _fit_groups(groups)}


def vary_presentation_layouts(slides: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if len(slides) < 3:
        return [align_presentation_slide(slide) for slide in slides]
    out: list[dict[str, Any]] = []
    prev = ""
    card_used = 0
    last = len(slides) - 1
    for index, slide in enumerate(slides):
        layout = str(slide.get("layout") or "stack")
        if index == 0:
            layout = "cover"
        elif index == last:
            layout = "close"
        else:
            wants_cards = layout in _CARD_LAYOUTS
            repeated = layout == prev or (wants_cards and prev in _CARD_LAYOUTS) or (wants_cards and card_used >= 2)
            if repeated or layout in {"cover", "close"}:
                layout = _PRESENTATION_RHYTHM[index % len(_PRESENTATION_RHYTHM)]
                blocked = layout in {prev, "cover", "close"} or (layout in _CARD_LAYOUTS and (prev in _CARD_LAYOUTS or card_used >= 2))
                if blocked:
                    layout = "split" if prev != "split" else "stack"
            if layout in _CARD_LAYOUTS:
                card_used += 1
        prev = layout
        out.append(align_presentation_slide({**slide, "layout": layout}))
    return out


def pack_presentation(slide: dict[str, Any], direction: str = "photo-right") -> dict[str, Any]:
    slide = align_presentation_slide(slide)
    groups = _clone_groups(slide)
    if not any(group.get("items") for group in groups):
        return slide
    media = [group for group in groups if _is_media(group)]
    cards = [group for group in groups if _has_cards(group)]
    copy = [group for group in groups if group not in media and group not in cards]
    layout = str(slide.get("layout") or "")
    if layout == "fullbleed" and media:
        media[0]["box"] = {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}
        if copy:
            copy = _stack_groups(copy, {"x": 0.07, "y": 0.58, "w": 0.86, "h": 0.32})
            _bump_type(copy, 1.15, "presentation")
        return {**slide, "groups": _fit_groups([*copy, *media[:1]])}
    photo_left = direction == "photo-left"
    text_box = {"x": 0.50, "y": 0.12, "w": 0.44, "h": 0.76} if photo_left else {"x": 0.06, "y": 0.12, "w": 0.44, "h": 0.76}
    if media:
        media[0]["box"] = {"x": 0.06, "y": 0.16, "w": 0.40, "h": 0.68} if photo_left else {"x": 0.54, "y": 0.16, "w": 0.40, "h": 0.68}
    elif layout in _CARD_LAYOUTS:
        text_box = {"x": 0.06, "y": 0.08, "w": 0.88, "h": 0.18}
    if layout in _CARD_LAYOUTS and cards:
        if copy:
            copy = _stack_groups(copy, {"x": text_box["x"], "y": 0.08, "w": text_box["w"], "h": 0.18 if not media else 0.22})
            _bump_type(copy, 1.15, "presentation")
        count = len(cards)
        if media:
            gap = 0.016
            height = (0.50 - gap * (count - 1)) / max(1, count)
            for index, card in enumerate(cards):
                card["box"] = {"x": text_box["x"], "y": 0.34 + index * (height + gap), "w": text_box["w"], "h": height}
        else:
            gap = 0.02
            width = (0.88 - gap * (count - 1)) / count
            for index, card in enumerate(cards):
                card["box"] = {"x": 0.06 + index * (width + gap), "y": 0.30, "w": width, "h": 0.60}
        _bump_type(cards, 1.1, "presentation")
        return {**slide, "groups": _fit_groups([*copy, *cards, *media[:1]])}
    if copy:
        copy = _stack_groups(copy, text_box if media else {"x": 0.07, "y": 0.14, "w": 0.86, "h": 0.72})
        _bump_type(copy, 1.2 if media else 1.35, "presentation")
        for group in copy:
            for item in group.get("items") or []:
                if item.get("kind") in {"heading", "quote"}:
                    item["size"] = max(int(item.get("size") or 72), 72 if media else 108)
                elif item.get("kind") in {"body", "list", "cta"}:
                    item["size"] = min(36, max(28, int(item.get("size") or 32)))
                    item["weight"] = "normal"
    return {**slide, "groups": _fit_groups([*copy, *media[:1]])}


def tighten_slide(slide: dict[str, Any], fmt: str, style: styles.Style | None = None) -> dict[str, Any]:
    if fmt not in _TIGHT_FORMATS:
        return slide
    if style and style["pack"] != "grid":
        return _style_pack(slide, fmt, style)
    groups = [{**group, "box": dict(group["box"]), "items": [dict(item) for item in group.get("items") or []]} for group in slide.get("groups") or []]
    if not any(group.get("items") for group in groups):
        return slide
    width, height = canvas_size(fmt)
    for group in groups:
        if _is_media(group) or not group.get("items"):
            continue
        needed = _group_content_px(group, fmt, width, height) / height
        group["box"]["h"] = min(group["box"]["h"], max(0.1, needed))
    placed, y = _stack_rows(groups, fmt)
    leftover = 0.92 - y
    media = [group for group in placed if _is_media(group)]
    if leftover > 0.04 and media:
        grow = leftover / len(media)
        for group in media:
            group["box"]["h"] = min(0.78, group["box"]["h"] + grow)
        placed, _y = _stack_rows(placed, fmt)
        return {**slide, "groups": _fit_groups(placed)}
    for _pass in range(2):
        leftover = 0.92 - y
        if leftover <= 0.08:
            break
        _bump_type(placed, min(1.7, 0.9 / max(0.35, y)), fmt)
        for group in placed:
            if _is_media(group) or not group.get("items"):
                continue
            needed = _group_content_px(group, fmt, width, height) / height
            group["box"]["h"] = max(group["box"]["h"], min(0.78, needed))
        placed, y = _stack_rows(placed, fmt)
    if fmt == "carousel" and 0.92 - y > 0.16:
        cards = [group for group in placed if any(item.get("kind") in {"card", "metric"} for item in group.get("items") or [])]
        if len(cards) >= 2:
            card_ids = {id(group) for group in cards}
            others = [group for group in placed if id(group) not in card_ids]
            y_cursor = 0.08
            if others:
                placed_others, y_cursor = _stack_rows(others, fmt)
            else:
                placed_others = []
            stacked_cards = []
            for group in cards:
                group["box"]["x"] = 0.08
                group["box"]["w"] = 0.84
                group["box"]["y"] = y_cursor
                needed = _group_content_px(group, fmt, width, height) / height
                group["box"]["h"] = max(0.12, needed)
                y_cursor += group["box"]["h"] + 0.022
                stacked_cards.append(group)
            placed = [*placed_others, *stacked_cards]
            y = max(group["box"]["y"] + group["box"]["h"] for group in placed) + 0.022
            if 0.92 - y > 0.08:
                _bump_type(placed, min(1.45, 0.9 / max(0.35, y)), fmt)
                for group in placed:
                    if _is_media(group) or not group.get("items"):
                        continue
                    needed = _group_content_px(group, fmt, width, height) / height
                    group["box"]["h"] = max(group["box"]["h"], min(0.36, needed))
                placed, _y = _stack_rows(placed, fmt)
    return {**slide, "groups": _fit_groups(placed)}


def _fit_groups(groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not groups:
        return groups
    for group in groups:
        box = group["box"]
        box["w"] = min(1.0, max(0.08, float(box["w"])))
        box["h"] = min(1.0, max(0.06, float(box["h"])))
        box["x"] = min(max(0.0, float(box["x"])), 1.0 - box["w"])
        box["y"] = min(max(0.0, float(box["y"])), 1.0 - box["h"])
    top = min(group["box"]["y"] for group in groups)
    bottom = max(group["box"]["y"] + group["box"]["h"] for group in groups)
    if bottom <= 1.0 and top >= 0.0:
        return groups
    span = max(0.12, bottom - min(top, 0.08))
    scale = min(1.0, 0.88 / span)
    origin = 0.08
    for group in groups:
        box = group["box"]
        box["y"] = origin + (box["y"] - min(top, 0.08)) * scale
        box["h"] = max(0.06, box["h"] * scale)
        box["y"] = min(box["y"], 0.96 - box["h"])
    return groups


def normalize_design(raw: object, fmt: str) -> dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    slides_in = data.get("slides") if isinstance(data.get("slides"), list) else []
    slides = [normalize_slide(slide, index, fmt) for index, slide in enumerate(slides_in)]
    fonts = fonts_of(data.get("fonts") if isinstance(data.get("fonts"), dict) else data)
    return {
        "title": str(data.get("title") or "").strip()[:80],
        "direction": str(data.get("direction") or data.get("artDirection") or "").strip()[:240],
        "style": str(data.get("style") or "").strip()[:40],
        "palette": palette_of(data.get("palette")),
        "fonts": fonts,
        "slides": slides,
    }


def _px(box: dict[str, float], width: int, height: int) -> tuple[float, float, float, float]:
    w = round(min(float(width), max(24.0, box["w"] * width)), 1)
    h = round(min(float(height), max(24.0, box["h"] * height)), 1)
    x = round(min(max(0.0, box["x"] * width), width - w), 1)
    y = round(min(max(0.0, box["y"] * height), height - h), 1)
    return x, y, w, h


def _text_height(text: str, size: int, width: float) -> float:
    chars = max(3, int(width / max(8.0, size * 0.72)))
    lines = 0
    for part in str(text).split("\n"):
        lines += max(1, (len(part) + chars - 1) // chars) if part else 1
    return lines * size * 1.42 + 16


def _min_type(kind: str, fmt: str) -> int:
    if fmt == "presentation":
        return _PRESENTATION_MIN.get(kind, 32)
    if fmt == "carousel":
        return _CAROUSEL_MIN.get(kind, 16)
    return 16


def _fit_size(text: str, size: int, width: float, height: float, floor: int = 16) -> int:
    current = max(floor, size)
    while current > floor and _text_height(text, current, width) > height:
        current -= 2
    return max(floor, current)


def _rect(x: float, y: float, w: float, h: float, fill: str, role: str, object_id: str, group_id: str, *, opacity: float = 1, selectable: bool = True) -> dict[str, Any]:
    return {
        "type": "rect",
        "version": "6.0.0",
        "left": x,
        "top": y,
        "width": w,
        "height": h,
        "fill": fill,
        "opacity": opacity,
        "selectable": selectable,
        "id": object_id,
        "name": role,
        "infinityLayerRole": role,
        "infinityGroupId": group_id,
    }


def _image(src: str, x: float, y: float, w: float, h: float, object_id: str, group_id: str) -> dict[str, Any]:
    return {
        "type": "image",
        "version": "6.0.0",
        "src": src,
        "crossOrigin": "anonymous",
        "left": x,
        "top": y,
        "width": w,
        "height": h,
        "id": object_id,
        "name": "image",
        "infinityLayerRole": "image",
        "infinityGroupId": group_id,
        "infinityFitMode": "cover",
    }


def _text(
    value: str,
    x: float,
    y: float,
    w: float,
    h: float,
    size: int,
    color: str,
    font: str,
    role: str,
    object_id: str,
    group_id: str,
    *,
    align: str,
    weight: str,
) -> dict[str, Any]:
    return {
        "type": "textbox",
        "version": "6.0.0",
        "originX": "left",
        "originY": "top",
        "left": x,
        "top": y,
        "width": w,
        "height": max(h, size),
        "text": value,
        "fontSize": size,
        "fill": color,
        "fontFamily": font,
        "fontWeight": weight,
        "textAlign": align,
        "lineHeight": 1,
        "id": object_id,
        "name": role,
        "infinityLayerRole": role,
        "infinityGroupId": group_id,
    }


def _color_for(item: dict[str, Any], palette: dict[str, str]) -> str:
    raw = str(item.get("color") or "")
    if _HEX.match(raw):
        return raw.upper()
    if item["kind"] in {"kicker", "metric", "cta"}:
        return palette["accent"]
    if item["kind"] == "code":
        return "#F4F1EA" if _luma(palette["bg"]) >= 140 else palette["text"]
    if item["kind"] in {"body", "list", "caption", "label"}:
        return palette["text"]
    return palette["text"]


def slide_has_image(slide: dict[str, Any]) -> bool:
    return any(
        item.get("kind") == "image" and str(item.get("src") or "").strip()
        for group in slide.get("groups") or []
        for item in group.get("items") or []
    )


def slide_objects(meta: dict[str, Any], slide: dict[str, Any], index: int, total: int) -> list[dict[str, Any]]:
    fmt = str(meta.get("format") or "carousel")
    width, height = canvas_size(fmt)
    palette = palette_of(meta.get("palette"))
    fonts = fonts_of(meta.get("fonts"))
    objects: list[dict[str, Any]] = [
        _rect(0, 0, width, height, palette["bg"], "bg", "bg", "bg", selectable=False)
    ]
    pad = 24 if fmt == "presentation" else 22
    gap = 22 if fmt == "presentation" else 14
    for group in slide.get("groups") or []:
        group_id = f"s{index}-{group['id']}"
        gx, gy, gw, gh = _px(group["box"], width, height)
        items = [item for item in group.get("items") or [] if not (fmt in _TIGHT_FORMATS and item.get("kind") in _MINOR_KINDS)]
        has_card = any(item["kind"] in {"card", "metric"} for item in items)
        media_only = items and all(item["kind"] == "image" for item in items)
        on_block = bool(has_card or (items and not media_only and group["id"] not in _COPY_GROUP_IDS))
        if on_block:
            objects.append(_rect(gx, gy, gw, gh, _BLOCK, "surface", f"{group_id}-surface", group_id, opacity=0))
        inset = 0.0 if media_only else min(float(pad), max(0.0, (gw - 40.0) / 2), max(0.0, (gh - 28.0) / 2))
        cursor = gy + inset
        inner_x = gx + inset
        inner_w = gw if media_only else max(24.0, min(gw - inset * 2, width - inner_x))
        limit = gy + gh - inset
        for offset, item in enumerate(items):
            object_id = f"{group_id}-{offset}-{item['kind']}"
            if item["kind"] == "image" and item.get("src"):
                objects.append(_image(item["src"], gx, gy, gw, gh, object_id, group_id))
                continue
            if item["kind"] in _TEXT_KINDS and not str(item.get("text") or "").strip():
                continue
            if item["kind"] == "shape":
                objects.append(_rect(inner_x, cursor, 72, 6, palette["accent"], "accent", object_id, group_id))
                cursor += 18
                continue
            if item["kind"] == "card":
                title_floor = _min_type("heading", fmt)
                title_size = _fit_size(item["text"], max(title_floor, item["size"] - 2), inner_w, gh * 0.42, title_floor)
                title_h = _text_height(item["text"], title_size, inner_w)
                objects.append(_text(item["text"], inner_x, cursor, inner_w, title_h, title_size, palette["text"], fonts["display"], "heading", f"{object_id}-title", group_id, align=item["align"], weight="bold"))
                cursor += title_h + gap
                if item["about"]:
                    about_floor = _min_type("body", fmt)
                    about_size = min(36 if fmt == "presentation" else 32, max(about_floor, int(item.get("size") or 28) - 10))
                    body_size = _fit_size(item["about"], about_size, inner_w, max(40.0, limit - cursor), about_floor)
                    body_h = _text_height(item["about"], body_size, inner_w)
                    objects.append(_text(item["about"], inner_x, cursor, inner_w, body_h, body_size, palette["text"], fonts["body"], "body", f"{object_id}-body", group_id, align=item["align"], weight="normal"))
                    cursor += body_h + gap
                continue
            remain = max(16.0, limit - cursor)
            code = item["kind"] == "code"
            code_pad = 16.0 if code else 0.0
            text_w = max(24.0, inner_w - code_pad * 2)
            floor = _min_type("code" if code else str(item.get("kind") or "body"), fmt)
            wanted = min(int(item["size"] or 28), 28 if code else int(item["size"] or 28))
            if fmt == "presentation":
                wanted = max(floor, int(item["size"] or floor))
            size = _fit_size(item["text"], wanted, text_w, max(16.0, remain - code_pad * 2), floor)
            text_h = _text_height(item["text"], size, text_w)
            block_h = text_h + code_pad * 2
            if cursor + block_h > limit and size > floor:
                size = _fit_size(item["text"], size, text_w, max(16.0, limit - cursor - code_pad * 2), floor)
                text_h = _text_height(item["text"], size, text_w)
                block_h = text_h + code_pad * 2
            if code:
                fill = "#141414" if _luma(palette["bg"]) >= 140 else "#F3EFE8"
                code_h = max(block_h, limit - cursor)
                objects.append(_rect(inner_x, cursor, inner_w, code_h, fill, "code", f"{object_id}-block", group_id))
                objects.append(_text(item["text"], inner_x + code_pad, cursor + code_pad, text_w, min(text_h, max(16.0, code_h - code_pad * 2)), size, "#F4F1EA" if fill == "#141414" else "#141414", "JetBrains Mono", "code", object_id, group_id, align="left", weight="normal"))
                cursor += code_h + gap
                continue
            font = fonts["display"] if item.get("font") == "display" or item.get("kind") in {"heading", "metric", "quote"} else fonts["body"]
            weight = "bold" if item.get("kind") in {"heading", "metric", "cta", "quote"} else "normal"
            objects.append(_text(item["text"], inner_x, cursor, inner_w, text_h, size, _color_for(item, palette), font, item["kind"], object_id, group_id, align=item["align"], weight=weight))
            cursor += block_h + gap
    footer_id = f"s{index}-footer"
    if meta.get("showNumbers"):
        objects.append(_text(f"{index + 1:02} / {total:02}", width - 176, 28, 128, 28, 20, palette["secondary"], fonts["body"], "page", f"{footer_id}-page", footer_id, align="right", weight="normal"))
    return objects


def _clamp_object(obj: dict[str, Any], width: int, height: int) -> dict[str, Any]:
    next_obj = dict(obj)
    box_w = min(float(next_obj.get("width") or 0), float(width))
    box_h = min(float(next_obj.get("height") or 0), float(height))
    left = min(max(0.0, float(next_obj.get("left") or 0)), max(0.0, width - box_w))
    top = min(max(0.0, float(next_obj.get("top") or 0)), max(0.0, height - box_h))
    next_obj["left"] = left
    next_obj["top"] = top
    next_obj["width"] = box_w
    next_obj["height"] = box_h
    return next_obj


def _text_overlap(left: dict[str, Any], right: dict[str, Any]) -> bool:
    return not (
        float(left["left"]) + float(left["width"]) <= float(right["left"])
        or float(right["left"]) + float(right["width"]) <= float(left["left"])
        or float(left["top"]) + float(left["height"]) <= float(right["top"])
        or float(right["top"]) + float(right["height"]) <= float(left["top"])
    )


def separate_text(objects: list[dict[str, Any]], height: int) -> list[dict[str, Any]]:
    texts = [
        obj for obj in objects
        if obj.get("type") == "textbox" and obj.get("infinityLayerRole") != "page"
    ]
    texts.sort(key=lambda obj: (float(obj.get("top") or 0), float(obj.get("left") or 0)))
    for index, current in enumerate(texts):
        for previous in texts[:index]:
            if not _text_overlap(previous, current):
                continue
            current["top"] = float(previous["top"]) + float(previous["height"]) + 12
    if not texts:
        return objects
    overflow = max(float(obj["top"]) + float(obj["height"]) for obj in texts) - (height - 16)
    if overflow > 0:
        top = min(float(obj["top"]) for obj in texts)
        shift = min(overflow, max(0.0, top - 16))
        for obj in texts:
            obj["top"] = float(obj["top"]) - shift
    return objects


@lru_cache(maxsize=64)
def _load_image(src: str) -> Image.Image | None:
    raw = b""
    try:
        if src.startswith("data:image") and "," in src:
            raw = base64.b64decode(src.split(",", 1)[1])
        elif src.startswith("http://") or src.startswith("https://"):
            response = requests.get(src, timeout=8)
            response.raise_for_status()
            raw = response.content
        else:
            return None
        image = Image.open(io.BytesIO(raw))
        image.load()
        return image.convert("RGB")
    except Exception:
        return None


def _cover_luma(image: Image.Image, image_box: dict[str, Any], text_box: dict[str, Any]) -> float | None:
    ix, iy = float(image_box["left"]), float(image_box["top"])
    iw, ih = float(image_box["width"]), float(image_box["height"])
    tx, ty = float(text_box["left"]), float(text_box["top"])
    tw, th = float(text_box["width"]), float(text_box["height"])
    left = max(ix, tx)
    top = max(iy, ty)
    right = min(ix + iw, tx + tw)
    bottom = min(iy + ih, ty + th)
    if right - left < 4 or bottom - top < 4 or iw <= 0 or ih <= 0:
        return None
    img_w, img_h = image.size
    scale = max(iw / img_w, ih / img_h)
    drawn_w = img_w * scale
    drawn_h = img_h * scale
    origin_x = ix + (iw - drawn_w) / 2
    origin_y = iy + (ih - drawn_h) / 2
    crop = (
        max(0, int((left - origin_x) / scale)),
        max(0, int((top - origin_y) / scale)),
        min(img_w, int((right - origin_x) / scale) + 1),
        min(img_h, int((bottom - origin_y) / scale) + 1),
    )
    if crop[2] <= crop[0] or crop[3] <= crop[1]:
        return None
    sample = image.crop(crop).resize((24, 24))
    raw = sample.tobytes()
    if len(raw) < 3:
        return None
    total = 0.0
    count = 0
    for index in range(0, len(raw), 3):
        total += 0.2126 * raw[index] + 0.7152 * raw[index + 1] + 0.0722 * raw[index + 2]
        count += 1
    return total / count


def contrast_text_on_photos(objects: list[dict[str, Any]]) -> list[dict[str, Any]]:
    images = [obj for obj in objects if obj.get("type") == "image" and obj.get("src")]
    if not images:
        return objects
    for obj in objects:
        if obj.get("type") != "textbox" or obj.get("infinityLayerRole") == "page":
            continue
        luma = None
        for image in images:
            if not _text_overlap(obj, image):
                continue
            loaded = _load_image(str(image.get("src") or ""))
            if loaded is None:
                continue
            luma = _cover_luma(loaded, image, obj)
            if luma is not None:
                break
        if luma is None:
            continue
        obj["fill"] = "#171717" if luma >= 140 else "#F7F5F0"
    return objects


def assert_inside(objects: list[dict[str, Any]], width: int, height: int) -> None:
    for obj in objects:
        left = float(obj.get("left") or 0)
        top = float(obj.get("top") or 0)
        box_w = float(obj.get("width") or 0)
        box_h = float(obj.get("height") or 0)
        if left < -0.5 or top < -0.5 or left + box_w > width + 1 or top + box_h > height + 1:
            raise ValueError(f"object {obj.get('id')} is outside the canvas")


def build_fabric(meta: dict[str, Any], slides: list[dict[str, Any]]) -> dict[str, Any]:
    fmt = str(meta.get("format") or "carousel")
    width, height = canvas_size(fmt)
    from_pins = fmt == "carousel" and bool(meta.get("from_pins"))
    style = styles.get(str(meta.get("style") or "")) if fmt in {"carousel", "presentation"} else None
    slides = [normalize_slide(slide, index, fmt) for index, slide in enumerate(slides)]
    follow_layout = bool(meta.get("follow_layout")) and fmt in {"carousel", "presentation"}
    if fmt in _TIGHT_FORMATS:
        slides = [drop_noise_slide(slide) for slide in slides]
        slides = [ensure_slide_copy(slide, fmt) for slide in slides]
        slides = [split_copy_groups(slide, fmt, keep_boxes=follow_layout) for slide in slides]
    if style and not from_pins and not follow_layout:
        slides = [styles.dress_slide(slide, style) for slide in slides]
        meta = {**meta, "fonts": fonts_of(style["fonts"])}
    if follow_layout:
        slides = [settle_layout(slide, fmt) for slide in slides]
    elif fmt == "presentation":
        slides = vary_presentation_layouts(slides)
        direction = str(meta.get("layer_direction") or "photo-right")
        slides = [pack_presentation(slide, direction) for slide in slides]
    elif fmt == "carousel":
        laid = []
        for slide in slides:
            if from_pins and slide_has_image(slide):
                laid.append(slide)
                continue
            current = tighten_slide(slide, fmt, style)
            laid.append(separate_columns(current, fmt))
        slides = laid
    elif fmt in _TIGHT_FORMATS:
        slides = [tighten_slide(slide, fmt, style) for slide in slides]
    if fmt in _TIGHT_FORMATS and not follow_layout:
        slides = [fit_copy_stack(slide, fmt) for slide in slides]
    fabric_slides = []
    for index, slide in enumerate(slides):
        objects = [_clamp_object(obj, width, height) for obj in slide_objects(meta, slide, index, len(slides))]
        if fmt in _TIGHT_FORMATS:
            objects = [_clamp_object(obj, width, height) for obj in separate_text(objects, height)]
            objects = contrast_text_on_photos(objects)
        objects = [obj for obj in objects if obj.get("type") != "textbox" or str(obj.get("text") or "").strip()]
        assert_inside(objects, width, height)
        fabric_slides.append({
            "version": "6.0.0",
            "objects": objects,
            "background": palette_of(meta.get("palette"))["bg"],
            "width": width,
            "height": height,
            "slideIndex": index,
            "slideLabel": f"Frame {index + 1}",
        })
    fonts = fonts_of(meta.get("fonts"))
    packed_meta = {
        **meta,
        "fonts": fonts,
        "fontUrls": {
            "display": config.google_font_url(fonts["display"]),
            "body": config.google_font_url(fonts["body"]),
            "code": config.google_font_url("JetBrains Mono"),
        },
        "canvas": {"format": canvas_id(fmt), "formats": list(FORMATS)},
    }
    return {"meta": packed_meta, "slides": fabric_slides}


def post_text(content: dict[str, Any]) -> str:
    parts: list[str] = []
    for key in ("hook", "body", "cta"):
        value = str(content.get(key) or "").strip()
        if value and value not in parts:
            parts.append(value)
    tags = [str(tag).strip() for tag in (content.get("hashtags") or []) if str(tag).strip()]
    if tags:
        parts.append(" ".join(tags))
    if parts:
        return "\n\n".join(parts)
    return str(content.get("title") or "").strip()


def loose_fabric(meta: dict[str, Any], objects: list[dict[str, Any]], width: int, height: int) -> dict[str, Any]:
    fonts = fonts_of(meta.get("fonts"))
    packed_meta = {
        **meta,
        "fonts": fonts,
        "fontUrls": {
            "display": config.google_font_url(fonts["display"]),
            "body": config.google_font_url(fonts["body"]),
        },
        "canvas": {"format": canvas_id(str(meta.get("format") or "carousel")), "formats": list(FORMATS)},
    }
    packed_meta.pop("brand", None)
    packed_meta.pop("showBrand", None)
    return {
        "meta": packed_meta,
        "slides": [{
            "version": "6.0.0",
            "objects": objects,
            "background": "transparent",
            "width": width,
            "height": height,
            "slideIndex": 0,
            "slideLabel": "Frame 1",
        }],
    }


def build_post_fabric(meta: dict[str, Any], content: dict[str, Any]) -> dict[str, Any]:
    width, height = canvas_size("text")
    fonts = fonts_of(meta.get("fonts"))
    text = post_text(content)
    size = 42
    box = _text(
        text,
        72,
        72,
        width - 144,
        max(size * 2, _text_height(text, size, width - 144)),
        size,
        "#171717",
        fonts["body"],
        "body",
        "post-text",
        "post",
        align="left",
        weight="normal",
    )
    return loose_fabric({**meta, "format": "text"}, [box], width, height)


def build_ad_fabric(meta: dict[str, Any], url: str) -> dict[str, Any]:
    width, height = canvas_size("ad")
    objects: list[dict[str, Any]] = []
    if str(url or "").strip():
        objects.append(_image(str(url).strip(), 0, 0, width, height, "ad-image", "ad"))
    return loose_fabric({**meta, "format": "ad"}, objects, width, height)


def image_jobs(slides: list[dict[str, Any]]) -> list[tuple[int, int, int, dict[str, Any]]]:
    jobs = []
    for slide_index, slide in enumerate(slides):
        for group_index, group in enumerate(slide.get("groups") or []):
            for item_index, item in enumerate(group.get("items") or []):
                if item.get("kind") == "image" and item.get("prompt") and not item.get("src"):
                    jobs.append((slide_index, group_index, item_index, item))
    return jobs

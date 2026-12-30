"""Turn planned groups into editable Fabric layers."""
from __future__ import annotations

import base64
import io
import re
from functools import lru_cache
from typing import Any

import numpy as np
import requests
from PIL import Image

import config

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
    "PT Sans",
    "PT Serif",
    "Playfair Display",
    "Cormorant Garamond",
    "Literata",
    "Yeseva One",
    "Oranienbaum",
    "Prata",
    "Forum",
    "Philosopher",
    "Old Standard TT",
    "Alegreya",
    "Alegreya Sans",
    "IBM Plex Sans",
    "IBM Plex Serif",
    "Spectral",
    "Lora",
    "Merriweather",
    "Oswald",
    "Russo One",
    "Tektur",
    "Kelly Slab",
    "Poiret One",
    "Golos Text",
    "Commissioner",
    "Geologica",
    "Jost",
    "Fira Sans",
    "Source Sans 3",
    "Wix Madefor Text",
    "Wix Madefor Display",
    "Sofia Sans",
    "Raleway",
    "Fraunces",
    "DM Sans",
    "Outfit",
    "Noto Sans",
    "Noto Sans JP",
    "Noto Serif JP",
    "Noto Sans SC",
    "Noto Serif SC",
    "Noto Sans KR",
    "Noto Serif KR",
    "Noto Sans Arabic",
    "Noto Naskh Arabic",
    "Noto Sans Hebrew",
    "Noto Serif Hebrew",
    "Noto Sans Devanagari",
    "Noto Serif Devanagari",
    "Noto Sans Thai",
    "Noto Serif Thai",
    "Noto Sans Armenian",
    "Noto Serif Armenian",
    "Noto Sans Georgian",
    "Noto Serif Georgian",
)
_MEDIA_KINDS = {"image", "illustration"}
_DATA_KINDS = {"chart", "table"}
_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
_FALLBACK = {
    "bg": "#F0EEE9",
    "text": "#351E28",
    "secondary": "#83807B",
    "accent": "#32575D",
    "surface": "transparent",
}
_BLOCK = "transparent"
_TIGHT_FORMATS = {"carousel", "presentation"}
_TEXT_KINDS = {"kicker", "heading", "body", "list", "caption", "metric", "label", "cta", "quote", "code", "mark"}
_LIST_LINE = re.compile(r"^(?:[-*•–—]|\d+[.)])\s+")
_CODE_LINE = re.compile(r"^(?:\$ |>>> |cargo |rustc |rustup |npm |pnpm |pip |python |git |curl )", re.I)
_FENCE = re.compile(r"```(?:\w+)?\n?(.*?)```", re.S)
_SIZE = {
    "presentation": {"heading": 112, "body": 36, "list": 36, "kicker": 28, "metric": 96, "quote": 56, "code": 36, "mark": 24},
    "carousel": {"heading": 72, "body": 32, "list": 32, "kicker": 24, "metric": 80, "quote": 44, "code": 32, "mark": 24},
    "reel": {"heading": 76, "body": 32, "list": 32, "kicker": 24, "metric": 80, "quote": 48, "code": 32, "mark": 24},
}
_PRESENTATION_MIN = {"heading": 84, "quote": 44, "metric": 64, "card": 32, "body": 32, "list": 32, "code": 32, "cta": 36, "mark": 22}
_CAROUSEL_MIN = {"heading": 56, "quote": 36, "metric": 52, "body": 28, "list": 28, "card": 28, "cta": 28, "code": 28, "mark": 22}
_DEFAULT_BOX = (0.08, 0.16, 0.84, 0.68)
_EMOJI = re.compile(
    "["
    "\U0001F1E6-\U0001F1FF"
    "\U0001F300-\U0001FAFF"
    "\U00002700-\U000027BF"
    "\U00002600-\U000026FF"
    "\U0000FE0F"
    "\U0000200D"
    "]+"
)
_HASHTAG = re.compile(r"(^|\s)#[\wа-яёА-ЯЁ]+", re.U)
_PAGE_FRAC = re.compile(r"^\d{1,2}\s*/\s*\d{1,2}$")
_PAGE_PAD = re.compile(r"^0\d$")
_PAGE_NUM = re.compile(r"^\d{1,2}$")
_PAGE_SEQ = re.compile(r"^(?:0?\d{1,2})(?:\s+0?\d{1,2}){1,}$")
_IDEA_LABEL = re.compile(r"(?i)^(?:идея|idea|шаг|step|пункт|point|слайд|slide)\s*[#:]?\s*0*\d{1,2}\.?$")
_NOISE_KINDS = {"kicker", "caption", "label", "mark"}
_BODY_KINDS = {"body", "list", "quote", "cta"}
_LOCKED_ROLES = {"chart", "table", "page"}
_META_COPY = re.compile(
    r"(?i)("
    r"concluding slide|wrapping up the presentation|encouraging thank|"
    r"this slide|the slide (shows|is|should|will)|placeholder|lorem ipsum|"
    r"opening slide|closing slide|final slide|hook slide|cta slide|"
    r"call to action slide|slide purpose|leave (this|the) text|"
    r"write (the )?(heading|copy|title|body)|insert (heading|text|copy)|"
    r"short placeholder|empty text|director note|"
    r"this presentation|the presentation (opens|covers|starts|introduces)|"
    r"opening part|introduction to the presentation|"
    r"(?:first|next|last)\s+(?:two|three|\d+)\s+ideas|"
    r"ideas?\s+(?:include|propose|cover|show)|"
    r"заключительн\w+ слайд|этот слайд|плейсхолдер|заглушк|"
    r"текст слайда|здесь будет|напишите заголовок|оставь короткий|"
    r"вводн\w+\s+част|вводн\w+\s+слайд|част[ьи]\s+презентац|"
    r"роль слайда|описывает слайд|"
    r"перв\w+\s+(?:две|три|четыре|\d+)\s+иде|"
    r"втор\w+\s+и\s+трет|треть\w+\s+и\s+четверт|четверт\w+\s+и\s+пят|"
    r"идеи\s+(?:включа|предлаг|описыва|раскрыва|показыва)"
    r")"
)
_GRID = {
    "presentation": {"margin": 0.06, "step": 0.01, "gap": 0.016, "px": 8},
    "carousel": {"margin": 0.08, "step": 0.01, "gap": 0.014, "px": 8},
}
_AI_MARK = re.compile(
    r"(?i)\b(?:generated by ai|made with ai|as an ai|chatgpt|сгенерировано(?:\s+ии|\s+нейросетью)?|создано нейросетью)\b"
)


def clean_copy(text: str) -> str:
    cleaned = _EMOJI.sub("", str(text or ""))
    cleaned = _HASHTAG.sub(r"\1", cleaned)
    cleaned = _AI_MARK.sub("", cleaned)
    cleaned = cleaned.replace("—", ", ").replace("–", ", ").replace("―", ", ")
    for mark in ("«", "»", "“", "”", "„", "‟", "‹", "›", '"'):
        cleaned = cleaned.replace(mark, "")
    cleaned = re.sub(r"\s+,", ",", cleaned)
    cleaned = re.sub(r",\s*,+", ",", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip(" \t|,")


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


def structure_palette(raw: object) -> dict[str, str]:
    data = raw if isinstance(raw, dict) else {}
    if not str(data.get("bg") or "").strip():
        return palette_of(_FALLBACK)
    return palette_of(data)


def fonts_of(raw: object) -> dict[str, str]:
    data = raw if isinstance(raw, dict) else {}
    display = font_name(data.get("display") or data.get("displayFont"), "Manrope")
    body = font_name(data.get("body") or data.get("bodyFont"), display)
    return {"display": display, "body": body}


def box_of(raw: object, fallback: tuple[float, float, float, float]) -> dict[str, float]:
    data = raw if isinstance(raw, dict) else {}
    x = _frac(data.get("x"), fallback[0])
    y = _frac(data.get("y"), fallback[1])
    w = min(1.0, max(0.08, _frac(data.get("w"), fallback[2])))
    h = min(1.0, max(0.06, _frac(data.get("h"), fallback[3])))
    x = min(x, max(0.0, 1.0 - w))
    y = min(y, max(0.0, 1.0 - h))
    return {"x": x, "y": y, "w": w, "h": h}


def default_box() -> dict[str, float]:
    x, y, w, h = _DEFAULT_BOX
    return {"x": x, "y": y, "w": w, "h": h}


def _chart_value(raw: object) -> float | None:
    if isinstance(raw, bool) or raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    text = str(raw).strip().replace("%", "").replace(",", ".")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def chart_series(raw: object) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if not isinstance(raw, list):
        return out
    for entry in raw[:8]:
        label = ""
        value: float | None = None
        if isinstance(entry, dict):
            label = clean_copy(str(entry.get("label") or entry.get("name") or entry.get("text") or ""))
            value = _chart_value(entry.get("value") if "value" in entry else entry.get("y"))
        elif isinstance(entry, (list, tuple)) and len(entry) >= 2:
            label = clean_copy(str(entry[0]))
            value = _chart_value(entry[1])
        if value is None:
            continue
        out.append({"label": (label or str(len(out) + 1))[:40], "value": value})
    return out


def chart_type(raw: object) -> str:
    name = str(raw or "bar").strip().lower()
    if name in {"pie", "donut", "share", "doughnut"}:
        return "share"
    if name in {"line", "trend"}:
        return "line"
    return "bar"


def table_data(columns_raw: object, rows_raw: object) -> tuple[list[str], list[list[str]]]:
    columns = [clean_copy(str(item))[:40] for item in (columns_raw or []) if str(item).strip()][:4] if isinstance(columns_raw, list) else []
    rows: list[list[str]] = []
    if isinstance(rows_raw, list):
        for row in rows_raw[:6]:
            cells: list[str] = []
            if isinstance(row, dict):
                source = [row.get(column) for column in columns] if columns else list(row.values())
                cells = [clean_copy(str(item or ""))[:40] for item in source]
            elif isinstance(row, list):
                cells = [clean_copy(str(item or ""))[:40] for item in row[:4]]
            if any(cells):
                rows.append(cells)
    width = max([len(columns), *[len(row) for row in rows]], default=0)
    width = min(4, width)
    if width:
        columns = (columns + [""] * width)[:width]
        rows = [(row + [""] * width)[:width] for row in rows]
    return columns, rows


def looks_like_list(text: str) -> bool:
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
    if kind in {"arrow", "doodle", "sticker", "detail"}:
        kind = "illustration"
    if kind in {"pre", "codeblock", "code_block", "snippet"}:
        kind = "code"
    if kind in {"aside", "note", "annotation"}:
        kind = "mark"
    if kind in {"graph", "bar", "bars", "plot", "pie", "donut"}:
        data = {**data, "chartType": data.get("chartType") or kind}
        kind = "chart"
    if kind in {"grid", "matrix"}:
        kind = "table"
    if kind not in _TEXT_KINDS | _MEDIA_KINDS | _DATA_KINDS | {"card", "shape"}:
        return None
    sizes = _SIZE.get(fmt) or _SIZE["carousel"]
    text = str(data.get("text") or data.get("title") or data.get("code") or "").strip()
    about = str(data.get("about") or data.get("body") or "").strip()
    if kind != "code":
        text = clean_copy(text)
        about = clean_copy(about)
    code_like = kind == "code" or bool(_FENCE.search(text) or _CODE_LINE.search(text))
    item = {
        "kind": kind,
        "text": text[:480] if code_like or kind == "list" or looks_like_list(text) else text[:240],
        "about": about[:320],
        "prompt": str(data.get("prompt") or "").strip()[:800],
        "src": str(data.get("src") or data.get("url") or "").strip(),
        "size": int(max(sizes.get(kind, sizes["body"]), min(180, _num(data.get("size") or data.get("fontSize"), sizes.get(kind, sizes["body"]))))),
        "align": str(data.get("align") or "left") if str(data.get("align") or "") in {"left", "center", "right"} else "left",
        "weight": "bold" if kind in {"heading", "metric", "cta", "quote"} else "normal",
        "font": "code" if kind == "code" else "display" if kind in {"heading", "metric", "quote"} else "body",
        "color": str(data.get("color") or "").strip(),
        "angle": max(-8.0, min(8.0, _num(data.get("angle"), 0.0))),
    }
    if kind == "image" and ("rounded" in data or "radius" in data):
        item["rounded"] = bool(data.get("rounded") or data.get("radius"))
    if kind in _MEDIA_KINDS and not item["prompt"] and not item["src"]:
        return None
    if kind == "chart":
        item["chartType"] = chart_type(data.get("chartType") or data.get("type"))
        item["series"] = chart_series(data.get("series") or data.get("values") or data.get("points"))
        item["text"] = clean_copy(str(data.get("text") or ""))[:80]
    if kind == "table":
        columns, rows = table_data(data.get("columns") or data.get("headers"), data.get("rows"))
        item["columns"] = columns
        item["rows"] = rows
        item["text"] = clean_copy(str(data.get("text") or ""))[:80]
    if kind == "body" and looks_like_list(item["text"]):
        item["kind"] = "list"
        item["text"] = _list_text(item["text"])
    if kind == "list":
        item["text"] = _list_text(item["text"])
    if kind == "body" and (_FENCE.search(item["text"]) or _CODE_LINE.search(item["text"])):
        item["kind"] = "code"
        item["font"] = "code"
        item["text"] = _FENCE.sub(lambda match: match.group(1).strip(), item["text"]).strip()[:480]
    return item


def normalize_slide(raw: object, index: int, fmt: str) -> dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    layout = str(data.get("layout") or data.get("recipe") or "").strip().lower() or ("cover" if index == 0 else "stack")
    groups_in = data.get("groups") if isinstance(data.get("groups"), list) else []
    groups: list[dict[str, Any]] = []
    for offset, group_raw in enumerate(groups_in):
        group = group_raw if isinstance(group_raw, dict) else {}
        group_id = str(group.get("id") or f"group-{offset + 1}").strip() or f"group-{offset + 1}"
        items = [item for item in (_item(entry, fmt) for entry in (group.get("items") or [])) if item]
        if not items and not group_id.startswith("media"):
            continue
        groups.append({
            "id": group_id,
            "box": box_of(group.get("box"), _DEFAULT_BOX),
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
        groups = []
        if prompt or src:
            groups.append({"id": "media", "box": default_box(), "items": [_item({"kind": "image", "prompt": prompt, "src": src}, fmt)]})
        if items:
            groups.append({"id": "copy", "box": default_box(), "items": [item for item in items if item]})
    heading = next((item["text"] for group in groups for item in group["items"] if item["kind"] == "heading"), "")
    about = next((item["text"] for group in groups for item in group["items"] if item["kind"] in {"body", "quote", "list"}), "")
    if not about:
        about = _visual_about(groups)
    media_items = [item for group in groups for item in group["items"] if item["kind"] in _MEDIA_KINDS]
    image = next((item for item in media_items if item["kind"] == "image"), None) or next(iter(media_items), None)
    packed = {
        "layout": layout,
        "heading": heading or str(data.get("heading") or "").strip(),
        "about": about or str(data.get("about") or "").strip(),
        "imageUrl": (image or {}).get("src") or "",
        "imagePrompt": (image or {}).get("prompt") or "",
        "groups": groups,
    }
    recipe = str(data.get("recipe") or "").strip().lower()
    if recipe:
        packed["recipe"] = recipe
    return packed


def _clone_groups(slide: dict[str, Any]) -> list[dict[str, Any]]:
    return [{**group, "box": dict(group["box"]), "items": [dict(item) for item in group.get("items") or []]} for group in slide.get("groups") or []]


def is_page_mark(text: object, box: dict[str, Any] | None = None, kind: str = "") -> bool:
    value = str(text or "").strip()
    if not value:
        return False
    if str(kind or "") == "metric":
        return bool(_PAGE_FRAC.match(value))
    if _PAGE_FRAC.match(value) or _PAGE_PAD.match(value) or _PAGE_SEQ.match(value) or _PAGE_NUM.match(value):
        return True
    del box
    return False


def without_page_marks(slide: dict[str, Any]) -> dict[str, Any]:
    groups = []
    for group in slide.get("groups") or []:
        box = group.get("box") if isinstance(group.get("box"), dict) else {}
        items = [
            item
            for item in group.get("items") or []
            if not is_page_mark(item.get("text"), box, str(item.get("kind") or ""))
        ]
        if items:
            groups.append({**group, "items": items})
    heading = str(slide.get("heading") or "").strip()
    about = str(slide.get("about") or "").strip()
    packed = {**slide, "groups": groups}
    if is_page_mark(heading):
        packed["heading"] = next((item["text"] for group in groups for item in group.get("items") or [] if item.get("kind") == "heading"), "")
    if is_page_mark(about):
        packed["about"] = next((item["text"] for group in groups for item in group.get("items") or [] if item.get("kind") in {"body", "quote", "list"}), "") or _visual_about(groups)
    return packed


def is_meta_copy(text: object) -> bool:
    return bool(_META_COPY.search(str(text or "")))


def is_idea_label(text: object) -> bool:
    return bool(_IDEA_LABEL.match(str(text or "").strip()))


def _noise_text(text: object, box: dict[str, Any] | None, kind: str) -> bool:
    value = str(text or "").strip()
    if not value:
        return False
    return is_page_mark(value, box, kind) or is_idea_label(value) or is_meta_copy(value)


def _kept_copy(text: object, box: dict[str, Any] | None = None, kind: str = "") -> str:
    value = str(text or "").strip()
    if not value or _noise_text(value, box, kind):
        return ""
    return value


def _visual_about(groups: list[dict[str, Any]]) -> str:
    cards = [
        str(item.get("about") or item.get("text") or "").strip()
        for group in groups
        for item in group.get("items") or []
        if item.get("kind") == "card"
    ]
    if any(cards):
        return " ".join(part for part in cards if part)
    for group in groups:
        for item in group.get("items") or []:
            if item.get("kind") == "table":
                rows = item.get("rows") if isinstance(item.get("rows"), list) else []
                cells = [str(cell).strip() for row in rows if isinstance(row, list) for cell in row if str(cell).strip()]
                if cells:
                    return ", ".join(cells[:6])
            if item.get("kind") == "chart":
                labels = [str(point.get("label") or "").strip() for point in item.get("series") or [] if isinstance(point, dict)]
                if any(labels):
                    return ", ".join(label for label in labels if label)
            if item.get("kind") == "metric" and str(item.get("text") or "").strip():
                return str(item.get("text") or "").strip()
    return ""


def has_visual_payload(slide: dict[str, Any]) -> bool:
    cards = 0
    for group in slide.get("groups") or []:
        for item in group.get("items") or []:
            kind = str(item.get("kind") or "")
            if kind == "chart" and chart_series(item.get("series")):
                return True
            if kind == "table":
                _columns, rows = table_data(item.get("columns"), item.get("rows"))
                if rows:
                    return True
            if kind == "card":
                cards += 1
            if kind == "metric" and str(item.get("text") or "").strip():
                return True
    return cards >= 2


def without_extra_copy(slide: dict[str, Any]) -> dict[str, Any]:
    groups_in = slide.get("groups") if isinstance(slide.get("groups"), list) else []
    has_heading = any(
        str(item.get("kind") or "") == "heading"
        for group in groups_in
        for item in group.get("items") or []
        if not _noise_text(item.get("text"), group.get("box") if isinstance(group.get("box"), dict) else {}, str(item.get("kind") or ""))
    )
    has_body = any(
        str(item.get("kind") or "") in _BODY_KINDS | {"card"}
        for group in groups_in
        for item in group.get("items") or []
        if not _noise_text(item.get("text"), group.get("box") if isinstance(group.get("box"), dict) else {}, str(item.get("kind") or ""))
    )
    planned_cards = sum(
        1
        for group in groups_in
        for item in group.get("items") or []
        if str(item.get("kind") or "") == "card"
    )
    heading_kept = False
    body_kept = False
    code_kept = False
    chart_kept = False
    table_kept = False
    metric_kept = False
    cards_kept = 0
    groups: list[dict[str, Any]] = []
    for group in groups_in:
        box = group.get("box") if isinstance(group.get("box"), dict) else {}
        items = []
        for item in group.get("items") or []:
            next_item = dict(item)
            kind = str(next_item.get("kind") or "")
            text = str(next_item.get("text") or "").strip()
            about = str(next_item.get("about") or "").strip()
            if kind in _MEDIA_KINDS or kind == "shape":
                items.append(next_item)
                continue
            if _noise_text(text, box, kind) or _noise_text(about, box, kind):
                continue
            if kind == "kicker" and not has_heading and not heading_kept:
                next_item["kind"] = "heading"
                kind = "heading"
            elif kind in {"caption", "label"} and not has_body and not body_kept:
                next_item["kind"] = "body"
                kind = "body"
            elif kind in _NOISE_KINDS:
                continue
            if kind == "heading":
                if heading_kept:
                    continue
                heading_kept = True
            elif kind == "code":
                if code_kept:
                    continue
                code_kept = True
            elif kind == "chart":
                if chart_kept:
                    continue
                chart_kept = True
            elif kind == "table":
                if table_kept:
                    continue
                table_kept = True
            elif kind == "metric":
                if metric_kept:
                    continue
                metric_kept = True
            elif kind == "card":
                if cards_kept >= 2:
                    continue
                cards_kept += 1
            elif kind in _BODY_KINDS:
                if planned_cards >= 2 or body_kept:
                    continue
                body_kept = True
            else:
                continue
            items.append(next_item)
        if items:
            groups.append({**group, "items": items})
    heading = next((str(item.get("text") or "").strip() for group in groups for item in group.get("items") or [] if item.get("kind") == "heading"), "")
    about = next((str(item.get("text") or item.get("about") or "").strip() for group in groups for item in group.get("items") or [] if item.get("kind") in _BODY_KINDS | {"card"}), "")
    return {
        **slide,
        "groups": groups,
        "heading": heading or _kept_copy(slide.get("heading")),
        "about": about or _visual_about(groups) or _kept_copy(slide.get("about")),
    }


def _grid_of(fmt: str) -> dict[str, float]:
    return _GRID.get(fmt) or _GRID["carousel"]


def _snap_px(value: float, step: float) -> float:
    return round(value / step) * step


def apply_photo_corners(slide: dict[str, Any]) -> dict[str, Any]:
    groups = _clone_groups(slide)
    for group in groups:
        for item in group.get("items") or []:
            if item.get("kind") != "image":
                continue
            item["rounded"] = bool(item.get("rounded"))
    return {**slide, "groups": groups}


def _px(box: dict[str, float], width: int, height: int) -> tuple[float, float, float, float]:
    w = round(min(float(width), max(24.0, box["w"] * width)), 1)
    h = round(min(float(height), max(24.0, box["h"] * height)), 1)
    x = round(min(max(0.0, box["x"] * width), width - w), 1)
    y = round(min(max(0.0, box["y"] * height), height - h), 1)
    return x, y, w, h


def _char_ratio(kind: str = "body") -> float:
    if kind in {"heading", "metric", "quote", "cta"}:
        return 0.74
    return 0.64


def _text_height(text: str, size: int, width: float, kind: str = "body") -> float:
    chars = max(3, int(width / max(8.0, size * _char_ratio(kind))))
    lines = 0
    for part in str(text).split("\n"):
        lines += max(1, (len(part) + chars - 1) // chars) if part else 1
    return lines * size * 0.9 + 8


def _min_type(kind: str, fmt: str) -> int:
    if fmt == "presentation":
        return _PRESENTATION_MIN.get(kind, 32)
    if fmt == "carousel":
        return _CAROUSEL_MIN.get(kind, 16)
    return 16


def _fit_size(text: str, size: int, width: float, height: float, floor: int = 16, kind: str = "body") -> int:
    current = max(floor, size)
    while current > floor and _text_height(text, current, width, kind) > height:
        current -= 2
    return max(floor, current)


def _rect(x: float, y: float, w: float, h: float, fill: str, role: str, object_id: str, group_id: str, *, opacity: float = 1, selectable: bool = True, radius: float = 0) -> dict[str, Any]:
    item = {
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
    if radius:
        item["rx"] = radius
        item["ry"] = radius
    return item


def _image(src: str, x: float, y: float, w: float, h: float, object_id: str, group_id: str, *, angle: float = 0, fit: str = "cover", rounded: bool = False) -> dict[str, Any]:
    item = {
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
        "infinityFitMode": fit,
    }
    if angle:
        item["angle"] = round(float(angle), 2)
    if rounded and fit == "cover":
        radius = max(18.0, min(w, h) * 0.08)
        item["rx"] = radius
        item["ry"] = radius
        item["clipPath"] = {
            "type": "rect",
            "width": w,
            "height": h,
            "rx": radius,
            "ry": radius,
            "originX": "center",
            "originY": "center",
        }
    return item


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
    kind: str = "body",
) -> dict[str, Any]:
    leading = 0.9
    return {
        "type": "textbox",
        "version": "6.0.0",
        "originX": "left",
        "originY": "top",
        "left": x,
        "top": y,
        "width": w,
        "height": max(h, size * leading),
        "text": value,
        "fontSize": size,
        "fill": color,
        "fontFamily": font,
        "fontWeight": weight,
        "textAlign": align,
        "lineHeight": leading,
        "id": object_id,
        "name": role,
        "infinityLayerRole": role,
        "infinityGroupId": group_id,
    }


def _color_for(item: dict[str, Any], palette: dict[str, str]) -> str:
    fallback = palette["accent"] if item["kind"] in {"kicker", "metric", "cta", "mark"} else palette["text"]
    raw = str(item.get("color") or "")
    if _HEX.match(raw) and abs(_luma(raw) - _luma(palette["bg"])) >= 70:
        return raw.upper()
    return fallback


def compose_shape_fill(item: dict[str, Any], palette: dict[str, str]) -> str:
    raw = str(item.get("color") or "")
    if _HEX.match(raw):
        return raw.upper()
    return palette["accent"]


def _format_value(value: float) -> str:
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.1f}".rstrip("0").rstrip(".")


def _chart_objects(
    item: dict[str, Any],
    gx: float,
    gy: float,
    gw: float,
    gh: float,
    palette: dict[str, str],
    fonts: dict[str, str],
    group_id: str,
    object_id: str,
    fmt: str,
) -> list[dict[str, Any]]:
    series = chart_series(item.get("series"))
    if not series:
        return []
    objects: list[dict[str, Any]] = []
    kind = chart_type(item.get("chartType"))
    label_size = 22 if fmt == "presentation" else 18
    if kind == "share":
        total = sum(max(0.0, point["value"]) for point in series) or 1.0
        cursor = gx
        bar_h = min(36.0, max(18.0, gh * 0.18))
        bar_y = gy + 8
        for index, point in enumerate(series):
            width = max(8.0, gw * max(0.0, point["value"]) / total)
            if cursor + width > gx + gw:
                width = max(8.0, gx + gw - cursor)
            objects.append(_rect(cursor, bar_y, width, bar_h, palette["accent"] if index % 2 == 0 else palette["secondary"], "chart", f"{object_id}-share-{index}", group_id, radius=4))
            cursor += width
        legend_y = bar_y + bar_h + 16
        row_h = max(label_size * 1.4, (gy + gh - legend_y) / max(1, len(series)))
        for index, point in enumerate(series):
            text = f"{point['label']}  {_format_value(point['value'])}"
            objects.append(_text(text, gx, legend_y + index * row_h, gw, row_h, label_size, palette["text"], fonts["body"], "chart", f"{object_id}-legend-{index}", group_id, align="left", weight="normal", kind="body"))
        return objects
    row_h = gh / max(1, len(series))
    label_w = min(gw * 0.34, 220.0)
    value_w = min(gw * 0.16, 88.0)
    bar_max = max(24.0, gw - label_w - value_w - 16)
    peak = max(abs(point["value"]) for point in series) or 1.0
    for index, point in enumerate(series):
        top = gy + index * row_h
        text_h = min(row_h - 6, label_size * 1.3)
        text_y = top + max(0.0, (row_h - text_h) / 2)
        objects.append(_text(point["label"], gx, text_y, label_w, text_h, label_size, palette["text"], fonts["body"], "chart", f"{object_id}-label-{index}", group_id, align="left", weight="normal", kind="body"))
        bar_h = min(22.0, max(10.0, row_h * 0.38))
        bar_y = top + max(0.0, (row_h - bar_h) / 2)
        bar_w = max(8.0, bar_max * abs(point["value"]) / peak)
        objects.append(_rect(gx + label_w + 8, bar_y, bar_w, bar_h, palette["accent"], "chart", f"{object_id}-bar-{index}", group_id, radius=4))
        objects.append(_text(_format_value(point["value"]), gx + label_w + bar_max + 12, text_y, value_w, text_h, label_size, palette["text"], fonts["body"], "chart", f"{object_id}-value-{index}", group_id, align="left", weight="bold", kind="body"))
    return objects


def _table_objects(
    item: dict[str, Any],
    gx: float,
    gy: float,
    gw: float,
    gh: float,
    palette: dict[str, str],
    fonts: dict[str, str],
    group_id: str,
    object_id: str,
    fmt: str,
) -> list[dict[str, Any]]:
    columns, rows = table_data(item.get("columns"), item.get("rows"))
    if not rows:
        return []
    objects: list[dict[str, Any]] = []
    header = any(columns)
    line_count = len(rows) + (1 if header else 0)
    row_h = gh / max(1, line_count)
    col_w = gw / max(1, len(columns) or len(rows[0]))
    size = 22 if fmt == "presentation" else 18
    lines = ([columns] if header else []) + rows
    for row_index, row in enumerate(lines):
        top = gy + row_index * row_h
        fill = palette["accent"] if header and row_index == 0 else palette["bg"]
        text_color = palette["bg"] if header and row_index == 0 and abs(_luma(palette["accent"]) - _luma(palette["bg"])) >= 70 else palette["text"]
        if header and row_index == 0 and text_color == palette["text"]:
            fill = palette["secondary"]
            text_color = palette["bg"] if abs(_luma(palette["secondary"]) - _luma(palette["bg"])) >= 70 else palette["text"]
        objects.append(_rect(gx, top, gw, row_h, fill, "table", f"{object_id}-row-{row_index}", group_id, opacity=0.18 if not (header and row_index == 0) else 1, radius=0))
        for col_index, cell in enumerate(row):
            if not str(cell).strip():
                continue
            objects.append(_text(
                str(cell),
                gx + col_index * col_w + 10,
                top + max(4.0, (row_h - size * 1.2) / 2),
                max(24.0, col_w - 16),
                max(size * 1.2, row_h - 8),
                size,
                text_color,
                fonts["display"] if header and row_index == 0 else fonts["body"],
                "table",
                f"{object_id}-cell-{row_index}-{col_index}",
                group_id,
                align="left",
                weight="bold" if header and row_index == 0 else "normal",
                kind="body",
            ))
    return objects


def slide_objects(meta: dict[str, Any], slide: dict[str, Any], index: int, total: int) -> list[dict[str, Any]]:
    fmt = str(meta.get("format") or "carousel")
    width, height = canvas_size(fmt)
    palette = palette_of(meta.get("palette"))
    fonts = fonts_of(meta.get("fonts"))
    objects: list[dict[str, Any]] = [
        _rect(0, 0, width, height, palette["bg"], "bg", "bg", "bg", selectable=False)
    ]
    pad = 0
    gap = 12 if fmt == "presentation" else 10
    grid_px = float(_grid_of(fmt)["px"])
    for group in slide.get("groups") or []:
        group_id = f"s{index}-{group['id']}"
        gx, gy, gw, gh = _px(group["box"], width, height)
        items = list(group.get("items") or [])
        media_only = items and all(item["kind"] in _MEDIA_KINDS for item in items)
        inset = 0.0 if media_only else min(float(pad), max(0.0, (gw - 40.0) / 2), max(0.0, (gh - 28.0) / 2))
        cursor = gy + inset
        inner_x = gx + inset
        inner_w = gw if media_only else max(24.0, min(gw - inset * 2, width - inner_x))
        limit = gy + gh - inset
        for offset, item in enumerate(items):
            object_id = f"{group_id}-{offset}-{item['kind']}"
            if item["kind"] in _MEDIA_KINDS and item.get("src"):
                src = str(item.get("src") or "")
                illustration = item.get("kind") == "illustration"
                if illustration:
                    src = cutout_background(src) or src
                objects.append(_image(
                    src, gx, gy, gw, gh, object_id, group_id,
                    angle=float(item.get("angle") or 0),
                    fit="contain" if illustration else "cover",
                    rounded=bool(item.get("rounded")) and not illustration,
                ))
                continue
            if item["kind"] == "chart":
                objects.extend(_chart_objects(item, gx, gy, gw, gh, palette, fonts, group_id, object_id, fmt))
                continue
            if item["kind"] == "table":
                objects.extend(_table_objects(item, gx, gy, gw, gh, palette, fonts, group_id, object_id, fmt))
                continue
            if item["kind"] in _TEXT_KINDS and not str(item.get("text") or "").strip():
                continue
            if item["kind"] == "shape":
                fill = compose_shape_fill(item, palette)
                if media_only or all(entry.get("kind") == "shape" for entry in items):
                    objects.append(_rect(gx, gy, gw, gh, fill, "accent", object_id, group_id))
                else:
                    objects.append(_rect(inner_x, cursor, min(inner_w, 160), 8, fill, "accent", object_id, group_id))
                    cursor += 18
                continue
            if item["kind"] == "card":
                title_floor = _min_type("heading", fmt)
                title_size = _fit_size(item["text"], max(title_floor, item["size"] - 2), inner_w, gh * 0.42, title_floor, "heading")
                title_h = _text_height(item["text"], title_size, inner_w, "heading")
                objects.append(_text(item["text"], _snap_px(inner_x, grid_px), _snap_px(cursor, grid_px), inner_w, title_h, title_size, palette["text"], fonts["display"], "heading", f"{object_id}-title", group_id, align=item["align"], weight="bold", kind="heading"))
                cursor += title_h + gap
                if item["about"]:
                    about_floor = _min_type("body", fmt)
                    about_size = min(36 if fmt == "presentation" else 32, max(about_floor, int(item.get("size") or 28) - 10))
                    body_size = _fit_size(item["about"], about_size, inner_w, max(40.0, limit - cursor), about_floor, "body")
                    body_h = _text_height(item["about"], body_size, inner_w, "body")
                    objects.append(_text(item["about"], _snap_px(inner_x, grid_px), _snap_px(cursor, grid_px), inner_w, body_h, body_size, palette["text"], fonts["body"], "body", f"{object_id}-body", group_id, align=item["align"], weight="normal", kind="body"))
                    cursor += body_h + gap
                continue
            remain = max(16.0, limit - cursor)
            code = item["kind"] == "code"
            text_w = max(24.0, inner_w)
            floor = _min_type("body" if code else str(item.get("kind") or "body"), fmt)
            wanted = max(floor, int(item["size"] or floor), (_SIZE.get(fmt) or _SIZE["carousel"])["body"] if code else floor)
            size = _fit_size(item["text"], wanted, text_w, remain, floor, "body" if code else str(item.get("kind") or "body"))
            text_h = _text_height(item["text"], size, text_w, "body" if code else str(item.get("kind") or "body"))
            block_h = text_h
            if cursor + block_h > limit and size > floor:
                size = _fit_size(item["text"], size, text_w, max(16.0, limit - cursor), floor, "body" if code else str(item.get("kind") or "body"))
                text_h = _text_height(item["text"], size, text_w, "body" if code else str(item.get("kind") or "body"))
                block_h = text_h
            if code:
                objects.append(_text(item["text"], _snap_px(inner_x, grid_px), _snap_px(cursor, grid_px), text_w, text_h, size, palette["text"], "JetBrains Mono", "code", object_id, group_id, align="left", weight="normal", kind="code"))
                cursor += block_h + gap
                continue
            font = fonts["display"] if item.get("font") == "display" or item.get("kind") in {"heading", "metric", "quote"} else fonts["body"]
            weight = "bold" if item.get("kind") in {"heading", "metric", "cta", "quote"} else "normal"
            if item.get("kind") == "mark":
                font = fonts["body"]
                weight = "normal"
            objects.append(_text(item["text"], _snap_px(inner_x, grid_px), _snap_px(cursor, grid_px), inner_w, text_h, size, _color_for(item, palette), font, item["kind"], object_id, group_id, align=item["align"], weight=weight, kind=str(item.get("kind") or "body")))
            cursor += block_h + gap
    footer_id = f"s{index}-footer"
    if meta.get("showNumbers"):
        page_size = 28 if fmt == "presentation" else 24
        objects.append(_text(f"{index + 1:02} / {total:02}", width - 196, 28, 148, 36, page_size, palette["secondary"], fonts["body"], "page", f"{footer_id}-page", footer_id, align="right", weight="normal"))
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


def text_hits_photos(objects: list[dict[str, Any]]) -> bool:
    images = [obj for obj in objects if obj.get("type") == "image"]
    texts = [obj for obj in objects if obj.get("type") == "textbox" and obj.get("infinityLayerRole") not in _LOCKED_ROLES]
    return any(_text_overlap(text, image) for text in texts for image in images)


def _same_column(left: dict[str, Any], right: dict[str, Any]) -> bool:
    overlap = min(float(left["left"]) + float(left["width"]), float(right["left"]) + float(right["width"])) - max(float(left["left"]), float(right["left"]))
    if overlap <= 0:
        return False
    narrower = min(float(left["width"]), float(right["width"]))
    return overlap >= narrower * 0.4


def pull_copy_under_heading(objects: list[dict[str, Any]], gap: float) -> list[dict[str, Any]]:
    headings = [obj for obj in objects if obj.get("type") == "textbox" and obj.get("infinityLayerRole") == "heading"]
    copies = [
        obj for obj in objects
        if obj.get("type") == "textbox" and obj.get("infinityLayerRole") in {"body", "list", "quote", "cta", "code"}
    ]
    images = [obj for obj in objects if obj.get("type") == "image"]
    for copy in copies:
        partners = [
            heading for heading in headings
            if _same_column(heading, copy) and float(copy["top"]) >= float(heading["top"])
        ]
        if not partners:
            continue
        heading = max(partners, key=lambda item: float(item["top"]) + float(item["height"]))
        target = float(heading["top"]) + float(heading["height"]) + gap
        if float(copy["top"]) <= target + 4:
            continue
        probe = {**copy, "top": target}
        if any(_text_overlap(probe, image) for image in images):
            continue
        copy["top"] = target
    return objects


def separate_text(objects: list[dict[str, Any]], height: int) -> list[dict[str, Any]]:
    texts = [
        obj for obj in objects
        if obj.get("type") == "textbox" and obj.get("infinityLayerRole") not in _LOCKED_ROLES
    ]
    if not texts:
        return objects
    for _ in range(4):
        texts.sort(key=lambda obj: (float(obj.get("top") or 0), float(obj.get("left") or 0)))
        moved = False
        for index, current in enumerate(texts):
            for previous in texts[:index]:
                if not _text_overlap(previous, current):
                    continue
                current["top"] = float(previous["top"]) + float(previous["height"]) + 16
                moved = True
        if not moved:
            break
    overflow = max(float(obj["top"]) + float(obj["height"]) for obj in texts) - (height - 16)
    if overflow > 0:
        top = min(float(obj["top"]) for obj in texts)
        shift = min(overflow, max(0.0, top - 16))
        for obj in texts:
            obj["top"] = float(obj["top"]) - shift
        texts.sort(key=lambda obj: (float(obj.get("top") or 0), float(obj.get("left") or 0)))
        for index, current in enumerate(texts):
            for previous in texts[:index]:
                if not _text_overlap(previous, current):
                    continue
                current["top"] = min(height - float(current["height"]) - 16, float(previous["top"]) + float(previous["height"]) + 16)
    return objects


def _read_image_bytes(src: str) -> bytes:
    if src.startswith("data:image") and "," in src:
        return base64.b64decode(src.split(",", 1)[1])
    if src.startswith("http://") or src.startswith("https://"):
        response = requests.get(src, timeout=8)
        response.raise_for_status()
        return response.content
    return b""


def _open_image(src: str) -> Image.Image | None:
    try:
        raw = _read_image_bytes(src)
        if not raw:
            return None
        image = Image.open(io.BytesIO(raw))
        image.load()
        return image
    except Exception:
        return None


@lru_cache(maxsize=64)
def _load_image(src: str) -> Image.Image | None:
    image = _open_image(src)
    if image is None:
        return None
    if image.mode == "RGBA":
        canvas = Image.new("RGB", image.size, (255, 255, 255))
        canvas.paste(image, mask=image.split()[-1])
        return canvas
    return image.convert("RGB")


def _edges_already_cut(alpha: np.ndarray) -> bool:
    if alpha.size == 0:
        return False
    parts = [alpha[0], alpha[-1]]
    if alpha.shape[0] > 2:
        parts.extend((alpha[1:-1, 0], alpha[1:-1, -1]))
    border = np.concatenate(parts)
    return float((border < 16).mean()) >= 0.55


def _grow_border(similar: np.ndarray) -> np.ndarray:
    marked = np.zeros(similar.shape, dtype=bool)
    marked[0, :] = similar[0, :]
    marked[-1, :] = similar[-1, :]
    marked[:, 0] = similar[:, 0]
    marked[:, -1] = similar[:, -1]
    while True:
        up = np.zeros_like(marked)
        down = np.zeros_like(marked)
        left = np.zeros_like(marked)
        right = np.zeros_like(marked)
        up[1:, :] = marked[:-1, :]
        down[:-1, :] = marked[1:, :]
        left[:, 1:] = marked[:, :-1]
        right[:, :-1] = marked[:, 1:]
        nxt = similar & (marked | up | down | left | right)
        if np.array_equal(nxt, marked):
            return marked
        marked = nxt


def _border_mask(similar: np.ndarray) -> np.ndarray:
    height, width = similar.shape
    longest = max(height, width)
    if longest <= 640:
        return _grow_border(similar)
    scale = 640 / longest
    small_w = max(8, int(width * scale))
    small_h = max(8, int(height * scale))
    small = np.array(Image.fromarray((similar.astype(np.uint8) * 255)).resize((small_w, small_h), Image.Resampling.NEAREST)) > 127
    marked_small = _grow_border(small)
    marked = np.array(Image.fromarray((marked_small.astype(np.uint8) * 255)).resize((width, height), Image.Resampling.NEAREST)) > 127
    return marked & similar


def _eat_fringe(marked: np.ndarray, dist: np.ndarray, limit: float) -> np.ndarray:
    current = marked.copy()
    near = dist <= limit
    for _ in range(2):
        grown = current.copy()
        grown[1:, :] |= current[:-1, :]
        grown[:-1, :] |= current[1:, :]
        grown[:, 1:] |= current[:, :-1]
        grown[:, :-1] |= current[:, 1:]
        current = current | (grown & near)
    return current


def _crop_alpha(arr: np.ndarray) -> np.ndarray:
    alpha = arr[:, :, 3]
    rows = np.where(alpha.max(axis=1) > 0)[0]
    cols = np.where(alpha.max(axis=0) > 0)[0]
    if rows.size == 0 or cols.size == 0:
        return arr
    pad = 4
    y0 = max(0, int(rows[0]) - pad)
    y1 = min(arr.shape[0], int(rows[-1]) + 1 + pad)
    x0 = max(0, int(cols[0]) - pad)
    x1 = min(arr.shape[1], int(cols[-1]) + 1 + pad)
    return arr[y0:y1, x0:x1]


@lru_cache(maxsize=64)
def cutout_background(src: str) -> str:
    """Remove a flat background from a picture and return a PNG data URL."""
    image = _open_image(src)
    if image is None:
        return src
    rgba = image.convert("RGBA")
    arr = np.array(rgba)
    if arr.size == 0:
        return src
    alpha = arr[:, :, 3]
    if _edges_already_cut(alpha):
        return src if src.startswith("data:image/png") else _png_data_url(rgba)

    rgb = arr[:, :, :3].astype(np.float32)
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]], axis=0)
    bg = np.median(border, axis=0)
    dist = np.sqrt(((rgb - bg) ** 2).sum(axis=2))
    bg_luma = 0.2126 * float(bg[0]) + 0.7152 * float(bg[1]) + 0.0722 * float(bg[2])
    limit = 52.0 if bg_luma >= 230 else 40.0
    similar = dist <= limit
    marked = _eat_fringe(_border_mask(similar), dist, limit + 14.0)
    leftover = int((~marked).sum())
    removed = float(marked.mean())
    if leftover < 24 or removed < 0.06 or removed > 0.985:
        return src

    punched = arr.copy()
    next_alpha = alpha.copy()
    next_alpha[marked] = 0
    punched[:, :, 3] = next_alpha
    return _png_data_url(Image.fromarray(_crop_alpha(punched), mode="RGBA"))


def _png_data_url(image: Image.Image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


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


def image_too_dark(src: str, limit: float = 38.0) -> bool:
    image = _load_image(src)
    if image is None:
        return False
    sample = image.resize((32, 32))
    raw = sample.tobytes()
    if len(raw) < 3:
        return False
    total = 0.0
    count = 0
    step = 3 if sample.mode == "RGB" else 4
    for index in range(0, len(raw), step):
        total += 0.2126 * raw[index] + 0.7152 * raw[index + 1] + 0.0722 * raw[index + 2]
        count += 1
    return bool(count) and (total / count) < limit


def contrast_text_on_photos(objects: list[dict[str, Any]]) -> list[dict[str, Any]]:
    images = [obj for obj in objects if obj.get("type") == "image" and obj.get("src")]
    if not images:
        return objects
    for obj in objects:
        if obj.get("type") != "textbox" or obj.get("infinityLayerRole") in _LOCKED_ROLES:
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
    slides = [without_extra_copy(without_page_marks(normalize_slide(slide, index, fmt))) for index, slide in enumerate(slides)]
    slides = [apply_photo_corners(slide) for slide in slides]
    fabric_slides = []
    for index, slide in enumerate(slides):
        objects = [_clamp_object(obj, width, height) for obj in slide_objects(meta, slide, index, len(slides))]
        objects = pull_copy_under_heading(objects, 20.0 if fmt == "presentation" else 16.0)
        objects = [_clamp_object(obj, width, height) for obj in objects]
        if fmt in _TIGHT_FORMATS:
            objects = separate_text(objects, height)
            objects = [_clamp_object(obj, width, height) for obj in objects]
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
        max(size * 2, _text_height(text, size, width - 144, "body")),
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


def _hex(value: object, fallback: str) -> str:
    return hex_color(value, fallback)


def normalize_brand_kit(raw: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    name = str(raw.get("name") or "").strip()[:80]
    colors_in = raw.get("colors") if isinstance(raw.get("colors"), dict) else {}
    fonts_in = raw.get("fonts") if isinstance(raw.get("fonts"), dict) else {}
    bg = _hex(colors_in.get("bg"), "#F4F6FB")
    text = _hex(colors_in.get("text"), "#0B1220")
    accent = _hex(colors_in.get("accent"), "#2F5BFF")
    surface = "transparent"
    display = font_name(fonts_in.get("display") or "Manrope", "Manrope")
    body = font_name(fonts_in.get("body") or display, display)
    return {
        "name": name or "Brand",
        "colors": {
            "bg": bg,
            "text": text,
            "accent": accent,
            "surface": surface,
            "secondary": text,
        },
        "fonts": {"display": display, "body": body},
    }


def apply_brand_kit(content: dict[str, Any], brand_kit: dict[str, Any]) -> dict[str, Any]:
    kit = normalize_brand_kit(brand_kit)
    if kit is None:
        return content
    data = dict(content)
    meta = dict(data.get("meta") or {})
    colors = kit["colors"]
    fonts = kit["fonts"]
    meta["palette"] = {
        "bg": colors["bg"],
        "text": colors["text"],
        "secondary": colors.get("secondary") or colors["text"],
        "accent": colors["accent"],
        "surface": colors["surface"],
    }
    meta["fonts"] = fonts
    meta["fontUrls"] = {
        "display": config.google_font_url(fonts["display"]),
        "body": config.google_font_url(fonts["body"]),
    }
    meta.pop("brand", None)
    meta.pop("showBrand", None)
    meta["brandKit"] = {
        "name": kit["name"],
        "colors": {
            "bg": colors["bg"],
            "text": colors["text"],
            "accent": colors["accent"],
            "surface": colors["surface"],
        },
        "fonts": fonts,
    }
    data["meta"] = meta
    return data


def apply_and_build_fabric(
    content: dict[str, Any], brand_kit: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    updated = apply_brand_kit(content, brand_kit)
    meta = updated.get("meta") if isinstance(updated.get("meta"), dict) else {}
    fmt = str(meta.get("format") or "carousel")
    if fmt == "text":
        return updated, build_post_fabric(meta, updated)
    if fmt == "ad":
        url = ""
        for slide in updated.get("slides") or []:
            if isinstance(slide, dict) and str(slide.get("imageUrl") or "").strip():
                url = str(slide.get("imageUrl")).strip()
                break
        return updated, build_ad_fabric(meta, url)
    slides = [
        normalize_slide(slide, index, fmt)
        for index, slide in enumerate(updated.get("slides") or [])
        if isinstance(slide, dict)
    ]
    fabric = build_fabric(meta, slides)
    return updated, fabric

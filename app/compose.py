"""Turn planned groups into editable Fabric layers."""
from __future__ import annotations

import base64
import io
import random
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
_COPY_GROUP_IDS = {"copy", "heading", "paragraph", "list"}
_LIST_LINE = re.compile(r"^(?:[-*•–—]|\d+[.)])\s+")
_CODE_LINE = re.compile(r"^(?:\$ |>>> |cargo |rustc |rustup |npm |pnpm |pip |python |git |curl )", re.I)
_FENCE = re.compile(r"```(?:\w+)?\n?(.*?)```", re.S)
_SIZE = {
    "presentation": {"heading": 112, "body": 36, "list": 36, "kicker": 28, "metric": 96, "quote": 56, "code": 28, "mark": 24},
    "carousel": {"heading": 72, "body": 32, "list": 32, "kicker": 24, "metric": 80, "quote": 44, "code": 24, "mark": 24},
    "reel": {"heading": 76, "body": 32, "list": 32, "kicker": 24, "metric": 80, "quote": 48, "code": 24, "mark": 24},
}
_MINOR_KINDS = {"kicker", "caption", "label"}
_WORD = re.compile(r"[^\W\d_]+", re.U)
_PRESENTATION_MIN = {"heading": 84, "quote": 44, "metric": 64, "card": 32, "body": 32, "list": 32, "code": 24, "cta": 36, "mark": 22}
_CAROUSEL_MIN = {"heading": 56, "quote": 36, "metric": 52, "body": 28, "list": 28, "card": 28, "cta": 28, "code": 22, "mark": 22}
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
_TEXT_LAYOUT_KINDS = {"heading", "body", "list", "quote", "cta", "card", "caption", "label", "kicker", "code", "mark"}
_MIN_TEXT_BOX = {
    "presentation": {"heading": (0.42, 0.26), "body": (0.36, 0.16), "list": (0.46, 0.28), "quote": (0.40, 0.18), "cta": (0.36, 0.14), "card": (0.36, 0.20)},
    "carousel": {"heading": (0.70, 0.16), "body": (0.70, 0.14), "list": (0.72, 0.22), "quote": (0.70, 0.16), "cta": (0.70, 0.12), "card": (0.70, 0.18)},
}
_GRID = {
    "presentation": {"margin": 0.06, "step": 0.01, "gap": 0.016, "px": 8},
    "carousel": {"margin": 0.08, "step": 0.01, "gap": 0.014, "px": 8},
}
_LAST_PALETTE_BG = ""
_PALETTES = (
    {"mood": "minimal", "bg": "#F0EEE9", "text": "#351E28", "secondary": "#83807B", "accent": "#32575D"},
    {"mood": "minimal", "bg": "#D7D6CE", "text": "#351E28", "secondary": "#646049", "accent": "#123955"},
    {"mood": "minimal", "bg": "#F3ECE0", "text": "#40312F", "secondary": "#83807B", "accent": "#884332"},
    {"mood": "minimal", "bg": "#DFD1BB", "text": "#351E28", "secondary": "#755139", "accent": "#123955"},
    {"mood": "minimal", "bg": "#B2AC88", "text": "#40312F", "secondary": "#646049", "accent": "#9A2B2E"},
    {"mood": "minimal", "bg": "#83807B", "text": "#F0EEE9", "secondary": "#DFD1BB", "accent": "#351E28"},
    {"mood": "minimal", "bg": "#1A1A1A", "text": "#F0EEE9", "secondary": "#83807B", "accent": "#AEB8A0"},
    {"mood": "minimal", "bg": "#123955", "text": "#F0EEE9", "secondary": "#ADBED3", "accent": "#FF5C34"},
    {"mood": "minimal", "bg": "#302C4D", "text": "#F0EEE9", "secondary": "#C5AEB1", "accent": "#D7EFFF"},
    {"mood": "minimal", "bg": "#35463D", "text": "#F0EEE9", "secondary": "#B2AC88", "accent": "#DACD65"},
    {"mood": "pastel", "bg": "#D7EFFF", "text": "#351E28", "secondary": "#123955", "accent": "#FF5C34"},
    {"mood": "pastel", "bg": "#AEB8A0", "text": "#351E28", "secondary": "#35463D", "accent": "#32575D"},
    {"mood": "pastel", "bg": "#ADBED3", "text": "#351E28", "secondary": "#123955", "accent": "#9E2C6A"},
    {"mood": "pastel", "bg": "#87D7BE", "text": "#351E28", "secondary": "#35463D", "accent": "#32575D"},
    {"mood": "pastel", "bg": "#B98391", "text": "#351E28", "secondary": "#40312F", "accent": "#123955"},
    {"mood": "pastel", "bg": "#C5AEB1", "text": "#351E28", "secondary": "#6F3C56", "accent": "#123955"},
    {"mood": "pastel", "bg": "#BA797D", "text": "#351E28", "secondary": "#40312F", "accent": "#123955"},
    {"mood": "pastel", "bg": "#7FBB9E", "text": "#351E28", "secondary": "#35463D", "accent": "#884332"},
    {"mood": "pastel", "bg": "#BFA387", "text": "#351E28", "secondary": "#755139", "accent": "#123955"},
    {"mood": "pastel", "bg": "#D29380", "text": "#351E28", "secondary": "#884332", "accent": "#123955"},
    {"mood": "vivid", "bg": "#FF5C34", "text": "#351E28", "secondary": "#884332", "accent": "#F0EEE9"},
    {"mood": "vivid", "bg": "#E9F056", "text": "#351E28", "secondary": "#646049", "accent": "#FF5C34"},
    {"mood": "vivid", "bg": "#DACD65", "text": "#351E28", "secondary": "#646049", "accent": "#123955"},
    {"mood": "vivid", "bg": "#EC935E", "text": "#351E28", "secondary": "#884332", "accent": "#123955"},
    {"mood": "vivid", "bg": "#5C97CB", "text": "#351E28", "secondary": "#123955", "accent": "#E9F056"},
    {"mood": "vivid", "bg": "#4F84C4", "text": "#F0EEE9", "secondary": "#D7EFFF", "accent": "#E9F056"},
    {"mood": "vivid", "bg": "#DC7178", "text": "#351E28", "secondary": "#884332", "accent": "#F0EEE9"},
    {"mood": "vivid", "bg": "#C0428A", "text": "#F0EEE9", "secondary": "#D7EFFF", "accent": "#E9F056"},
    {"mood": "vivid", "bg": "#9E2C6A", "text": "#F0EEE9", "secondary": "#B98391", "accent": "#DACD65"},
    {"mood": "vivid", "bg": "#CDB127", "text": "#351E28", "secondary": "#755139", "accent": "#32575D"},
    {"mood": "dark", "bg": "#351E28", "text": "#F0EEE9", "secondary": "#AEB8A0", "accent": "#FF5C34"},
    {"mood": "dark", "bg": "#32575D", "text": "#F0EEE9", "secondary": "#D7EFFF", "accent": "#E9F056"},
    {"mood": "dark", "bg": "#00666C", "text": "#F0EEE9", "secondary": "#7FBB9E", "accent": "#DACD65"},
    {"mood": "dark", "bg": "#60373D", "text": "#F3ECE0", "secondary": "#B98391", "accent": "#E9F056"},
    {"mood": "dark", "bg": "#9A2B2E", "text": "#F0EEE9", "secondary": "#DC7178", "accent": "#E9F056"},
    {"mood": "dark", "bg": "#596D69", "text": "#F0EEE9", "secondary": "#7FBB9E", "accent": "#E9F056"},
    {"mood": "dark", "bg": "#6F3C56", "text": "#F0EEE9", "secondary": "#C5AEB1", "accent": "#E9F056"},
    {"mood": "dark", "bg": "#40312F", "text": "#F3ECE0", "secondary": "#BFA387", "accent": "#FF5C34"},
    {"mood": "dark", "bg": "#884332", "text": "#F0EEE9", "secondary": "#D29380", "accent": "#DACD65"},
    {"mood": "dark", "bg": "#755139", "text": "#F0EEE9", "secondary": "#BFA387", "accent": "#D7EFFF"},
    {"mood": "editorial", "bg": "#646049", "text": "#F0EEE9", "secondary": "#B2AC88", "accent": "#E9F056"},
    {"mood": "editorial", "bg": "#A19436", "text": "#351E28", "secondary": "#646049", "accent": "#123955"},
    {"mood": "editorial", "bg": "#C65D52", "text": "#F0EEE9", "secondary": "#EC935E", "accent": "#DACD65"},
    {"mood": "editorial", "bg": "#B0C965", "text": "#351E28", "secondary": "#35463D", "accent": "#123955"},
    {"mood": "editorial", "bg": "#739072", "text": "#F0EEE9", "secondary": "#DFD1BB", "accent": "#351E28"},
    {"mood": "editorial", "bg": "#C37C54", "text": "#351E28", "secondary": "#40312F", "accent": "#F0EEE9"},
    {"mood": "editorial", "bg": "#926AA6", "text": "#F0EEE9", "secondary": "#C5AEB1", "accent": "#E9F056"},
    {"mood": "editorial", "bg": "#96BAE0", "text": "#351E28", "secondary": "#123955", "accent": "#9E2C6A"},
    {"mood": "editorial", "bg": "#FAE199", "text": "#351E28", "secondary": "#755139", "accent": "#32575D"},
    {"mood": "editorial", "bg": "#AFAF5E", "text": "#351E28", "secondary": "#646049", "accent": "#123955"},
)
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


def _rgb(color: str) -> tuple[int, int, int]:
    raw = color.lstrip("#")
    return int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)


def _chroma(color: str) -> int:
    red, green, blue = _rgb(color)
    return max(red, green, blue) - min(red, green, blue)


def _color_dist(left: str, right: str) -> float:
    a = _rgb(left)
    b = _rgb(right)
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5


def is_generic_palette(palette: dict[str, str]) -> bool:
    bg = str(palette.get("bg") or "").upper()
    if bg == "#F0EEE9":
        return False
    if not _HEX.match(bg):
        return True
    if _color_dist(bg, "#FFFFFF") < 16:
        return True
    if _luma(bg) >= 220 and _chroma(bg) <= 14:
        return True
    return _color_dist(bg, "#F4F1EA") < 18 and _chroma(bg) <= 14


def _mood_of(style: str) -> str:
    blob = str(style or "").casefold()
    if any(word in blob for word in ("пастел", "pastel")):
        return "pastel"
    if any(word in blob for word in ("ярк", "vivid", "bright", "neon", "неон")):
        return "vivid"
    if any(word in blob for word in ("минимал", "minimal")):
        return "minimal"
    if any(word in blob for word in ("тёмн", "темн", "dark", "night", "ночн")):
        return "dark"
    if any(word in blob for word in ("editorial", "журнал", "редакц")):
        return "editorial"
    return ""


def _mood_from_palette(palette: dict[str, str]) -> str:
    bg = str(palette.get("bg") or "")
    if not _HEX.match(bg):
        return ""
    luma = _luma(bg)
    chroma = _chroma(bg)
    if luma < 70:
        return "dark"
    if chroma >= 80 and luma >= 90:
        return "vivid"
    if luma >= 180 and chroma >= 12:
        return "pastel"
    if luma >= 150:
        return "minimal"
    return "editorial"


def pick_palette(topic: str = "", style: str = "", *, mood: str = "") -> dict[str, str]:
    global _LAST_PALETTE_BG
    chosen_mood = mood or _mood_of(style)
    pool = [item for item in _PALETTES if item["mood"] == chosen_mood] if chosen_mood else [item for item in _PALETTES if not is_generic_palette(item)]
    if not pool:
        pool = list(_PALETTES)
    choices = [item for item in pool if item["bg"] != _LAST_PALETTE_BG] or pool
    chosen = random.choice(choices)
    _LAST_PALETTE_BG = str(chosen["bg"])
    del topic
    return palette_of(chosen)


def unique_palette(raw: object, *, topic: str = "", style: str = "") -> dict[str, str]:
    palette = palette_of(raw)
    mood = _mood_of(style) or _mood_from_palette(palette)
    return pick_palette(topic, style, mood=mood)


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
    if kind not in _TEXT_KINDS | _MEDIA_KINDS | {"card", "shape"}:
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
    if kind in _TEXT_KINDS and not item["text"]:
        return None
    if kind == "body" and looks_like_list(item["text"]):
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


def _is_media(group: dict[str, Any]) -> bool:
    items = group.get("items") or []
    return bool(items) and all(item.get("kind") in _MEDIA_KINDS for item in items)


def _clone_groups(slide: dict[str, Any]) -> list[dict[str, Any]]:
    return [{**group, "box": dict(group["box"]), "items": [dict(item) for item in group.get("items") or []]} for group in slide.get("groups") or []]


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
    cleaned = {**slide, "groups": _drop_minor_items(_clone_groups(slide), heading, about)}
    return without_page_marks(cleaned)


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
        packed["about"] = next((item["text"] for group in groups for item in group.get("items") or [] if item.get("kind") in {"body", "quote", "list"}), "")
    return packed


def _micro_text_group(group: dict[str, Any]) -> bool:
    items = [item for item in group.get("items") or [] if isinstance(item, dict)]
    if not items or any(item.get("kind") in _MEDIA_KINDS or item.get("kind") == "shape" for item in items):
        return False
    box = group.get("box") if isinstance(group.get("box"), dict) else {}
    if float(box.get("h") or 1) > 0.12:
        return False
    texts = [str(item.get("text") or "").strip() for item in items if str(item.get("text") or "").strip()]
    if not texts:
        return False
    if any(item.get("kind") == "heading" and len(str(item.get("text") or "")) > 28 for item in items):
        return False
    return all(str(item.get("kind") or "") in _TEXT_LAYOUT_KINDS for item in items)


def salvage_micro_copy(slide: dict[str, Any], fmt: str) -> dict[str, Any]:
    groups = _clone_groups(slide)
    micros = [group for group in groups if _micro_text_group(group)]
    if len(micros) < 3:
        return slide
    texts: list[str] = []
    for group in micros:
        box = group.get("box") if isinstance(group.get("box"), dict) else {}
        for item in group.get("items") or []:
            text = str(item.get("text") or "").strip()
            if not text or is_page_mark(text, box, str(item.get("kind") or "")):
                continue
            texts.append(text)
    if len(texts) < 3:
        return slide
    micro_ids = {id(group) for group in micros}
    kept = [group for group in groups if id(group) not in micro_ids]
    about = "\n".join(text if _LIST_LINE.match(text) else f"• {text}" for text in texts[:7])
    item = _item({"kind": "list", "text": about, "size": 36 if fmt == "presentation" else 32}, fmt)
    if not item:
        return slide
    box = {"x": 0.08, "y": 0.36, "w": 0.84, "h": 0.52} if fmt == "presentation" else {"x": 0.08, "y": 0.42, "w": 0.84, "h": 0.46}
    kept.append({"id": "list", "box": box, "items": [item]})
    return {**slide, "about": item["text"], "groups": kept}


def _fold_copy(text: object) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip().casefold()


def dedupe_slide_copy(slide: dict[str, Any]) -> dict[str, Any]:
    seen: set[str] = set()
    heading_kept = False
    groups = []
    for group in _clone_groups(slide):
        items = []
        for item in group.get("items") or []:
            kind = str(item.get("kind") or "")
            text = _fold_copy(item.get("text"))
            if kind == "heading":
                if heading_kept:
                    continue
                heading_kept = True
            elif kind in {"body", "list", "quote", "cta", "card"} and text:
                if text in seen:
                    continue
                seen.add(text)
            items.append(item)
        if items or _is_media(group):
            groups.append({**group, "items": items})
    return {**slide, "groups": groups}


def _media_boxes(slide: dict[str, Any]) -> list[dict[str, float]]:
    boxes = []
    for group in slide.get("groups") or []:
        if _is_media(group):
            boxes.append(box_of(group.get("box"), (0.08, 0.16, 0.84, 0.68)))
    return boxes


def _overlap_ratio(left: dict[str, float], right: dict[str, float]) -> float:
    width = min(left["x"] + left["w"], right["x"] + right["w"]) - max(left["x"], right["x"])
    height = min(left["y"] + left["h"], right["y"] + right["h"]) - max(left["y"], right["y"])
    if width <= 0 or height <= 0:
        return 0.0
    area = max(0.0001, left["w"] * left["h"])
    return (width * height) / area


def clamp_media_boxes(slide: dict[str, Any]) -> dict[str, Any]:
    margin = 0.04
    groups = _clone_groups(slide)
    for group in groups:
        if not _is_media(group):
            continue
        box = box_of(group.get("box"), (0.08, 0.16, 0.84, 0.68))
        width = min(box["w"], 1.0 - margin * 2)
        height = min(box["h"], 1.0 - margin * 2)
        x = min(max(margin, box["x"]), 1.0 - margin - width)
        y = min(max(margin, box["y"]), 1.0 - margin - height)
        group["box"] = {"x": x, "y": y, "w": width, "h": height}
    return {**slide, "groups": groups}


def _clear_text_box(text: dict[str, float], media: dict[str, float], fmt: str) -> dict[str, float]:
    gap = 0.02
    bands = [
        {"x": 0.06, "y": 0.04, "w": 0.88, "h": max(0.0, media["y"] - 0.04 - gap)},
        {"x": 0.06, "y": media["y"] + media["h"] + gap, "w": 0.88, "h": max(0.0, 0.96 - (media["y"] + media["h"] + gap))},
        {"x": 0.04, "y": 0.08, "w": max(0.0, media["x"] - 0.04 - gap), "h": 0.84},
        {"x": media["x"] + media["w"] + gap, "y": 0.08, "w": max(0.0, 0.96 - (media["x"] + media["w"] + gap)), "h": 0.84},
    ]
    ranked = sorted(bands, key=lambda band: band["w"] * band["h"], reverse=True)
    if fmt == "carousel":
        vertical = [band for band in bands[:2] if band["h"] >= 0.14 and band["w"] >= 0.40]
        if vertical:
            ranked = sorted(vertical, key=lambda band: band["h"], reverse=True) + ranked
    for band in ranked:
        if band["w"] < 0.32 or band["h"] < 0.12:
            continue
        width = min(max(text["w"], 0.36), band["w"])
        height = min(max(text["h"], 0.14), band["h"])
        x = min(max(band["x"], text["x"]), band["x"] + band["w"] - width)
        y = band["y"] if fmt == "carousel" else min(max(band["y"], text["y"]), band["y"] + band["h"] - height)
        return box_of({"x": x, "y": y, "w": width, "h": height}, (x, y, width, height))
    return text


def separate_copy_from_media(slide: dict[str, Any], fmt: str) -> dict[str, Any]:
    groups = _clone_groups(slide)
    media = _media_boxes({"groups": groups})
    if not media:
        return slide
    for group in groups:
        if _is_media(group):
            continue
        if not any(str(item.get("kind") or "") in _TEXT_LAYOUT_KINDS for item in group.get("items") or []):
            continue
        box = box_of(group.get("box"), (0.08, 0.16, 0.84, 0.68))
        for photo in media:
            if _overlap_ratio(box, photo) < 0.02:
                continue
            box = _clear_text_box(box, photo, fmt)
        group["box"] = box
    return {**slide, "groups": groups}


def expand_text_boxes(slide: dict[str, Any], fmt: str) -> dict[str, Any]:
    mins = _MIN_TEXT_BOX.get(fmt) or _MIN_TEXT_BOX["carousel"]
    groups = _clone_groups(slide)
    media = _media_boxes(slide)
    for group in groups:
        kinds = [str(item.get("kind") or "") for item in group.get("items") or []]
        kind = next((name for name in ("heading", "list", "body", "quote", "cta", "card") if name in kinds), "")
        if not kind:
            continue
        min_w, min_h = mins.get(kind, (0.34, 0.14))
        if media and fmt == "carousel":
            min_w = min(min_w, 0.40)
        box = dict(group.get("box") or {})
        width = float(box.get("w") or 0)
        height = float(box.get("h") or 0)
        x = float(box.get("x") or 0)
        y = float(box.get("y") or 0)
        if width < min_w:
            width = min_w
            if x + width > 0.98:
                x = max(0.02, 0.98 - width)
        if height < min_h:
            height = min_h
            if y + height > 0.96:
                y = max(0.04, 0.96 - height)
        grown = box_of({"x": x, "y": y, "w": width, "h": height}, (x, y, width, height))
        if any(_overlap_ratio(grown, photo) >= 0.02 for photo in media):
            group["box"] = box_of(box, (x, y, max(width, 0.32), max(height, 0.12)))
            continue
        group["box"] = grown
    return {**slide, "groups": groups}


def _grid_of(fmt: str) -> dict[str, float]:
    return _GRID.get(fmt) or _GRID["carousel"]


def _snap_frac(value: float, step: float) -> float:
    return round(value / step) * step


def _snap_px(value: float, step: float) -> float:
    return round(value / step) * step


def _group_text_height(group: dict[str, Any], fmt: str) -> float:
    width, canvas_h = canvas_size(fmt)
    box = box_of(group.get("box"), (0.08, 0.16, 0.84, 0.68))
    inner_w = max(24.0, box["w"] * width)
    sizes = _SIZE.get(fmt) or _SIZE["carousel"]
    total = 0.0
    for item in group.get("items") or []:
        kind = str(item.get("kind") or "body")
        text = str(item.get("text") or "")
        if kind not in _TEXT_LAYOUT_KINDS or not text:
            continue
        size = max(_min_type(kind, fmt), int(item.get("size") or sizes.get(kind, sizes["body"])))
        total += _text_height(text, size, inner_w, kind) + 8.0
    return total / float(canvas_h) if canvas_h else box["h"]


def _x_overlap_boxes(left: dict[str, float], right: dict[str, float]) -> bool:
    return not (left["x"] + left["w"] <= right["x"] or right["x"] + right["w"] <= left["x"])


def stack_copy_groups(slide: dict[str, Any], fmt: str) -> dict[str, Any]:
    groups = _clone_groups(slide)
    gap = float(_grid_of(fmt)["gap"])
    text_groups = [
        group
        for group in groups
        if not _is_media(group) and any(str(item.get("kind") or "") in _TEXT_LAYOUT_KINDS for item in group.get("items") or [])
    ]
    text_groups.sort(key=lambda group: (float(group["box"]["y"]), float(group["box"]["x"])))
    placed: list[dict[str, float]] = []
    for group in text_groups:
        box = box_of(group.get("box"), (0.08, 0.16, 0.84, 0.68))
        kinds = [str(item.get("kind") or "") for item in group.get("items") or []]
        floor = 0.12 if "heading" in kinds else 0.10 if any(kind in {"body", "list", "quote", "code"} for kind in kinds) else 0.08
        need_h = max(_group_text_height(group, fmt), floor)
        box["h"] = min(0.90, need_h)
        for previous in placed:
            if not _x_overlap_boxes(box, previous):
                continue
            box["y"] = previous["y"] + previous["h"] + gap
        if box["y"] + box["h"] > 0.96:
            box["y"] = max(0.04, 0.96 - box["h"])
        group["box"] = box_of(box, (box["x"], box["y"], box["w"], box["h"]))
        placed.append(group["box"])
    return {**slide, "groups": groups}


def align_copy_grid(slide: dict[str, Any], fmt: str) -> dict[str, Any]:
    grid = _grid_of(fmt)
    margin = float(grid["margin"])
    step = float(grid["step"])
    groups = _clone_groups(slide)
    photos = photo_boxes(slide)
    text_groups = [
        group
        for group in groups
        if not _is_media(group) and any(str(item.get("kind") or "") in _TEXT_LAYOUT_KINDS for item in group.get("items") or [])
    ]
    columns: list[list[dict[str, Any]]] = []
    for group in sorted(text_groups, key=lambda item: float(item["box"]["x"])):
        placed = False
        for column in columns:
            if abs(float(group["box"]["x"]) - float(column[0]["box"]["x"])) <= 0.12:
                column.append(group)
                placed = True
                break
        if not placed:
            columns.append([group])
    for column in columns:
        left = min(float(group["box"]["x"]) for group in column)
        left = max(margin, _snap_frac(left, step))
        right = max(float(group["box"]["x"]) + float(group["box"]["w"]) for group in column)
        for photo in photos:
            if photo["x"] >= left + 0.08:
                right = min(right, photo["x"] - 0.02)
        width = max(0.28, min(1.0 - margin - left, right - left))
        for group in column:
            box = dict(group["box"])
            box["x"] = left
            box["w"] = width
            box["y"] = max(margin * 0.6, _snap_frac(float(box["y"]), step))
            if box["x"] + box["w"] > 1.0 - margin:
                box["w"] = max(0.28, 1.0 - margin - box["x"])
            group["box"] = box_of(box, (box["x"], box["y"], box["w"], box["h"]))
    return {**slide, "groups": groups}


def photo_boxes(slide: dict[str, Any]) -> list[dict[str, float]]:
    boxes = []
    for group in slide.get("groups") or []:
        items = group.get("items") or []
        if items and all(item.get("kind") == "image" for item in items):
            boxes.append(box_of(group.get("box"), (0.08, 0.16, 0.84, 0.68)))
    return boxes


def copy_overlaps_media(slide: dict[str, Any]) -> bool:
    photos = photo_boxes(slide)
    if not photos:
        return False
    for group in slide.get("groups") or []:
        if _is_media(group):
            continue
        if not any(str(item.get("kind") or "") in _TEXT_LAYOUT_KINDS for item in group.get("items") or []):
            continue
        box = box_of(group.get("box"), (0.08, 0.16, 0.84, 0.68))
        if any(_overlap_ratio(box, photo) >= 0.02 for photo in photos):
            return True
    return False


def photo_should_round(box: dict[str, float], photo_count: int) -> bool:
    area = float(box.get("w") or 0) * float(box.get("h") or 0)
    if photo_count >= 2 or area <= 0.42:
        return True
    if float(box.get("w") or 0) >= 0.78 and float(box.get("h") or 0) >= 0.55:
        return False
    return float(box.get("x") or 0) > 0.05 or float(box.get("y") or 0) > 0.06


def apply_photo_corners(slide: dict[str, Any]) -> dict[str, Any]:
    groups = _clone_groups(slide)
    photo_count = sum(1 for group in groups if any(item.get("kind") == "image" for item in group.get("items") or []))
    for group in groups:
        box = box_of(group.get("box"), (0.08, 0.16, 0.84, 0.68))
        for item in group.get("items") or []:
            if item.get("kind") != "image":
                continue
            if "rounded" in item:
                item["rounded"] = bool(item.get("rounded"))
                continue
            item["rounded"] = photo_should_round(box, photo_count)
    return {**slide, "groups": groups}


def stabilize_slide(slide: dict[str, Any], fmt: str) -> dict[str, Any]:
    current = without_page_marks(slide)
    current = salvage_micro_copy(current, fmt)
    current = dedupe_slide_copy(current)
    current = clamp_media_boxes(current)
    current = separate_copy_from_media(current, fmt)
    current = expand_text_boxes(current, fmt)
    current = separate_copy_from_media(current, fmt)
    current = stack_copy_groups(current, fmt)
    current = separate_copy_from_media(current, fmt)
    current = align_copy_grid(current, fmt)
    current = stack_copy_groups(current, fmt)
    current = separate_copy_from_media(current, fmt)
    current = clamp_media_boxes(current)
    current = apply_photo_corners(current)
    return without_page_marks(current)


def _text_box(fmt: str) -> dict[str, float]:
    if fmt == "presentation":
        return {"x": 0.06, "y": 0.14, "w": 0.44, "h": 0.72}
    return {"x": 0.08, "y": 0.56, "w": 0.84, "h": 0.32}


def ensure_slide_copy(slide: dict[str, Any], fmt: str) -> dict[str, Any]:
    groups = _clone_groups(slide)
    heading = str(slide.get("heading") or "").strip()
    about = str(slide.get("about") or "").strip()
    has_heading = any(item.get("kind") == "heading" and str(item.get("text") or "").strip() for group in groups for item in group.get("items") or [])
    has_thought = any(item.get("kind") in {"body", "list", "quote", "card"} and str(item.get("text") or item.get("about") or "").strip() for group in groups for item in group.get("items") or [])
    target = next((group for group in groups if group.get("id") in _COPY_GROUP_IDS or not _is_media(group)), None)
    if heading and not has_heading:
        item = _item({"kind": "heading", "text": heading, "size": 112 if fmt == "presentation" else 72}, fmt)
        if item:
            if target:
                target["items"].insert(0, item)
            else:
                groups.append({"id": "heading", "box": _text_box(fmt), "items": [item]})
                target = groups[-1]
    if about and not has_thought:
        kind = "list" if looks_like_list(about) else "body"
        item = _item({"kind": kind, "text": about, "size": 36 if fmt == "presentation" else 32}, fmt)
        if item:
            if target:
                target["items"].append(item)
            else:
                groups.append({"id": "paragraph" if kind == "body" else "list", "box": _text_box(fmt), "items": [item]})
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
    factor = 1.08 if kind in {"heading", "metric", "quote", "cta"} else 1.16
    return lines * size * factor + 8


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
    leading = 1.06 if kind in {"heading", "metric", "quote", "cta"} else 1.14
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
    if item["kind"] == "code":
        return "#F0EEE9" if _luma(palette["bg"]) >= 140 else palette["text"]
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
        items = [item for item in group.get("items") or [] if not (fmt in _TIGHT_FORMATS and item.get("kind") in _MINOR_KINDS)]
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
            code_pad = 16.0 if code else 0.0
            text_w = max(24.0, inner_w - code_pad * 2)
            floor = _min_type("code" if code else str(item.get("kind") or "body"), fmt)
            wanted = max(floor, int(item["size"] or floor))
            if code:
                wanted = min(wanted, 32)
            size = _fit_size(item["text"], wanted, text_w, max(16.0, remain - code_pad * 2), floor, str(item.get("kind") or "body"))
            text_h = _text_height(item["text"], size, text_w, str(item.get("kind") or "body"))
            block_h = text_h + code_pad * 2
            if cursor + block_h > limit and size > floor:
                size = _fit_size(item["text"], size, text_w, max(16.0, limit - cursor - code_pad * 2), floor, str(item.get("kind") or "body"))
                text_h = _text_height(item["text"], size, text_w, str(item.get("kind") or "body"))
                block_h = text_h + code_pad * 2
            if code:
                fill = "#1A1A1A" if _luma(palette["bg"]) >= 140 else "#F0EEE9"
                code_h = max(block_h, limit - cursor)
                objects.append(_rect(inner_x, cursor, inner_w, code_h, fill, "code", f"{object_id}-block", group_id, radius=18))
                objects.append(_text(item["text"], inner_x + code_pad, cursor + code_pad, text_w, min(text_h, max(16.0, code_h - code_pad * 2)), size, "#F0EEE9" if fill == "#1A1A1A" else "#1A1A1A", "JetBrains Mono", "code", object_id, group_id, align="left", weight="normal", kind="code"))
                cursor += code_h + gap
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
    texts = [obj for obj in objects if obj.get("type") == "textbox" and obj.get("infinityLayerRole") != "page"]
    return any(_text_overlap(text, image) for text in texts for image in images)


def lift_text_off_photos(objects: list[dict[str, Any]], width: int, height: int) -> list[dict[str, Any]]:
    images = [obj for obj in objects if obj.get("type") == "image"]
    if not images:
        return objects
    for obj in objects:
        if obj.get("type") != "textbox" or obj.get("infinityLayerRole") == "page":
            continue
        for image in images:
            if not _text_overlap(obj, image):
                continue
            image_top = float(image.get("top") or 0)
            image_bottom = image_top + float(image.get("height") or 0)
            text_h = float(obj.get("height") or 0)
            below = image_bottom + 16
            above = image_top - text_h - 16
            if below + text_h <= height - 16:
                obj["top"] = below
            elif above >= 16:
                obj["top"] = above
            else:
                image_left = float(image.get("left") or 0)
                image_right = image_left + float(image.get("width") or 0)
                text_w = float(obj.get("width") or 0)
                if image_right + 16 + text_w <= width - 16:
                    obj["left"] = image_right + 16
                elif image_left - 16 - text_w >= 16:
                    obj["left"] = image_left - 16 - text_w
    return objects


def align_text_columns(objects: list[dict[str, Any]], width: int, fmt: str) -> list[dict[str, Any]]:
    grid = _grid_of(fmt)
    step = float(grid["px"])
    margin = float(grid["margin"]) * width
    texts = [
        obj for obj in objects
        if obj.get("type") == "textbox" and obj.get("infinityLayerRole") not in {"page", "code"}
    ]
    columns: list[list[dict[str, Any]]] = []
    for obj in sorted(texts, key=lambda item: float(item.get("left") or 0)):
        placed = False
        for column in columns:
            if abs(float(obj.get("left") or 0) - float(column[0].get("left") or 0)) <= width * 0.12:
                column.append(obj)
                placed = True
                break
        if not placed:
            columns.append([obj])
    images = [obj for obj in objects if obj.get("type") == "image"]
    for column in columns:
        left = _snap_px(max(margin, min(float(obj.get("left") or 0) for obj in column)), step)
        right = max(float(obj.get("left") or 0) + float(obj.get("width") or 0) for obj in column)
        for image in images:
            image_left = float(image.get("left") or 0)
            if image_left >= left + 24:
                right = min(right, image_left - 16)
        box_w = max(120.0, min(width - margin - left, right - left))
        for obj in column:
            obj["left"] = left
            obj["width"] = box_w
            obj["top"] = _snap_px(float(obj.get("top") or 0), step)
    return objects


def tighten_text_stack(objects: list[dict[str, Any]], height: int, fmt: str) -> list[dict[str, Any]]:
    gap = 16.0 if fmt == "presentation" else 12.0
    texts = [
        obj for obj in objects
        if obj.get("type") == "textbox" and obj.get("infinityLayerRole") not in {"page", "mark"}
    ]
    images = [obj for obj in objects if obj.get("type") == "image"]
    texts.sort(key=lambda obj: (float(obj.get("top") or 0), float(obj.get("left") or 0)))
    for index, current in enumerate(texts):
        previous = None
        for candidate in reversed(texts[:index]):
            if _text_overlap(
                {"left": candidate["left"], "top": 0, "width": candidate["width"], "height": 1},
                {"left": current["left"], "top": 0, "width": current["width"], "height": 1},
            ):
                previous = candidate
                break
        if previous is None:
            continue
        target = float(previous["top"]) + float(previous["height"]) + gap
        if float(current["top"]) <= target + 4:
            continue
        moved = dict(current)
        moved["top"] = target
        if any(_text_overlap(moved, image) for image in images):
            continue
        if target + float(current["height"]) > height - 16:
            continue
        current["top"] = target
    return objects


def separate_text(objects: list[dict[str, Any]], height: int) -> list[dict[str, Any]]:
    texts = [
        obj for obj in objects
        if obj.get("type") == "textbox" and obj.get("infinityLayerRole") != "page"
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
    slides = [without_page_marks(normalize_slide(slide, index, fmt)) for index, slide in enumerate(slides)]
    if fmt in _TIGHT_FORMATS:
        slides = [stabilize_slide(slide, fmt) for slide in slides]
        slides = [drop_noise_slide(slide) for slide in slides]
        slides = [ensure_slide_copy(slide, fmt) for slide in slides]
        slides = [stabilize_slide(slide, fmt) for slide in slides]
        slides = [without_page_marks(slide) for slide in slides]
    fabric_slides = []
    for index, slide in enumerate(slides):
        objects = [_clamp_object(obj, width, height) for obj in slide_objects(meta, slide, index, len(slides))]
        if fmt in _TIGHT_FORMATS:
            objects = separate_text(objects, height)
            objects = lift_text_off_photos(objects, width, height)
            objects = [_clamp_object(obj, width, height) for obj in objects]
            objects = separate_text(objects, height)
            objects = lift_text_off_photos(objects, width, height)
            objects = align_text_columns(objects, width, fmt)
            objects = tighten_text_stack(objects, height, fmt)
            objects = lift_text_off_photos(objects, width, height)
            objects = align_text_columns(objects, width, fmt)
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


def _mark_text(heading: str, style: str) -> str:
    words = [word for word in _WORD.findall(heading) if len(word) > 2][:3]
    short = " ".join(words) or heading.strip()[:24]
    if style == "arrow":
        return f"→ {short}"[:40]
    if style == "paren":
        return f"({short})"[:40]
    if style == "bracket":
        return f"[{short}]"[:40]
    return f"// {short}"[:40]


def _free_mark_box(slide: dict[str, Any]) -> dict[str, float] | None:
    pockets = (
        {"x": 0.06, "y": 0.05, "w": 0.42, "h": 0.08},
        {"x": 0.52, "y": 0.05, "w": 0.42, "h": 0.08},
        {"x": 0.06, "y": 0.88, "w": 0.42, "h": 0.08},
        {"x": 0.52, "y": 0.88, "w": 0.42, "h": 0.08},
    )
    occupied = [box_of(group.get("box"), (0.08, 0.16, 0.84, 0.68)) for group in slide.get("groups") or []]
    for pocket in pockets:
        if all(_overlap_ratio(pocket, box) < 0.08 and _overlap_ratio(box, pocket) < 0.08 for box in occupied):
            return pocket
    return None


def add_carousel_marks(slides: list[dict[str, Any]], fmt: str) -> list[dict[str, Any]]:
    if fmt != "carousel":
        return slides
    styles = ("arrow", "paren", "bracket", "slash")
    out = []
    for index, slide in enumerate(slides):
        current = normalize_slide(slide, index, fmt)
        if any(item.get("kind") == "mark" for group in current.get("groups") or [] for item in group.get("items") or []):
            out.append(current)
            continue
        box = _free_mark_box(current)
        heading = str(current.get("heading") or "").strip()
        if not box or not heading:
            out.append(current)
            continue
        item = _item({"kind": "mark", "text": _mark_text(heading, styles[index % 4]), "size": 24}, fmt)
        if not item:
            out.append(current)
            continue
        groups = list(current.get("groups") or [])
        groups.append({"id": "mark", "box": box, "items": [item]})
        current["groups"] = groups
        out.append(normalize_slide(current, index, fmt))
    return out


def humanize_slides(slides: list[dict[str, Any]], fmt: str) -> list[dict[str, Any]]:
    out = []
    for index, slide in enumerate(slides):
        current = normalize_slide(slide, index, fmt)
        current["groups"] = [_humanize_group(group, index) for group in current.get("groups") or []]
        out.append(current)
    return out


def _humanize_group(group: dict[str, Any], index: int) -> dict[str, Any]:
    box = dict(group.get("box") or {})
    media = all(item.get("kind") in {"image", "illustration"} for item in group.get("items") or []) and bool(group.get("items"))
    items = []
    for offset, item in enumerate(group.get("items") or []):
        next_item = dict(item)
        if next_item.get("kind") in {"image", "illustration"}:
            angle = float(next_item.get("angle") or 0)
            if abs(angle) < 0.2:
                angle = ((index + offset) % 5) - 2
            next_item["angle"] = max(-4.0, min(4.0, angle))
        items.append(next_item)
    if media and len(items) > 0 and float(box.get("w") or 1) < 0.98:
        box["x"] = min(0.92, max(0.0, float(box.get("x") or 0) + (0.008 if index % 2 else -0.006)))
        box["y"] = min(0.92, max(0.0, float(box.get("y") or 0) + (0.006 if index % 3 else -0.004)))
    return {**group, "box": box, "items": items}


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

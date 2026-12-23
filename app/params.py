"""Extract design parameters from a natural-language brief."""
from __future__ import annotations

import re
from typing import Any

import intent

_SLIDES = re.compile(
    r"(?:на\s+)?(\d{1,2})\s*(?:слайд(?:а|ов)?|slides?|кадр(?:а|ов)?|страниц)",
    re.IGNORECASE,
)
_BRAND = re.compile(
    r"(?:для бренда|бренд|brand|для)\s+[@«\"]?([A-Za-zА-Яа-яЁё0-9._-]{2,40})",
    re.IGNORECASE,
)
_HANDLE = re.compile(r"@[A-Za-z0-9._]{2,32}")

_COLORS = (
    ("blue", ("син", "голуб", "blue", "navy")),
    ("red", ("красн", "алы", "red", "бордов")),
    ("green", ("зелен", "зелён", "green", "изумруд")),
    ("black", ("черн", "чёрн", "black", "темн", "тёмн")),
    ("white", ("бел", "white", "светл")),
    ("beige", ("беж", "beige", "песоч")),
    ("orange", ("оранж", "orange")),
    ("pink", ("розов", "pink")),
    ("purple", ("фиолет", "purple", "lilac", "сирен")),
    ("yellow", ("желт", "жёлт", "yellow")),
)

PALETTES = {
    "blue": {"bg": "#F3F6FB", "text": "#102033", "secondary": "#5B6E82", "accent": "#1F6FEB", "surface": "#E3EAF2"},
    "red": {"bg": "#FBF4F3", "text": "#2A1414", "secondary": "#7A5555", "accent": "#C2413A", "surface": "#F0DEDC"},
    "green": {"bg": "#F3F8F4", "text": "#122018", "secondary": "#587064", "accent": "#1B7A4E", "surface": "#DCE8E1"},
    "black": {"bg": "#121417", "text": "#F4F1EA", "secondary": "#A39B8E", "accent": "#E8B86D", "surface": "#1E2328"},
    "white": {"bg": "#F7F5F0", "text": "#171717", "secondary": "#605D57", "accent": "#D95D39", "surface": "#EAE6DE"},
    "beige": {"bg": "#F6F1E7", "text": "#1C1915", "secondary": "#6D6458", "accent": "#C4531A", "surface": "#E7DFD0"},
    "orange": {"bg": "#FBF6F0", "text": "#24180F", "secondary": "#7A624C", "accent": "#D9652B", "surface": "#F0E2D2"},
    "pink": {"bg": "#FBF4F7", "text": "#2A141C", "secondary": "#7A5A64", "accent": "#C2185B", "surface": "#F0DEE6"},
    "purple": {"bg": "#F7F3FB", "text": "#1C1424", "secondary": "#6B5C7A", "accent": "#7C3AED", "surface": "#E8DFF2"},
    "yellow": {"bg": "#FBF8EE", "text": "#241E10", "secondary": "#746848", "accent": "#C49212", "surface": "#F0E6C8"},
}

_PLATFORMS = (
    ("story", ("сторис", "stories", "tiktok", "тикток", "рилс", "reels")),
    ("square", ("квадрат", "square", "telegram", "телеграм")),
    ("wide", ("linkedin", "широкий", "16:9", "презентац")),
    ("pin", ("instagram", "инстаграм", "карусел", "pin")),
)


def extract(text: str) -> dict[str, Any]:
    raw = text or ""
    low = raw.casefold()
    found: dict[str, Any] = {
        "format": intent.guess_format(raw, "auto"),
        "slides_count": None,
        "color": None,
        "palette": None,
        "brand": None,
        "platform": None,
        "canvas": None,
        "tone": None,
    }
    slides = _SLIDES.search(raw)
    if slides:
        found["slides_count"] = max(1, min(20, int(slides.group(1))))
    for name, markers in _COLORS:
        if any(marker in low for marker in markers):
            found["color"] = name
            found["palette"] = dict(PALETTES[name])
            break
    handle = _HANDLE.search(raw)
    if handle:
        found["brand"] = handle.group(0)
    else:
        brand = _BRAND.search(raw)
        if brand and brand.group(1).casefold() not in {"бренда", "бренд", "brand"}:
            found["brand"] = brand.group(1)
    for canvas, markers in _PLATFORMS:
        if any(marker in low for marker in markers):
            found["canvas"] = canvas
            found["platform"] = canvas
            break
    if any(word in low for word in ("креатив", "creative", "дерзк", "ярк")):
        found["tone"] = "creative"
    elif any(word in low for word in ("строг", "минимал", "editorial", "редакц")):
        found["tone"] = "editorial"
    return found


def merge(payload: dict[str, Any], extracted: dict[str, Any]) -> dict[str, Any]:
    next_payload = dict(payload)
    text_format = extracted.get("format")
    requested = str(payload.get("format") or "auto").strip().lower()
    if requested in {"", "auto"} and text_format:
        next_payload["format"] = text_format
    if extracted.get("slides_count"):
        next_payload["slides_count"] = extracted["slides_count"]
    if extracted.get("brand") and not str(payload.get("brand") or "").strip():
        next_payload["brand"] = extracted["brand"]
    if extracted.get("palette"):
        next_payload["palette"] = extracted["palette"]
        next_payload["color"] = extracted.get("color")
    if extracted.get("canvas") and not payload.get("canvas_format"):
        next_payload["canvas_format"] = extracted["canvas"]
    if extracted.get("tone"):
        next_payload["tone"] = extracted["tone"]
    answers = list(payload.get("answers") or [])
    if extracted.get("slides_count"):
        answers.append(f"slides_count={extracted['slides_count']}")
    if extracted.get("brand"):
        answers.append(f"brand={extracted['brand']}")
    next_payload["answers"] = answers
    next_payload["extracted"] = extracted
    return next_payload

"""Extract design parameters from a natural-language brief."""
from __future__ import annotations

import re
from typing import Any

import intent
import palettes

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
            found["palette"] = palettes.pick(name)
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

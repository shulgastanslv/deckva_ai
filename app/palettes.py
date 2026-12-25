"""Bright designer palettes for decks. Color lives in the field, type, and accent."""
from __future__ import annotations

import random
from typing import Any

# Bright fields only. No burgundy, green, navy, or other dark grounds.
PALETTES: tuple[dict[str, Any], ...] = (
    {"id": "cool-blue-persimmon", "name": "Cool Blue Persimmon", "tags": ("blue", "orange", "white"), "bg": "#D7EFFF", "text": "#1A1614", "secondary": "#3D4E62", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "cool-blue-cherry", "name": "Cool Blue Cherry", "tags": ("blue", "red", "pink"), "bg": "#D7EFFF", "text": "#1A1214", "secondary": "#3A3040", "accent": "#FF2D55", "surface": "#FFFFFF"},
    {"id": "glacier-cobalt", "name": "Glacier Cobalt", "tags": ("blue", "white"), "bg": "#F4FAFF", "text": "#121212", "secondary": "#34506A", "accent": "#1F4BFF", "surface": "#FFFFFF"},
    {"id": "cobalt-field", "name": "Cobalt Field", "tags": ("blue",), "bg": "#1F4BFF", "text": "#F7FBFF", "secondary": "#D7EFFF", "accent": "#E9F056", "surface": "#FFFFFF"},
    {"id": "sky-saffron", "name": "Sky Saffron", "tags": ("blue", "yellow"), "bg": "#D7EFFF", "text": "#1A1608", "secondary": "#3A4638", "accent": "#FFB000", "surface": "#FFFFFF"},
    {"id": "lilac-ink", "name": "Lilac Ink", "tags": ("purple", "pink"), "bg": "#C9B6FF", "text": "#1C1430", "secondary": "#3A3058", "accent": "#4A22C8", "surface": "#FFFFFF"},
    {"id": "violet-wasabi", "name": "Violet Wasabi", "tags": ("purple", "yellow"), "bg": "#5B2BFF", "text": "#F7F4FF", "secondary": "#DDD4FF", "accent": "#E9F056", "surface": "#FFFFFF"},
    {"id": "persimmon-field", "name": "Persimmon Field", "tags": ("orange", "red"), "bg": "#FF5C34", "text": "#1A0C08", "secondary": "#3A1810", "accent": "#FFF4EE", "surface": "#FFFFFF"},
    {"id": "persimmon-cream", "name": "Persimmon Cream", "tags": ("orange",), "bg": "#FF5C34", "text": "#FFF4EE", "secondary": "#FFE0D4", "accent": "#FFE14A", "surface": "#FFFFFF"},
    {"id": "persimmon-wasabi", "name": "Persimmon Wasabi", "tags": ("orange", "yellow"), "bg": "#FF6A28", "text": "#1A1008", "secondary": "#3A2010", "accent": "#FFF4C8", "surface": "#FFFFFF"},
    {"id": "heat-cream", "name": "Heat Cream", "tags": ("orange", "red"), "bg": "#FF4A22", "text": "#FFF6F0", "secondary": "#FFD2C4", "accent": "#FFE14A", "surface": "#FFFFFF"},
    {"id": "cherry-cool", "name": "Cherry Cool", "tags": ("red", "blue"), "bg": "#FF2D55", "text": "#FFF4F6", "secondary": "#FFD0D8", "accent": "#D7EFFF", "surface": "#FFFFFF"},
    {"id": "cherry-cream", "name": "Cherry Cream", "tags": ("red",), "bg": "#FF2D55", "text": "#FFF4F6", "secondary": "#FFD0D8", "accent": "#FFF4E8", "surface": "#FFFFFF"},
    {"id": "wasabi-ink", "name": "Wasabi Ink", "tags": ("yellow",), "bg": "#E9F056", "text": "#1A1C10", "secondary": "#3A3E18", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "wasabi-cobalt", "name": "Wasabi Cobalt", "tags": ("yellow", "blue"), "bg": "#E9F056", "text": "#121212", "secondary": "#2A2A28", "accent": "#1F4BFF", "surface": "#FFFFFF"},
    {"id": "wasabi-persimmon", "name": "Wasabi Persimmon", "tags": ("yellow", "orange"), "bg": "#E9F056", "text": "#1C1408", "secondary": "#3A3010", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "saffron-ink", "name": "Saffron Ink", "tags": ("yellow", "orange"), "bg": "#FFB000", "text": "#1A1204", "secondary": "#3A2A08", "accent": "#FFF4E8", "surface": "#FFFFFF"},
    {"id": "chartreuse-cobalt", "name": "Chartreuse Cobalt", "tags": ("yellow", "blue"), "bg": "#D6F23A", "text": "#141408", "secondary": "#2A2A18", "accent": "#1F4BFF", "surface": "#FFFFFF"},
    {"id": "hotpink-cream", "name": "Hot Pink Cream", "tags": ("pink",), "bg": "#FF4FA3", "text": "#FFF4F8", "secondary": "#FFD0E4", "accent": "#FFE14A", "surface": "#FFFFFF"},
    {"id": "candy-cobalt", "name": "Candy Cobalt", "tags": ("pink", "blue"), "bg": "#FF8EC8", "text": "#1A1020", "secondary": "#3A2848", "accent": "#1F4BFF", "surface": "#FFFFFF"},
    {"id": "fuchsia-wasabi", "name": "Fuchsia Wasabi", "tags": ("pink", "yellow"), "bg": "#FF2E93", "text": "#FFF4F8", "secondary": "#FFD0E4", "accent": "#E9F056", "surface": "#FFFFFF"},
    {"id": "blush-persimmon", "name": "Blush Persimmon", "tags": ("pink", "orange"), "bg": "#FFB3C7", "text": "#2A1018", "secondary": "#5A3040", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "swiss-white", "name": "Swiss White", "tags": ("white",), "bg": "#FFFFFF", "text": "#111111", "secondary": "#3A3A3A", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "gallery-cobalt", "name": "Gallery Cobalt", "tags": ("white", "blue"), "bg": "#FAFBFF", "text": "#111111", "secondary": "#3A4654", "accent": "#1F4BFF", "surface": "#FFFFFF"},
    {"id": "sand-persimmon", "name": "Sand Persimmon", "tags": ("beige", "orange"), "bg": "#F0D7B0", "text": "#1C140C", "secondary": "#5A4030", "accent": "#FF5C34", "surface": "#FFFFFF"},
)


def _rgb(value: str) -> tuple[int, int, int]:
    raw = value.lstrip("#")
    return int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)


def _luma(value: str) -> float:
    r, g, b = _rgb(value)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _hex(value: str) -> str:
    return value.upper()


def _hue_chroma(value: str) -> tuple[float, int]:
    red, green, blue = _rgb(value)
    high, low = max(red, green, blue), min(red, green, blue)
    chroma = high - low
    if chroma == 0:
        return 0.0, 0
    if high == red:
        hue = (60 * ((green - blue) / chroma) + 360) % 360
    elif high == green:
        hue = 60 * ((blue - red) / chroma) + 120
    else:
        hue = 60 * ((red - green) / chroma) + 240
    return hue, chroma


def banned(value: str) -> bool:
    if not isinstance(value, str) or not value.startswith("#") or len(value) != 7:
        return True
    hue, chroma = _hue_chroma(value)
    luma = _luma(value)
    if chroma < 12:
        return False
    if 80 <= hue <= 165 and chroma >= 28:
        return True
    if luma < 80 and 12 <= chroma <= 90 and (hue >= 320 or hue <= 15):
        return True
    if 210 <= hue <= 250 and luma < 55 and chroma < 140:
        return True
    return False


def allowed(item: dict[str, Any]) -> bool:
    return not banned(str(item.get("bg") or ""))


def colors(item: dict[str, Any]) -> dict[str, str]:
    bg = _hex(str(item["bg"]))
    text = _hex(str(item["text"]))
    secondary = _hex(str(item["secondary"]))
    accent = _hex(str(item["accent"]))
    if abs(_luma(text) - _luma(bg)) < 90:
        text = "#F7F4EE" if _luma(bg) < 140 else "#1A1614"
    if abs(_luma(secondary) - _luma(bg)) < 50:
        secondary = text
    if abs(_luma(accent) - _luma(bg)) < 70:
        accent = text
    return {
        "bg": bg,
        "text": text,
        "secondary": secondary,
        "accent": accent,
        "surface": "transparent",
        "id": str(item["id"]),
        "name": str(item["name"]),
    }


_BAGS: dict[str, list[dict[str, Any]]] = {}


def _distance(left: str, right: str) -> int:
    return sum(abs(a - b) for a, b in zip(_rgb(left), _rgb(right)))


def nearest(bg: str) -> dict[str, str]:
    chosen = min(PALETTES, key=lambda item: _distance(str(item["bg"]), bg if bg.startswith("#") and len(bg) == 7 else "#FFFFFF"))
    return colors(chosen)


def from_reference(raw: object) -> dict[str, str] | None:
    data = raw if isinstance(raw, dict) else {}
    keys = ("bg", "text", "secondary", "accent")
    if not all(isinstance(data.get(key), str) and str(data.get(key)).startswith("#") and len(str(data.get(key))) == 7 for key in keys):
        return None
    candidate = {
        "id": "reference",
        "name": "Reference",
        "bg": str(data["bg"]),
        "text": str(data["text"]),
        "secondary": str(data["secondary"]),
        "accent": str(data["accent"]),
    }
    if not allowed(candidate):
        return nearest(str(data["bg"]))
    return colors(candidate)


def pick(family: str | None = None) -> dict[str, str]:
    key = family or "*"
    bag = _BAGS.get(key) or []
    if not bag:
        pool = list(PALETTES)
        if family:
            matched = [item for item in PALETTES if family in item["tags"]]
            if matched:
                pool = matched
        random.shuffle(pool)
        bag = pool
    chosen = bag.pop()
    _BAGS[key] = bag
    return colors(chosen)


def catalog() -> list[dict[str, str]]:
    return [colors(item) for item in PALETTES]

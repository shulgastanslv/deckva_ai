"""Pinterest Palette 2026 and Threads 2026 colors. Color lives in the field, type, and accent."""
from __future__ import annotations

import random
from typing import Any

# Pinterest 2026: Cool Blue, Wasabi, Persimmon. Jade and Plum Noir stay out.
# Threads 2026: white, paper, ink, like-red, link-blue.
PALETTES: tuple[dict[str, Any], ...] = (
    {"id": "threads-white", "name": "Threads White", "tags": ("white",), "bg": "#FFFFFF", "text": "#000000", "secondary": "#777777", "accent": "#FF3040", "surface": "#FFFFFF"},
    {"id": "threads-paper", "name": "Threads Paper", "tags": ("white", "blue"), "bg": "#FAFAFA", "text": "#000000", "secondary": "#777777", "accent": "#0095F6", "surface": "#FFFFFF"},
    {"id": "threads-persimmon", "name": "Threads Persimmon", "tags": ("white", "orange"), "bg": "#FFFFFF", "text": "#111111", "secondary": "#6B6B6B", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "threads-ink", "name": "Threads Ink", "tags": ("black", "orange"), "bg": "#101010", "text": "#F3F5F7", "secondary": "#A3A3A3", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "threads-ink-link", "name": "Threads Ink Link", "tags": ("black", "blue"), "bg": "#181818", "text": "#F3F5F7", "secondary": "#B0B0B0", "accent": "#4DB5FF", "surface": "#FFFFFF"},
    {"id": "cool-blue-ink", "name": "Cool Blue Ink", "tags": ("blue", "white"), "bg": "#D7EFFF", "text": "#111111", "secondary": "#3E5160", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "cool-blue-black", "name": "Cool Blue Black", "tags": ("blue", "white"), "bg": "#D7EFFF", "text": "#000000", "secondary": "#3A4A56", "accent": "#101010", "surface": "#FFFFFF"},
    {"id": "cool-blue-persimmon", "name": "Cool Blue Persimmon", "tags": ("blue", "orange"), "bg": "#D7EFFF", "text": "#1A1614", "secondary": "#3D4E62", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "cool-blue-link", "name": "Cool Blue Link", "tags": ("blue",), "bg": "#D7EFFF", "text": "#101820", "secondary": "#345066", "accent": "#0066CC", "surface": "#FFFFFF"},
    {"id": "glacier-paper", "name": "Glacier Paper", "tags": ("blue", "white"), "bg": "#F4FAFF", "text": "#111111", "secondary": "#3A4654", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "wasabi-ink", "name": "Wasabi Ink", "tags": ("yellow",), "bg": "#E9F056", "text": "#1A1C10", "secondary": "#3A3E18", "accent": "#111111", "surface": "#FFFFFF"},
    {"id": "wasabi-persimmon", "name": "Wasabi Persimmon", "tags": ("yellow", "orange"), "bg": "#E9F056", "text": "#1C1408", "secondary": "#3A3010", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "wasabi-black", "name": "Wasabi Black", "tags": ("yellow", "black"), "bg": "#E9F056", "text": "#111111", "secondary": "#2C2C18", "accent": "#101010", "surface": "#FFFFFF"},
    {"id": "cool-wasabi", "name": "Cool Wasabi", "tags": ("yellow", "blue"), "bg": "#E9F056", "text": "#12140C", "secondary": "#343820", "accent": "#0B3A66", "surface": "#FFFFFF"},
    {"id": "persimmon-ink", "name": "Persimmon Ink", "tags": ("orange", "red"), "bg": "#FF5C34", "text": "#1A0C08", "secondary": "#3A1810", "accent": "#1A0C08", "surface": "#FFFFFF"},
    {"id": "persimmon-cream", "name": "Persimmon Cream", "tags": ("orange",), "bg": "#FF5C34", "text": "#FFF8F4", "secondary": "#FFE4DA", "accent": "#FFFFFF", "surface": "#FFFFFF"},
    {"id": "persimmon-cool", "name": "Persimmon Cool", "tags": ("orange", "blue"), "bg": "#FF5C34", "text": "#1A0C08", "secondary": "#3A1810", "accent": "#D7EFFF", "surface": "#FFFFFF"},
    {"id": "persimmon-wasabi", "name": "Persimmon Wasabi", "tags": ("orange", "yellow"), "bg": "#FF5C34", "text": "#1A1008", "secondary": "#3A2010", "accent": "#E9F056", "surface": "#FFFFFF"},
    {"id": "persimmon-threads", "name": "Persimmon Threads", "tags": ("orange", "black"), "bg": "#FF5C34", "text": "#FFFFFF", "secondary": "#FFE8E0", "accent": "#101010", "surface": "#FFFFFF"},
    {"id": "paper-wasabi", "name": "Paper Wasabi", "tags": ("white", "yellow"), "bg": "#FAFAFA", "text": "#111111", "secondary": "#5C5C5C", "accent": "#5C6B00", "surface": "#FFFFFF"},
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
    # Every deck stays inside the 2026 catalog, even when a reference brings its own hex.
    return nearest(str(data["bg"]))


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

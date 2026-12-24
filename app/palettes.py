"""Bright designer palettes for decks. Color lives in the field, type, and accent."""
from __future__ import annotations

import random
from typing import Any

# Pinterest Palette 2026 as full-volume fields, plus designer pairings around them.
# Cool Blue #D7EFFF, Jade #AEB8A0, Plum Noir #351E28, Wasabi #E9F056, Persimmon #FF5C34.
PALETTES: tuple[dict[str, Any], ...] = (
    {"id": "cool-blue-persimmon", "name": "Cool Blue Persimmon", "tags": ("blue", "orange", "white"), "bg": "#D7EFFF", "text": "#1A1614", "secondary": "#3D4E62", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "cool-blue-plum", "name": "Cool Blue Plum", "tags": ("blue", "purple", "white"), "bg": "#D7EFFF", "text": "#351E28", "secondary": "#4A3A48", "accent": "#351E28", "surface": "#FFFFFF"},
    {"id": "cool-blue-ink", "name": "Cool Blue Ink", "tags": ("blue", "black", "white"), "bg": "#D7EFFF", "text": "#102033", "secondary": "#34506A", "accent": "#1B4F8A", "surface": "#FFFFFF"},
    {"id": "cool-wasabi", "name": "Cool Wasabi", "tags": ("blue", "yellow", "white"), "bg": "#D7EFFF", "text": "#1A2210", "secondary": "#3A4A38", "accent": "#3D4A08", "surface": "#FFFFFF"},
    {"id": "glacier-cobalt", "name": "Glacier Cobalt", "tags": ("blue", "white"), "bg": "#F4FAFF", "text": "#0E1A33", "secondary": "#34506A", "accent": "#1F4BFF", "surface": "#FFFFFF"},
    {"id": "cobalt-field", "name": "Cobalt Field", "tags": ("blue",), "bg": "#1F4BFF", "text": "#F7FBFF", "secondary": "#D7EFFF", "accent": "#E9F056", "surface": "#FFFFFF"},
    {"id": "navy-wasabi", "name": "Navy Wasabi", "tags": ("blue", "black", "yellow"), "bg": "#0E1A33", "text": "#F4FAFF", "secondary": "#C5D4E8", "accent": "#E9F056", "surface": "#FFFFFF"},
    {"id": "sky-cherry", "name": "Sky Cherry", "tags": ("blue", "red", "pink"), "bg": "#D7EFFF", "text": "#2A1018", "secondary": "#4A3040", "accent": "#FF2D55", "surface": "#FFFFFF"},
    {"id": "ice-saffron", "name": "Ice Saffron", "tags": ("blue", "yellow"), "bg": "#D7EFFF", "text": "#1A1608", "secondary": "#3A4638", "accent": "#C47A00", "surface": "#FFFFFF"},
    {"id": "jade-plum", "name": "Jade Plum", "tags": ("green", "purple"), "bg": "#AEB8A0", "text": "#351E28", "secondary": "#3A4034", "accent": "#351E28", "surface": "#FFFFFF"},
    {"id": "jade-ink", "name": "Jade Ink", "tags": ("green",), "bg": "#AEB8A0", "text": "#1A2214", "secondary": "#343C30", "accent": "#243018", "surface": "#FFFFFF"},
    {"id": "jade-cool", "name": "Jade Cool", "tags": ("green", "blue"), "bg": "#C5D4BE", "text": "#142028", "secondary": "#3A4A44", "accent": "#1B4F8A", "surface": "#FFFFFF"},
    {"id": "mint-ink", "name": "Mint Ink", "tags": ("green",), "bg": "#B8E6C8", "text": "#102018", "secondary": "#2F5640", "accent": "#0F6A42", "surface": "#FFFFFF"},
    {"id": "forest-wasabi", "name": "Forest Wasabi", "tags": ("green", "black", "yellow"), "bg": "#1C3324", "text": "#F3F7EE", "secondary": "#C5D4B8", "accent": "#E9F056", "surface": "#FFFFFF"},
    {"id": "moss-field", "name": "Moss Field", "tags": ("green",), "bg": "#3D6B3A", "text": "#F4F7EE", "secondary": "#D5E2C8", "accent": "#E9F056", "surface": "#FFFFFF"},
    {"id": "teal-cream", "name": "Teal Cream", "tags": ("green", "blue"), "bg": "#00A894", "text": "#06201C", "secondary": "#0A3A34", "accent": "#FFF4E8", "surface": "#FFFFFF"},
    {"id": "plum-persimmon", "name": "Plum Persimmon", "tags": ("purple", "orange", "black"), "bg": "#351E28", "text": "#F7F1EA", "secondary": "#D7C4C8", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "plum-cool", "name": "Plum Cool", "tags": ("purple", "blue", "black"), "bg": "#351E28", "text": "#F4F7FA", "secondary": "#D7EFFF", "accent": "#D7EFFF", "surface": "#FFFFFF"},
    {"id": "plum-wasabi", "name": "Plum Wasabi", "tags": ("purple", "yellow", "black"), "bg": "#351E28", "text": "#F7F4E8", "secondary": "#E4DCC8", "accent": "#E9F056", "surface": "#FFFFFF"},
    {"id": "plum-jade", "name": "Plum Jade", "tags": ("purple", "green", "black"), "bg": "#2C1A22", "text": "#F3F0E8", "secondary": "#C5D0B8", "accent": "#AEB8A0", "surface": "#FFFFFF"},
    {"id": "royalberry", "name": "Royalberry", "tags": ("purple", "red", "pink"), "bg": "#4A1840", "text": "#F8F1F4", "secondary": "#E0C0D0", "accent": "#FF4FA3", "surface": "#FFFFFF"},
    {"id": "lilac-ink", "name": "Lilac Ink", "tags": ("purple", "pink"), "bg": "#C9B6FF", "text": "#1C1430", "secondary": "#3A3058", "accent": "#4A22C8", "surface": "#FFFFFF"},
    {"id": "violet-wasabi", "name": "Violet Wasabi", "tags": ("purple", "yellow"), "bg": "#5B2BFF", "text": "#F7F4FF", "secondary": "#DDD4FF", "accent": "#E9F056", "surface": "#FFFFFF"},
    {"id": "noir-persimmon", "name": "Noir Persimmon", "tags": ("black", "orange", "purple"), "bg": "#1C1418", "text": "#F7F1EA", "secondary": "#D0C0BA", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "noir-cool", "name": "Noir Cool", "tags": ("black", "blue"), "bg": "#12161C", "text": "#F2F6FA", "secondary": "#C5D4E4", "accent": "#D7EFFF", "surface": "#FFFFFF"},
    {"id": "noir-wasabi", "name": "Noir Wasabi", "tags": ("black", "yellow"), "bg": "#141610", "text": "#F4F6E8", "secondary": "#D4D8B8", "accent": "#E9F056", "surface": "#FFFFFF"},
    {"id": "ink-cherry", "name": "Ink Cherry", "tags": ("black", "red"), "bg": "#161214", "text": "#FFF4F6", "secondary": "#E8C8D0", "accent": "#FF2D55", "surface": "#FFFFFF"},
    {"id": "apricot-night", "name": "Apricot Night", "tags": ("orange", "black"), "bg": "#241814", "text": "#F8F1EA", "secondary": "#E0C8B8", "accent": "#FF7A4A", "surface": "#FFFFFF"},
    {"id": "persimmon-field", "name": "Persimmon Field", "tags": ("orange", "red"), "bg": "#FF5C34", "text": "#1A0C08", "secondary": "#3A1810", "accent": "#1A0C08", "surface": "#FFFFFF"},
    {"id": "persimmon-plum", "name": "Persimmon Plum", "tags": ("orange", "purple"), "bg": "#FF5C34", "text": "#FFF4EE", "secondary": "#FFE0D4", "accent": "#351E28", "surface": "#FFFFFF"},
    {"id": "persimmon-cool", "name": "Persimmon Cool", "tags": ("orange", "blue"), "bg": "#FF5C34", "text": "#1A1210", "secondary": "#3A2018", "accent": "#102033", "surface": "#FFFFFF"},
    {"id": "persimmon-wasabi", "name": "Persimmon Wasabi", "tags": ("orange", "yellow"), "bg": "#FF6A28", "text": "#1A1008", "secondary": "#3A2010", "accent": "#1A1408", "surface": "#FFFFFF"},
    {"id": "heat-ink", "name": "Heat Ink", "tags": ("orange", "red", "black"), "bg": "#FF4A22", "text": "#1C0C08", "secondary": "#3A1810", "accent": "#1C0C08", "surface": "#FFFFFF"},
    {"id": "cherry-cool", "name": "Cherry Cool", "tags": ("red", "blue"), "bg": "#FF2D55", "text": "#FFF4F6", "secondary": "#FFD0D8", "accent": "#D7EFFF", "surface": "#FFFFFF"},
    {"id": "cherry-cream", "name": "Cherry Cream", "tags": ("red",), "bg": "#E0183A", "text": "#FFF4F6", "secondary": "#FFD0D8", "accent": "#FFF4E8", "surface": "#FFFFFF"},
    {"id": "wasabi-ink", "name": "Wasabi Ink", "tags": ("yellow", "green"), "bg": "#E9F056", "text": "#1A1C10", "secondary": "#3A3E18", "accent": "#351E28", "surface": "#FFFFFF"},
    {"id": "wasabi-cool", "name": "Wasabi Cool", "tags": ("yellow", "blue"), "bg": "#E9F056", "text": "#122028", "secondary": "#2A3A38", "accent": "#1B4F8A", "surface": "#FFFFFF"},
    {"id": "wasabi-plum", "name": "Wasabi Plum", "tags": ("yellow", "purple"), "bg": "#E9F056", "text": "#351E28", "secondary": "#4A3040", "accent": "#351E28", "surface": "#FFFFFF"},
    {"id": "wasabi-persimmon", "name": "Wasabi Persimmon", "tags": ("yellow", "orange"), "bg": "#E9F056", "text": "#1C1408", "secondary": "#3A3010", "accent": "#C43A18", "surface": "#FFFFFF"},
    {"id": "saffron-ink", "name": "Saffron Ink", "tags": ("yellow", "orange"), "bg": "#FFB000", "text": "#1A1204", "secondary": "#3A2A08", "accent": "#1A1204", "surface": "#FFFFFF"},
    {"id": "chartreuse-cobalt", "name": "Chartreuse Cobalt", "tags": ("yellow", "blue"), "bg": "#D6F23A", "text": "#10180C", "secondary": "#2A3818", "accent": "#1F4BFF", "surface": "#FFFFFF"},
    {"id": "hotpink-ink", "name": "Hot Pink Ink", "tags": ("pink",), "bg": "#FF4FA3", "text": "#1A0C14", "secondary": "#3A1830", "accent": "#1A0C14", "surface": "#FFFFFF"},
    {"id": "candy-cobalt", "name": "Candy Cobalt", "tags": ("pink", "blue"), "bg": "#FF8EC8", "text": "#1A1020", "secondary": "#3A2848", "accent": "#1F4BFF", "surface": "#FFFFFF"},
    {"id": "fuchsia-wasabi", "name": "Fuchsia Wasabi", "tags": ("pink", "yellow"), "bg": "#FF2E93", "text": "#FFF4F8", "secondary": "#FFD0E4", "accent": "#E9F056", "surface": "#FFFFFF"},
    {"id": "blush-persimmon", "name": "Blush Persimmon", "tags": ("pink", "orange"), "bg": "#FFB3C7", "text": "#2A1018", "secondary": "#5A3040", "accent": "#C41E3A", "surface": "#FFFFFF"},
    {"id": "swiss-white", "name": "Swiss White", "tags": ("white",), "bg": "#FFFFFF", "text": "#111111", "secondary": "#3A3A3A", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "gallery-cobalt", "name": "Gallery Cobalt", "tags": ("white", "blue"), "bg": "#FAFBFF", "text": "#101820", "secondary": "#3A4654", "accent": "#1F4BFF", "surface": "#FFFFFF"},
    {"id": "sand-persimmon", "name": "Sand Persimmon", "tags": ("beige", "orange"), "bg": "#F0D7B0", "text": "#1C140C", "secondary": "#5A4030", "accent": "#C43A18", "surface": "#FFFFFF"},
    {"id": "oat-cobalt", "name": "Oat Cobalt", "tags": ("beige", "blue"), "bg": "#E8D7B8", "text": "#14202C", "secondary": "#3A4A58", "accent": "#1F4BFF", "surface": "#FFFFFF"},
    {"id": "cream-plum", "name": "Cream Plum", "tags": ("beige", "purple"), "bg": "#F3E2C8", "text": "#351E28", "secondary": "#5A4048", "accent": "#7A2040", "surface": "#FFFFFF"},
)


def _rgb(value: str) -> tuple[int, int, int]:
    raw = value.lstrip("#")
    return int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)


def _luma(value: str) -> float:
    r, g, b = _rgb(value)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _hex(value: str) -> str:
    return value.upper()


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


def pick(family: str | None = None) -> dict[str, str]:
    pool = PALETTES
    if family:
        matched = tuple(item for item in PALETTES if family in item["tags"])
        if matched:
            pool = matched
    return colors(random.choice(pool))


def pick_ad(family: str | None = None) -> dict[str, str]:
    fields = tuple(item for item in PALETTES if 28 <= _luma(str(item["bg"])) <= 210)
    pool = fields or PALETTES
    if family:
        matched = tuple(item for item in pool if family in item["tags"])
        if matched:
            pool = matched
    return colors(random.choice(pool))


def catalog() -> list[dict[str, str]]:
    return [colors(item) for item in PALETTES]

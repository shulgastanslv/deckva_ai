"""Pinterest 2026 palettes for decks. Blocks stay white; color lives in bg, type, and accent."""
from __future__ import annotations

import random
from typing import Any

# Official Pinterest Palette 2026, plus nearby editorial mixes used on pins.
PALETTES: tuple[dict[str, Any], ...] = (
    {"id": "cool-blue-ink", "name": "Cool Blue Ink", "tags": ("blue", "white"), "bg": "#D7EFFF", "text": "#102033", "secondary": "#3D5A73", "accent": "#1B4F8A", "surface": "#FFFFFF"},
    {"id": "cool-blue-persimmon", "name": "Cool Blue Persimmon", "tags": ("blue", "orange", "red"), "bg": "#D7EFFF", "text": "#1A1614", "secondary": "#4A5560", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "cool-blue-wasabi", "name": "Cool Wasabi", "tags": ("blue", "yellow", "green"), "bg": "#D7EFFF", "text": "#142018", "secondary": "#3F5A4C", "accent": "#6F7A12", "surface": "#FFFFFF"},
    {"id": "cool-blue-plum", "name": "Cool Blue Plum", "tags": ("blue", "purple", "black"), "bg": "#D7EFFF", "text": "#351E28", "secondary": "#5A4450", "accent": "#351E28", "surface": "#FFFFFF"},
    {"id": "cool-blue-jade", "name": "Cool Blue Jade", "tags": ("blue", "green"), "bg": "#E7F4FC", "text": "#1C241C", "secondary": "#4E5C52", "accent": "#5F6E52", "surface": "#FFFFFF"},
    {"id": "glacier-navy", "name": "Glacier Navy", "tags": ("blue",), "bg": "#F3F8FC", "text": "#0E1C2E", "secondary": "#4C6178", "accent": "#245B8A", "surface": "#FFFFFF"},
    {"id": "frost-coral", "name": "Frost Coral", "tags": ("blue", "orange", "pink"), "bg": "#EAF6FF", "text": "#1C1412", "secondary": "#5A4E4A", "accent": "#E24B2A", "surface": "#FFFFFF"},
    {"id": "ice-chartreuse", "name": "Ice Chartreuse", "tags": ("blue", "yellow"), "bg": "#F2FAFF", "text": "#171910", "secondary": "#55584A", "accent": "#8A9418", "surface": "#FFFFFF"},
    {"id": "arctic-ink", "name": "Arctic Ink", "tags": ("blue", "black"), "bg": "#D7EFFF", "text": "#0B1220", "secondary": "#3A4A5C", "accent": "#0B1220", "surface": "#FFFFFF"},
    {"id": "powder-moss", "name": "Powder Moss", "tags": ("blue", "green"), "bg": "#E4F1F4", "text": "#1A2218", "secondary": "#556056", "accent": "#6B7A58", "surface": "#FFFFFF"},
    {"id": "jade-ink", "name": "Jade Ink", "tags": ("green",), "bg": "#E4E8DC", "text": "#1A2218", "secondary": "#556056", "accent": "#4F5E42", "surface": "#FFFFFF"},
    {"id": "jade-persimmon", "name": "Jade Persimmon", "tags": ("green", "orange"), "bg": "#E7EBDF", "text": "#1C1814", "secondary": "#5A564C", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "jade-plum", "name": "Jade Plum", "tags": ("green", "purple"), "bg": "#E6EADF", "text": "#351E28", "secondary": "#5C4A50", "accent": "#351E28", "surface": "#FFFFFF"},
    {"id": "jade-wasabi", "name": "Jade Wasabi", "tags": ("green", "yellow"), "bg": "#E8ECDF", "text": "#171910", "secondary": "#55584A", "accent": "#7A8414", "surface": "#FFFFFF"},
    {"id": "moss-boss", "name": "Moss Boss", "tags": ("green", "black"), "bg": "#DCE3D2", "text": "#1A2416", "secondary": "#4E5A46", "accent": "#3D4F32", "surface": "#FFFFFF"},
    {"id": "sage-cream", "name": "Sage Cream", "tags": ("green", "beige", "white"), "bg": "#F3F1E8", "text": "#1C2218", "secondary": "#5C6154", "accent": "#6A7858", "surface": "#FFFFFF"},
    {"id": "olive-persimmon", "name": "Olive Persimmon", "tags": ("green", "orange"), "bg": "#F1F0E6", "text": "#1C1914", "secondary": "#5E584C", "accent": "#E24B2A", "surface": "#FFFFFF"},
    {"id": "mint-ink", "name": "Mint Ink", "tags": ("green",), "bg": "#E8F0E6", "text": "#142018", "secondary": "#4C5C50", "accent": "#2F6A48", "surface": "#FFFFFF"},
    {"id": "dill-noir", "name": "Dill Noir", "tags": ("green", "black"), "bg": "#E4E8D8", "text": "#1A1814", "secondary": "#555248", "accent": "#2A3324", "surface": "#FFFFFF"},
    {"id": "fern-cool", "name": "Fern Cool", "tags": ("green", "blue"), "bg": "#E6EEE4", "text": "#142028", "secondary": "#4A5C58", "accent": "#2A6A78", "surface": "#FFFFFF"},
    {"id": "plum-noir", "name": "Plum Noir", "tags": ("purple", "black"), "bg": "#351E28", "text": "#F7F1EA", "secondary": "#C9B8BE", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "plum-cool", "name": "Plum Cool", "tags": ("purple", "blue", "black"), "bg": "#351E28", "text": "#F4F7FA", "secondary": "#C8BCC8", "accent": "#D7EFFF", "surface": "#FFFFFF"},
    {"id": "plum-wasabi", "name": "Plum Wasabi", "tags": ("purple", "yellow", "black"), "bg": "#351E28", "text": "#F7F4E8", "secondary": "#CDBFBE", "accent": "#E9F056", "surface": "#FFFFFF"},
    {"id": "plum-jade", "name": "Plum Jade", "tags": ("purple", "green", "black"), "bg": "#2C1A22", "text": "#F3F0E8", "secondary": "#C4B8B4", "accent": "#AEB8A0", "surface": "#FFFFFF"},
    {"id": "royalberry", "name": "Royalberry", "tags": ("purple", "red", "pink"), "bg": "#3A1830", "text": "#F8F1F4", "secondary": "#D0B8C4", "accent": "#E23B4A", "surface": "#FFFFFF"},
    {"id": "burgundy-cream", "name": "Burgundy Cream", "tags": ("purple", "red", "beige"), "bg": "#F6F1EA", "text": "#351E28", "secondary": "#6A5458", "accent": "#7A3040", "surface": "#FFFFFF"},
    {"id": "wine-paper", "name": "Wine Paper", "tags": ("purple", "red"), "bg": "#F7F3F1", "text": "#2A141C", "secondary": "#6A545C", "accent": "#8A3048", "surface": "#FFFFFF"},
    {"id": "noir-persimmon", "name": "Noir Persimmon", "tags": ("black", "orange", "purple"), "bg": "#1C1418", "text": "#F7F1EA", "secondary": "#C4B4B0", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "noir-cool", "name": "Noir Cool", "tags": ("black", "blue"), "bg": "#12161C", "text": "#F2F6FA", "secondary": "#A8B4C0", "accent": "#D7EFFF", "surface": "#FFFFFF"},
    {"id": "noir-wasabi", "name": "Noir Wasabi", "tags": ("black", "yellow"), "bg": "#141610", "text": "#F4F6E8", "secondary": "#B8BCA4", "accent": "#E9F056", "surface": "#FFFFFF"},
    {"id": "persimmon-paper", "name": "Persimmon Paper", "tags": ("orange", "red"), "bg": "#F7F1EA", "text": "#1C1410", "secondary": "#6A564C", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "persimmon-plum", "name": "Persimmon Plum", "tags": ("orange", "purple"), "bg": "#F6EEE8", "text": "#351E28", "secondary": "#6A5054", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "persimmon-cool", "name": "Persimmon Cool", "tags": ("orange", "blue"), "bg": "#F4F7FA", "text": "#1A1614", "secondary": "#4E5A64", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "persimmon-jade", "name": "Persimmon Jade", "tags": ("orange", "green"), "bg": "#F5F3EA", "text": "#1C2218", "secondary": "#5A5C50", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "heat-ink", "name": "Heat Ink", "tags": ("orange", "red", "black"), "bg": "#FFF6F1", "text": "#1C1210", "secondary": "#6A4E46", "accent": "#E23B22", "surface": "#FFFFFF"},
    {"id": "apricot-night", "name": "Apricot Night", "tags": ("orange", "black"), "bg": "#241814", "text": "#F8F1EA", "secondary": "#CDB8AC", "accent": "#FF7A4A", "surface": "#FFFFFF"},
    {"id": "wasabi-ink", "name": "Wasabi Ink", "tags": ("yellow", "green"), "bg": "#F6F7EE", "text": "#171910", "secondary": "#55584A", "accent": "#7A8414", "surface": "#FFFFFF"},
    {"id": "wasabi-cool", "name": "Wasabi Cool", "tags": ("yellow", "blue"), "bg": "#F4F8F2", "text": "#122028", "secondary": "#4A5C58", "accent": "#6F7A12", "surface": "#FFFFFF"},
    {"id": "wasabi-plum", "name": "Wasabi Plum", "tags": ("yellow", "purple"), "bg": "#F7F6EE", "text": "#351E28", "secondary": "#5C4A50", "accent": "#7A8414", "surface": "#FFFFFF"},
    {"id": "chartreuse-paper", "name": "Chartreuse Paper", "tags": ("yellow", "white"), "bg": "#F8F8F2", "text": "#1A1C12", "secondary": "#5A5C4C", "accent": "#8A9418", "surface": "#FFFFFF"},
    {"id": "butter-jade", "name": "Butter Jade", "tags": ("yellow", "green", "beige"), "bg": "#F7F3DC", "text": "#1C2218", "secondary": "#5C6150", "accent": "#5F6E52", "surface": "#FFFFFF"},
    {"id": "citrus-noir", "name": "Citrus Noir", "tags": ("yellow", "black"), "bg": "#F4F1DE", "text": "#1A1810", "secondary": "#5A5644", "accent": "#2A2618", "surface": "#FFFFFF"},
    {"id": "alpine-oat", "name": "Alpine Oat", "tags": ("beige", "white"), "bg": "#F4F1EA", "text": "#1C1915", "secondary": "#6D6458", "accent": "#FF5C34", "surface": "#FFFFFF"},
    {"id": "oat-jade", "name": "Oat Jade", "tags": ("beige", "green"), "bg": "#F3F0E6", "text": "#1C2218", "secondary": "#5C6154", "accent": "#6A7858", "surface": "#FFFFFF"},
    {"id": "oat-cool", "name": "Oat Cool", "tags": ("beige", "blue"), "bg": "#F4F2EC", "text": "#14202C", "secondary": "#4C5C6A", "accent": "#2A6A8A", "surface": "#FFFFFF"},
    {"id": "paper-plum", "name": "Paper Plum", "tags": ("white", "purple"), "bg": "#F7F5F2", "text": "#351E28", "secondary": "#5C4A50", "accent": "#7A3040", "surface": "#FFFFFF"},
    {"id": "paper-ink", "name": "Paper Ink", "tags": ("white", "black"), "bg": "#F7F6F3", "text": "#171717", "secondary": "#5C5854", "accent": "#171717", "surface": "#FFFFFF"},
    {"id": "cherry-cool", "name": "Cherry Cool", "tags": ("red", "blue"), "bg": "#F7F4F4", "text": "#2A1414", "secondary": "#6A5050", "accent": "#C41E3A", "surface": "#FFFFFF"},
    {"id": "cherry-plum", "name": "Cherry Plum", "tags": ("red", "purple"), "bg": "#F6F1F2", "text": "#351E28", "secondary": "#6A5058", "accent": "#C2183A", "surface": "#FFFFFF"},
    {"id": "blush-persimmon", "name": "Blush Persimmon", "tags": ("pink", "orange"), "bg": "#F8F1F2", "text": "#2A1418", "secondary": "#6A5458", "accent": "#FF5C34", "surface": "#FFFFFF"},
)


def colors(item: dict[str, Any]) -> dict[str, str]:
    return {
        "bg": str(item["bg"]),
        "text": str(item["text"]),
        "secondary": str(item["secondary"]),
        "accent": str(item["accent"]),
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


def catalog() -> list[dict[str, str]]:
    return [colors(item) for item in PALETTES]

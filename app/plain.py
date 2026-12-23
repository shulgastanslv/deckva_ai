"""Plain spoken copy: no long dashes, no quotes, simple English."""
from __future__ import annotations

import re
from typing import Any

_ENGLISH = {
    "utilize": "use",
    "utilise": "use",
    "approximately": "about",
    "therefore": "so",
    "however": "but",
    "in order to": "to",
    "individuals": "people",
    "assist": "help",
    "purchase": "buy",
    "commence": "start",
    "demonstrate": "show",
    "additional": "more",
}


def plainify(text: str, language: str = "en") -> str:
    value = str(text or "")
    value = value.replace("—", ", ").replace("–", ", ").replace("−", "-")
    for mark in ("«", "»", "“", "”", "„", "‟", '"'):
        value = value.replace(mark, "")
    value = re.sub(r"\s+,", ",", value)
    value = re.sub(r",\s*,+", ",", value)
    value = re.sub(r"\s{2,}", " ", value).strip(" ,")
    if str(language or "").startswith("en"):
        value = _plain_english(value)
    return value


def plainify_content(content: dict[str, Any], language: str) -> dict[str, Any]:
    data = dict(content)
    slides = []
    for slide in data.get("slides") or []:
        if not isinstance(slide, dict):
            continue
        item = dict(slide)
        for key in ("heading", "about", "question", "answer", "subheading"):
            if item.get(key):
                item[key] = plainify(str(item[key]), language)
        slides.append(item)
    if slides:
        data["slides"] = slides
    for key in ("caption", "headline", "primary", "cta", "script", "hook", "body", "title"):
        if isinstance(data.get(key), str) and data.get(key):
            data[key] = plainify(str(data[key]), language)
    return data


def _plain_english(text: str) -> str:
    value = text
    for hard, easy in _ENGLISH.items():
        value = re.sub(rf"\b{hard}\b", easy, value, flags=re.IGNORECASE)
    return value

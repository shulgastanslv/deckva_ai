"""Describe library images through OpenRouter vision."""
from __future__ import annotations

import re
from typing import Any

from fastapi import HTTPException

import config
import llm

_DATA_URL = re.compile(
    r"^data:(image/(?:png|jpe?g|webp|gif));base64,[A-Za-z0-9+/=\s]+$",
    re.IGNORECASE,
)

_SYSTEM = (
    "You describe one image for a public design library. "
    "Return JSON with keys title, description, details. "
    "title: short name, up to 80 characters. "
    "description: one or two sentences about what is shown. "
    "details: longer notes — subject, palette, text on the image, mood, useful tags. "
    "Write in the requested language. Do not invent brands that are not visible."
)


def _clip(value: Any, limit: int, fallback: str) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    if not text:
        text = fallback
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def describe_image(data_url: str, *, name: str = "image", language: str = "ru") -> dict[str, str]:
    raw = (data_url or "").strip()
    if not _DATA_URL.match(raw):
        raise HTTPException(status_code=400, detail="Нужен data-URL картинки PNG, JPEG, WebP или GIF.")
    if len(raw) > 12_000_000:
        raise HTTPException(status_code=400, detail="Картинка слишком большая.")

    lang = (language or "ru").strip().lower() or "ru"
    payload = llm.chat_json(
        system=_SYSTEM,
        user=[
            {
                "type": "text",
                "text": f"Language: {lang}. File name: {name}. Describe this image.",
            },
            {"type": "image_url", "image_url": {"url": raw}},
        ],
        temperature=0.2,
        timeout=60,
        title="deckva-describe",
        model=config.OPENROUTER_VISION_MODEL,
    )
    fallback = re.sub(r"\.[A-Za-z0-9]+$", "", name).strip() or "Untitled image"
    title = _clip(payload.get("title"), 160, fallback)
    description = _clip(payload.get("description"), 2000, title)
    details = _clip(payload.get("details"), 2000, description)
    return {"title": title, "description": description, "details": details}


def describe_images(
    images: list[dict[str, str]],
    *,
    language: str = "ru",
) -> list[dict[str, str]]:
    if not images:
        raise HTTPException(status_code=400, detail="Добавьте хотя бы одну картинку.")
    if len(images) > 8:
        raise HTTPException(status_code=400, detail="Можно разобрать не больше 8 картинок.")

    items: list[dict[str, str]] = []
    for image in images:
        name = str(image.get("name") or "image").strip() or "image"
        data_url = str(image.get("dataUrl") or image.get("data_url") or "").strip()
        copy = describe_image(data_url, name=name, language=language)
        items.append({"name": name, "dataUrl": data_url, **copy})
    return items

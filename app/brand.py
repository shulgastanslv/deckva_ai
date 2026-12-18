"""Применение brand kit к уже сгенерированной карусели."""
from __future__ import annotations

from typing import Any

import config
from fabric import build_fabric_doc


def _hex(value: object, fallback: str) -> str:
    raw = str(value or "").strip()
    if not raw:
        return fallback
    if not raw.startswith("#"):
        raw = f"#{raw}"
    if len(raw) == 4:
        raw = f"#{raw[1]*2}{raw[2]*2}{raw[3]*2}"
    if len(raw) != 7:
        return fallback
    try:
        int(raw[1:], 16)
    except ValueError:
        return fallback
    return raw.upper()


def normalize_brand_kit(raw: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    name = str(raw.get("name") or "").strip()[:80]
    colors_in = raw.get("colors") if isinstance(raw.get("colors"), dict) else {}
    fonts_in = raw.get("fonts") if isinstance(raw.get("fonts"), dict) else {}

    bg = _hex(colors_in.get("bg"), "#F4F6FB")
    text = _hex(colors_in.get("text"), "#0B1220")
    accent = _hex(colors_in.get("accent"), "#2F5BFF")
    surface = _hex(colors_in.get("surface"), "#FFFFFF")

    display = config.font_family_name(fonts_in.get("display") or "Manrope")
    body = config.font_family_name(fonts_in.get("body") or display)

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
    """
    Жёстко накладывает palette/fonts brand kit на content.meta и
    пересобирает fabric. Не пишет сырой dump цветов в тексты слайдов.
    """
    kit = normalize_brand_kit(brand_kit)
    if kit is None:
        return content

    data = dict(content)
    meta = dict(data.get("meta") or {})
    palette = dict(meta.get("palette") or {})
    colors = kit["colors"]
    fonts = kit["fonts"]

    palette["bg"] = colors["bg"]
    palette["text"] = colors["text"]
    palette["accent"] = colors["accent"]
    palette["surface"] = colors["surface"]
    palette["secondary"] = colors.get("secondary") or colors["text"]

    meta["palette"] = palette
    meta["fonts"] = fonts
    meta["fontUrls"] = {
        "display": config.google_font_url(fonts["display"]),
        "body": config.google_font_url(fonts["body"]),
    }
    # Короткий handle — не prose с colors/fonts.
    if kit["name"]:
        meta["brand"] = kit["name"]
        meta["showBrand"] = True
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
    fabric = build_fabric_doc(updated)
    return updated, fabric

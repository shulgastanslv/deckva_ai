"""Apply a brand kit to layered Fabric slides."""
from __future__ import annotations

from typing import Any

import compose
import config


def _hex(value: object, fallback: str) -> str:
    return compose.hex_color(value, fallback)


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
    display = compose.font_name(fonts_in.get("display") or "Manrope", "Manrope")
    body = compose.font_name(fonts_in.get("body") or display, display)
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
        return updated, compose.build_post_fabric(meta, updated)
    if fmt == "ad":
        url = ""
        for slide in updated.get("slides") or []:
            if isinstance(slide, dict) and str(slide.get("imageUrl") or "").strip():
                url = str(slide.get("imageUrl")).strip()
                break
        return updated, compose.build_ad_fabric(meta, url)
    slides = [
        compose.normalize_slide(slide, index, fmt)
        for index, slide in enumerate(updated.get("slides") or [])
        if isinstance(slide, dict)
    ]
    fabric = compose.build_fabric(meta, slides)
    return updated, fabric

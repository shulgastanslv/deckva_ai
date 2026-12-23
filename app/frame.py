"""Deterministic slide frame. All coordinates stay inside the canvas."""
from __future__ import annotations

from typing import Any

import formats as formats_mod


def _clamp_box(x: float, y: float, w: float, h: float, width: int, height: int) -> tuple[float, float, float, float]:
    x = max(0.0, min(float(width), x))
    y = max(0.0, min(float(height), y))
    w = max(1.0, min(float(width) - x, w))
    h = max(1.0, min(float(height) - y, h))
    return round(x, 1), round(y, 1), round(w, 1), round(h, 1)


def boxes(width: int, height: int, layout: str, *, has_image: bool) -> dict[str, tuple[float, float, float, float]]:
    pad = 64
    header_h = 44
    footer_h = 48
    gap = 28
    content_top = pad + header_h
    content_bottom = height - pad - footer_h
    content_h = max(120, content_bottom - content_top)
    inner_w = width - pad * 2
    layout = layout if layout in {"photo_top", "split", "full_bleed", "card", "text"} else "photo_top"
    if not has_image:
        layout = "text"

    photo = (0.0, 0.0, 0.0, 0.0)
    if layout == "full_bleed" and has_image:
        photo = _clamp_box(0, 0, width, height, width, height)
        text_top = content_top + content_h * 0.42
        text_h = content_bottom - text_top
        heading = _clamp_box(pad, text_top, inner_w, text_h * 0.48, width, height)
        about = _clamp_box(pad, heading[1] + heading[3] + 12, inner_w, max(40, content_bottom - (heading[1] + heading[3] + 12)), width, height)
    elif layout == "split" and has_image:
        photo_w = inner_w * (0.48 if width >= height else 1)
        if width >= height:
            photo = _clamp_box(pad, content_top, photo_w, content_h, width, height)
            text_x = pad + photo_w + gap
            text_w = width - pad - text_x
            heading = _clamp_box(text_x, content_top + 24, text_w, content_h * 0.42, width, height)
            about = _clamp_box(text_x, heading[1] + heading[3] + 16, text_w, content_bottom - (heading[1] + heading[3] + 16), width, height)
        else:
            photo_h = content_h * 0.46
            photo = _clamp_box(pad, content_top, inner_w, photo_h, width, height)
            heading = _clamp_box(pad, content_top + photo_h + gap, inner_w, content_h * 0.22, width, height)
            about = _clamp_box(pad, heading[1] + heading[3] + 12, inner_w, content_bottom - (heading[1] + heading[3] + 12), width, height)
    elif layout == "card" and has_image:
        photo_h = content_h * 0.5
        photo = _clamp_box(pad + 16, content_top, inner_w - 32, photo_h, width, height)
        heading = _clamp_box(pad, content_top + photo_h + gap, inner_w, content_h * 0.2, width, height)
        about = _clamp_box(pad, heading[1] + heading[3] + 12, inner_w, content_bottom - (heading[1] + heading[3] + 12), width, height)
    elif has_image:
        photo_h = content_h * 0.48
        photo = _clamp_box(pad, content_top, inner_w, photo_h, width, height)
        heading = _clamp_box(pad, content_top + photo_h + gap, inner_w, content_h * 0.22, width, height)
        about = _clamp_box(pad, heading[1] + heading[3] + 12, inner_w, content_bottom - (heading[1] + heading[3] + 12), width, height)
    else:
        heading = _clamp_box(pad, content_top + content_h * 0.18, inner_w, content_h * 0.32, width, height)
        about = _clamp_box(pad, heading[1] + heading[3] + 20, inner_w, content_bottom - (heading[1] + heading[3] + 20), width, height)

    return {
        "photo": photo,
        "heading": heading,
        "about": about,
        "brand": _clamp_box(pad, pad, inner_w * 0.46, header_h, width, height),
        "counter": _clamp_box(width - pad - inner_w * 0.4, pad, inner_w * 0.4, header_h, width, height),
        "theme": _clamp_box(pad, height - pad - footer_h, inner_w * 0.6, footer_h, width, height),
        "arrow": _clamp_box(width - pad - 80, height - pad - footer_h, 80, footer_h, width, height),
    }


def _text(value: str, box: tuple[float, float, float, float], size: float, color: str, font: str, role: str, weight: str = "normal") -> dict[str, Any]:
    x, y, w, h = box
    return {
        "type": "textbox",
        "version": "6.0.0",
        "originX": "left",
        "originY": "top",
        "left": x,
        "top": y,
        "width": w,
        "height": h,
        "text": value,
        "fontSize": size,
        "fill": color,
        "fontFamily": font,
        "fontWeight": weight,
        "textAlign": "left",
        "lineHeight": 1.12,
        "name": role,
        "infinityLayerRole": role,
        "id": role,
    }


def slide_objects(meta: dict[str, Any], slide: dict[str, Any], index: int, total: int) -> list[dict[str, Any]]:
    canvas = meta.get("canvas") if isinstance(meta.get("canvas"), dict) else {}
    width, height = formats_mod.size(str(canvas.get("format") or meta.get("format") or ""))
    pal = meta.get("palette") or {}
    fonts = meta.get("fonts") or {}
    sizes = meta.get("sizes") or {}
    image = ""
    if str(slide.get("mode") or "").upper() == "A" or slide.get("assetBg"):
        image = str(slide.get("imageUrl") or "").strip()
    layout = str(meta.get("layout") or "photo_top")
    grid = boxes(width, height, layout, has_image=bool(image))
    bg = str(pal.get("bg") or "#F7F5F0")
    ink = str(pal.get("text") or "#171717")
    accent = str(pal.get("accent") or "#D95D39")
    display = str((fonts.get("display") if isinstance(fonts, dict) else None) or "Inter")
    body = str((fonts.get("body") if isinstance(fonts, dict) else None) or display)
    objects: list[dict[str, Any]] = [
        {
            "type": "rect",
            "version": "6.0.0",
            "left": 0,
            "top": 0,
            "width": width,
            "height": height,
            "fill": bg,
            "selectable": False,
            "name": "bg",
            "infinityLayerRole": "bg",
            "id": "bg",
        }
    ]
    if image:
        x, y, w, h = grid["photo"]
        objects.append({
            "type": "image",
            "version": "6.0.0",
            "src": image,
            "crossOrigin": "anonymous",
            "left": x,
            "top": y,
            "width": w,
            "height": h,
            "id": "image",
            "name": "image",
            "infinityLayerRole": "image",
        })
        if layout == "full_bleed":
            objects.append({
                "type": "rect",
                "version": "6.0.0",
                "left": 0,
                "top": 0,
                "width": width,
                "height": height,
                "fill": bg,
                "opacity": 0.55,
                "selectable": False,
                "id": "scrim",
                "name": "scrim",
                "infinityLayerRole": "decoration",
            })
    heading = str(slide.get("heading") or "").strip()
    about = str(slide.get("about") or slide.get("answer") or "").strip()
    if heading:
        objects.append(_text(heading, grid["heading"], float(sizes.get("heading") or 64), ink, display, "heading", "bold"))
    if about:
        objects.append(_text(about, grid["about"], float(sizes.get("about") or 32), ink, body, "about"))
    brand = str(meta.get("brand") or "").strip()
    if brand and meta.get("showBrand", True):
        objects.append(_text(brand, grid["brand"], float(sizes.get("meta") or 24), ink, body, "brand"))
    objects.append(_text(f"{index + 1:02} / {total:02}", grid["counter"], float(sizes.get("meta") or 24), str(pal.get("secondary") or ink), body, "page"))
    theme = str(slide.get("tag") or meta.get("theme") or meta.get("category") or "").strip()
    if theme:
        objects.append(_text(theme, grid["theme"], float(sizes.get("meta") or 24), str(pal.get("secondary") or ink), body, "category"))
    if index + 1 < total and meta.get("showArrow", True):
        objects.append(_text(str(meta.get("arrow") or "→"), grid["arrow"], float(sizes.get("arrow") or 36), accent, display, "arrow", "bold"))
    return objects


def assert_inside(objects: list[dict[str, Any]], width: int, height: int) -> None:
    for obj in objects:
        left = float(obj.get("left") or 0)
        top = float(obj.get("top") or 0)
        w = float(obj.get("width") or 0)
        h = float(obj.get("height") or 0)
        if left < -0.1 or top < -0.1 or left + w > width + 0.6 or top + h > height + 0.6:
            raise ValueError(f"object {obj.get('id')} is outside the canvas")

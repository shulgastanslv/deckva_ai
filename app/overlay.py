"""Render an AI design spec as HTML text over a text-free image."""
from __future__ import annotations

import html
import random
import re
from typing import Any

import config
import formats as formats_mod
from frame import assert_inside

RU_FONTS = (
    "Manrope",
    "Inter",
    "Onest",
    "Unbounded",
    "Montserrat",
    "Rubik",
    "Nunito",
    "Playfair Display",
    "Cormorant Garamond",
    "Literata",
)
EN_FONTS = (
    "Inter",
    "Manrope",
    "DM Sans",
    "Fraunces",
    "Playfair Display",
    "Montserrat",
    "Rubik",
    "Nunito",
    "Literata",
    "Onest",
)
_CANVAS = {
    "presentation": "wide",
    "ad": "square",
    "reel": "story",
}
_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
_FALLBACK_PALETTE = {
    "bg": "#141414",
    "text": "#F7F5F0",
    "secondary": "#D9D3C7",
    "accent": "#E8FF47",
    "surface": "#1C1C1C",
}


def fonts_for(language: str) -> tuple[str, ...]:
    return RU_FONTS if str(language or "").lower().startswith(("ru", "uk")) else EN_FONTS


def pick_fonts(language: str, rng: random.Random | None = None) -> dict[str, str]:
    pool = list(fonts_for(language))
    picker = rng or random.Random()
    display = picker.choice(pool)
    body_pool = [name for name in pool if name != display] or pool
    return {"display": display, "body": picker.choice(body_pool)}


def normalize_design(raw: Any, language: str, rng: random.Random | None = None) -> dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    picker = rng or random.Random()
    fonts = pick_fonts(language, picker)
    display = str(data.get("displayFont") or data.get("display_font") or "").strip()
    body = str(data.get("bodyFont") or data.get("body_font") or "").strip()
    allowed = set(fonts_for(language))
    if display in allowed:
        fonts["display"] = display
    if body in allowed:
        fonts["body"] = body
    palette_in = data.get("palette") if isinstance(data.get("palette"), dict) else {}
    palette = dict(_FALLBACK_PALETTE)
    for key in palette:
        value = str(palette_in.get(key) or "").strip()
        if _HEX.match(value):
            palette[key] = value
    image = data.get("image") if isinstance(data.get("image"), dict) else {}
    panel = data.get("panel") if isinstance(data.get("panel"), dict) else {}
    return {
        "direction": str(data.get("direction") or "").strip()[:180],
        "palette": palette,
        "fonts": fonts,
        "textX": _frac(data.get("textX"), 0.08),
        "textY": _frac(data.get("textY"), 0.62),
        "textW": max(0.28, _frac(data.get("textW"), 0.78)),
        "align": "center" if str(data.get("align") or "") == "center" else "left",
        "image": {
            "x": _frac(image.get("x"), 0),
            "y": _frac(image.get("y"), 0),
            "w": max(0.2, _frac(image.get("w"), 1)),
            "h": max(0.2, _frac(image.get("h"), 1)),
        },
        "panel": {
            "show": bool(panel.get("show")),
            "x": _frac(panel.get("x"), 0),
            "y": _frac(panel.get("y"), 0.55),
            "w": max(0.2, _frac(panel.get("w"), 1)),
            "h": max(0.12, _frac(panel.get("h"), 0.45)),
            "opacity": min(0.92, max(0.2, _frac(panel.get("opacity"), 0.72))),
        },
        "scrim": min(0.7, max(0.0, _frac(data.get("scrim"), 0.35))),
        "accentBar": bool(data.get("accentBar")),
        "headingSize": int(min(92, max(36, _num(data.get("headingSize"), 56)))),
        "aboutSize": int(min(40, max(18, _num(data.get("aboutSize"), 28)))),
    }


def compose(
    fmt: str,
    frames: list[dict[str, Any]],
    *,
    title: str,
    language: str,
    brand: str | None = None,
    rng: random.Random | None = None,
) -> dict[str, Any]:
    canvas = _CANVAS.get(fmt, "pin")
    width, height = formats_mod.size(canvas)
    picker = rng or random.Random()
    slides = []
    rendered = []
    fabric_slides = []
    for index, frame in enumerate(frames):
        heading = str(frame.get("text") or "").strip()
        about = str(frame.get("about") or "").strip()
        image = str(frame.get("url") or "").strip()
        design = normalize_design(frame.get("design"), language, picker)
        slide = {
            "mode": "A" if image else "B",
            "heading": heading,
            "about": about,
            "imageUrl": image,
            "assetBg": bool(image),
            "design": design,
            "fonts": design["fonts"],
            "palette": design["palette"],
        }
        slides.append(slide)
        objects = _layers(slide, design, index, len(frames), width, height, brand)
        assert_inside(objects, width, height)
        fabric_slides.append({
            "version": "6.0.0",
            "objects": objects,
            "background": design["palette"]["bg"],
            "width": width,
            "height": height,
            "slideIndex": index,
            "slideLabel": f"Frame {index + 1}",
        })
        rendered.append({
            **frame,
            "design": design,
            "fonts": design["fonts"],
            "html": frame_html(heading, about, image, width, height, design),
        })
    first = slides[0]["design"] if slides else normalize_design({}, language, picker)
    meta = {
        "title": title,
        "theme": title[:40],
        "language": language,
        "brand": brand or "",
        "showBrand": bool(brand),
        "showArrow": False,
        "palette": first["palette"],
        "fonts": first["fonts"],
        "fontUrls": {
            "display": config.google_font_url(first["fonts"]["display"]),
            "body": config.google_font_url(first["fonts"]["body"]),
        },
        "sizes": {"heading": first["headingSize"], "about": first["aboutSize"], "meta": 20, "arrow": 32},
        "frame": True,
        "canvas": {"format": canvas, "formats": formats_mod.ids()},
        "style": "g_overlay",
        "format": fmt,
        "render": "html-overlay",
        "direction": first.get("direction") or "",
    }
    return {
        "slides": slides,
        "frames": rendered,
        "fabric": {"meta": meta, "slides": fabric_slides},
        "meta": meta,
        "canvas": canvas,
    }


def frame_html(heading: str, about: str, image: str, width: int, height: int, design: dict[str, Any]) -> str:
    palette = design["palette"]
    fonts = design["fonts"]
    box = _geometry(design, heading, about, width, height)
    photo = ""
    if image:
        img = box["image"]
        photo = (
            f'<img class="photo" src="{html.escape(image, quote=True)}" alt="" '
            f'style="left:{img[0]}px;top:{img[1]}px;width:{img[2]}px;height:{img[3]}px">'
        )
    panel = ""
    if design["panel"]["show"]:
        panel_box = box["panel"]
        panel = (
            f'<div class="panel" style="left:{panel_box[0]}px;top:{panel_box[1]}px;'
            f'width:{panel_box[2]}px;height:{panel_box[3]}px;opacity:{design["panel"]["opacity"]};'
            f'background:{palette["surface"]}"></div>'
        )
    accent = ""
    if design["accentBar"]:
        accent = (
            f'<div class="accent" style="left:{box["text"][0]}px;top:{max(0, box["text"][1] - 18)}px;'
            f'background:{palette["accent"]}"></div>'
        )
    about_html = f"<p>{html.escape(about)}</p>" if about else ""
    align = design["align"]
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<link rel="stylesheet" href="{html.escape(config.google_font_url(fonts["display"]), quote=True)}">
<link rel="stylesheet" href="{html.escape(config.google_font_url(fonts["body"]), quote=True)}">
<style>
html, body {{ margin: 0; width: {width}px; height: {height}px; background: {palette["bg"]}; }}
.frame {{ position: relative; width: {width}px; height: {height}px; overflow: hidden; }}
.photo {{ position: absolute; object-fit: cover; }}
.scrim {{ position: absolute; inset: 0; background: #000; opacity: {design["scrim"]}; }}
.panel, .accent {{ position: absolute; }}
.accent {{ width: 72px; height: 6px; }}
.copy {{ position: absolute; display: grid; gap: 8px; text-align: {align}; color: {palette["text"]}; }}
h1 {{ margin: 0; font: 700 {design["headingSize"]}px/1.02 "{html.escape(fonts["display"])}", Arial, sans-serif; }}
p {{ margin: 0; font: 500 {design["aboutSize"]}px/1.15 "{html.escape(fonts["body"])}", Arial, sans-serif; color: {palette["secondary"]}; }}
</style>
</head>
<body>
<section class="frame">
{photo}
<div class="scrim"></div>
{panel}
{accent}
<div class="copy" style="left:{box["text"][0]}px;top:{box["text"][1]}px;width:{box["text"][2]}px">
<h1>{html.escape(heading)}</h1>
{about_html}
</div>
</section>
</body>
</html>
"""


def _layers(
    slide: dict[str, Any],
    design: dict[str, Any],
    index: int,
    total: int,
    width: int,
    height: int,
    brand: str | None,
) -> list[dict[str, Any]]:
    box = _geometry(design, str(slide.get("heading") or ""), str(slide.get("about") or ""), width, height)
    palette = design["palette"]
    fonts = design["fonts"]
    objects = [_rect(0, 0, width, height, palette["bg"], "bg")]
    image = str(slide.get("imageUrl") or "")
    if image:
        objects.append(_image(image, *box["image"]))
    if design["scrim"] > 0:
        objects.append(_rect(0, 0, width, height, "#000000", "scrim", design["scrim"]))
    if design["panel"]["show"]:
        objects.append(_rect(*box["panel"], palette["surface"], "panel", design["panel"]["opacity"]))
    if design["accentBar"]:
        objects.append(_rect(box["text"][0], max(0, box["text"][1] - 18), 72, 6, palette["accent"], "accent"))
    heading = str(slide.get("heading") or "")
    about = str(slide.get("about") or "")
    objects.append(_text(heading, box["text"][0], box["text"][1], box["text"][2], box["headingH"], design["headingSize"], palette["text"], fonts["display"], "heading", design["align"]))
    if about:
        objects.append(_text(about, box["text"][0], box["text"][1] + box["headingH"] + 8, box["text"][2], box["aboutH"], design["aboutSize"], palette["secondary"], fonts["body"], "about", design["align"]))
    if brand:
        objects.append(_text(brand, 40, 28, width * 0.4, 28, 20, palette["secondary"], fonts["body"], "brand", "left"))
    objects.append(_text(f"{index + 1:02} / {total:02}", width - 168, 28, 128, 28, 20, palette["secondary"], fonts["body"], "page", "right"))
    return objects


def _geometry(design: dict[str, Any], heading: str, about: str, width: int, height: int) -> dict[str, Any]:
    image = design["image"]
    image_box = _box(image["x"] * width, image["y"] * height, image["w"] * width, image["h"] * height, width, height)
    panel = design["panel"]
    panel_box = _box(panel["x"] * width, panel["y"] * height, panel["w"] * width, panel["h"] * height, width, height)
    text_w = min(width - 48, max(180, design["textW"] * width))
    text_x = min(width - text_w - 24, max(24, design["textX"] * width))
    heading_h = _text_height(heading, design["headingSize"], text_w)
    about_h = _text_height(about, design["aboutSize"], text_w) if about else 0
    block_h = heading_h + ((8 + about_h) if about else 0)
    text_y = min(height - block_h - 28, max(28, design["textY"] * height))
    return {
        "image": image_box,
        "panel": panel_box,
        "text": (round(text_x, 1), round(text_y, 1), round(text_w, 1)),
        "headingH": heading_h,
        "aboutH": about_h,
    }


def _text_height(text: str, size: int, width: float) -> int:
    if not text:
        return size
    chars = max(8, int(width / (size * 0.52)))
    lines = max(1, (len(text) + chars - 1) // chars)
    return int(lines * size * 1.08) + 4


def _box(x: float, y: float, w: float, h: float, width: int, height: int) -> tuple[float, float, float, float]:
    x = max(0.0, min(float(width - 1), x))
    y = max(0.0, min(float(height - 1), y))
    w = max(1.0, min(float(width) - x, w))
    h = max(1.0, min(float(height) - y, h))
    return round(x, 1), round(y, 1), round(w, 1), round(h, 1)


def _frac(value: Any, fallback: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return fallback
    return min(1.0, max(0.0, number))


def _num(value: Any, fallback: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback


def _rect(x: float, y: float, w: float, h: float, fill: str, role: str, opacity: float = 1) -> dict[str, Any]:
    return {
        "type": "rect",
        "version": "6.0.0",
        "left": x,
        "top": y,
        "width": w,
        "height": h,
        "fill": fill,
        "opacity": opacity,
        "selectable": False,
        "id": role,
        "name": role,
        "infinityLayerRole": role,
    }


def _image(src: str, x: float, y: float, w: float, h: float) -> dict[str, Any]:
    return {
        "type": "image",
        "version": "6.0.0",
        "src": src,
        "crossOrigin": "anonymous",
        "left": x,
        "top": y,
        "width": w,
        "height": h,
        "id": "image",
        "name": "image",
        "infinityLayerRole": "image",
    }


def _text(
    value: str,
    x: float,
    y: float,
    w: float,
    h: float,
    size: int,
    color: str,
    font: str,
    role: str,
    align: str,
) -> dict[str, Any]:
    return {
        "type": "textbox",
        "version": "6.0.0",
        "left": round(x, 1),
        "top": round(y, 1),
        "width": round(w, 1),
        "height": round(max(h, size), 1),
        "text": value,
        "fontSize": size,
        "fill": color,
        "fontFamily": font,
        "fontWeight": "bold" if role == "heading" else "normal",
        "textAlign": align if align in {"left", "center", "right"} else "left",
        "lineHeight": 1.05,
        "id": role,
        "name": role,
        "infinityLayerRole": role,
    }

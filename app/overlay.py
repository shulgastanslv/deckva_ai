"""Put separately generated copy on top of a text-free image with HTML."""
from __future__ import annotations

import html
import random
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
_RECIPES = {
    "presentation": ("split", "bottom", "top", "band", "card"),
    "ad": ("bottom", "band", "card", "top"),
    "reel": ("bottom", "top", "band"),
}
_PALETTES = (
    {"bg": "#111111", "text": "#F7F5F0", "secondary": "#C8C2B8", "accent": "#E8FF47", "surface": "#1C1C1C"},
    {"bg": "#F6F1E7", "text": "#1C1915", "secondary": "#6D6458", "accent": "#C4531A", "surface": "#E7DFD0"},
    {"bg": "#F4F7FB", "text": "#102033", "secondary": "#5B6E82", "accent": "#1F6FEB", "surface": "#E3EAF2"},
    {"bg": "#14201A", "text": "#F3F7F4", "secondary": "#A9B8B0", "accent": "#7DCEA0", "surface": "#1C2C24"},
)


def fonts_for(language: str) -> tuple[str, ...]:
    return RU_FONTS if str(language or "").lower().startswith(("ru", "uk")) else EN_FONTS


def pick_fonts(language: str, rng: random.Random | None = None) -> dict[str, str]:
    pool = list(fonts_for(language))
    picker = rng or random.Random()
    display = picker.choice(pool)
    body_pool = [name for name in pool if name != display] or pool
    return {"display": display, "body": picker.choice(body_pool)}


def compose(
    fmt: str,
    frames: list[dict[str, str]],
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
    recipes = _RECIPES.get(fmt, ("bottom", "split"))
    for index, frame in enumerate(frames):
        heading = str(frame.get("text") or "").strip()
        about = str(frame.get("about") or "").strip()
        image = str(frame.get("url") or "").strip()
        recipe = recipes[index % len(recipes)]
        palette = dict(_PALETTES[index % len(_PALETTES)])
        fonts = pick_fonts(language, picker)
        slide = {
            "mode": "A" if image else "B",
            "heading": heading,
            "about": about,
            "imageUrl": image,
            "assetBg": bool(image),
            "layout": recipe,
            "fonts": fonts,
            "palette": palette,
        }
        slides.append(slide)
        objects = _layers(recipe, slide, index, len(frames), width, height, palette, fonts, brand)
        assert_inside(objects, width, height)
        fabric_slides.append({
            "version": "6.0.0",
            "objects": objects,
            "background": palette["bg"],
            "width": width,
            "height": height,
            "slideIndex": index,
            "slideLabel": f"Frame {index + 1}",
        })
        rendered.append({
            **frame,
            "layout": recipe,
            "fonts": fonts,
            "html": frame_html(fmt, heading, about, image, width, height, recipe=recipe, fonts=fonts, palette=palette),
        })
    first = slides[0] if slides else {"fonts": pick_fonts(language, picker), "palette": dict(_PALETTES[0])}
    meta = {
        "title": title,
        "theme": title[:40],
        "language": language,
        "brand": brand or "",
        "showBrand": bool(brand),
        "showArrow": False,
        "palette": first.get("palette") or dict(_PALETTES[0]),
        "fonts": first.get("fonts") or pick_fonts(language, picker),
        "fontUrls": {
            "display": config.google_font_url(str((first.get("fonts") or {}).get("display") or "Manrope")),
            "body": config.google_font_url(str((first.get("fonts") or {}).get("body") or "Manrope")),
        },
        "sizes": {"heading": 56, "about": 28, "meta": 20, "arrow": 32},
        "layout": slides[0]["layout"] if slides else "bottom",
        "frame": True,
        "canvas": {"format": canvas, "formats": formats_mod.ids()},
        "style": "g_overlay",
        "format": fmt,
        "render": "html-overlay",
    }
    fabric = {"meta": meta, "slides": fabric_slides}
    return {"slides": slides, "frames": rendered, "fabric": fabric, "meta": meta, "canvas": canvas}


def frame_html(
    fmt: str,
    heading: str,
    about: str,
    image: str,
    width: int,
    height: int,
    *,
    recipe: str = "bottom",
    fonts: dict[str, str] | None = None,
    palette: dict[str, str] | None = None,
) -> str:
    colors = palette or _PALETTES[0]
    pair = fonts or {"display": "Manrope", "body": "Manrope"}
    photo = (
        f'<img class="photo" src="{html.escape(image, quote=True)}" alt="">'
        if image
        else '<div class="photo empty"></div>'
    )
    about_html = f"<p>{html.escape(about)}</p>" if about else ""
    display_url = config.google_font_url(pair["display"])
    body_url = config.google_font_url(pair["body"])
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<link rel="stylesheet" href="{html.escape(display_url, quote=True)}">
<link rel="stylesheet" href="{html.escape(body_url, quote=True)}">
<style>
html, body {{ margin: 0; width: {width}px; height: {height}px; background: {colors["bg"]}; }}
.frame {{ position: relative; width: {width}px; height: {height}px; overflow: hidden; color: {_ink(recipe, colors)[0]}; }}
.photo {{ position: absolute; object-fit: cover; }}
.photo.empty {{ background: {colors["surface"]}; }}
.copy {{ position: absolute; display: grid; gap: 8px; }}
h1 {{ margin: 0; font: 700 56px/1.02 "{html.escape(pair["display"])}", Arial, sans-serif; }}
p {{ margin: 0; font: 500 28px/1.15 "{html.escape(pair["body"])}", Arial, sans-serif; color: {_ink(recipe, colors)[1]}; }}
.scrim, .panel, .band {{ position: absolute; }}
{_recipe_css(recipe, width, height, colors)}
</style>
</head>
<body>
<section class="frame {html.escape(fmt)} {html.escape(recipe)}">
{photo}
<div class="scrim"></div>
<div class="panel"></div>
<div class="band"></div>
<div class="copy">
<h1>{html.escape(heading)}</h1>
{about_html}
</div>
</section>
</body>
</html>
"""


def _recipe_css(recipe: str, width: int, height: int, colors: dict[str, str]) -> str:
    if recipe == "split":
        return f"""
.photo {{ left: 48px; top: 48px; width: {int(width * 0.42)}px; height: {height - 96}px; }}
.scrim, .band {{ display: none; }}
.panel {{ left: {int(width * 0.46)}px; top: 0; right: 0; bottom: 0; background: {colors["bg"]}; }}
.copy {{ left: {int(width * 0.50)}px; right: 56px; top: 50%; transform: translateY(-50%); }}
"""
    if recipe == "top":
        return f"""
.photo {{ inset: 0; width: 100%; height: 100%; }}
.band, .panel {{ display: none; }}
.scrim {{ inset: 0; background: linear-gradient(180deg, rgba(0,0,0,.62), rgba(0,0,0,.05)); }}
.copy {{ left: 56px; right: 56px; top: 64px; }}
"""
    if recipe == "band":
        return f"""
.photo {{ inset: 0; width: 100%; height: 100%; }}
.scrim, .panel {{ display: none; }}
.band {{ left: 0; right: 0; bottom: 0; height: 280px; background: {colors["bg"]}; }}
.copy {{ left: 56px; right: 56px; bottom: 56px; }}
"""
    if recipe == "card":
        return f"""
.photo {{ left: 48px; top: 48px; width: {width - 96}px; height: {int(height * 0.52)}px; }}
.scrim, .band {{ display: none; }}
.panel {{ left: 0; right: 0; bottom: 0; height: {int(height * 0.42)}px; background: {colors["bg"]}; }}
.copy {{ left: 56px; right: 56px; bottom: 56px; }}
"""
    return f"""
.photo {{ inset: 0; width: 100%; height: 100%; }}
.panel, .band {{ display: none; }}
.scrim {{ inset: 0; background: linear-gradient(180deg, rgba(0,0,0,.05), rgba(0,0,0,.68)); }}
.copy {{ left: 56px; right: 56px; bottom: 64px; }}
"""


def _layers(
    recipe: str,
    slide: dict[str, Any],
    index: int,
    total: int,
    width: int,
    height: int,
    palette: dict[str, str],
    fonts: dict[str, str],
    brand: str | None,
) -> list[dict[str, Any]]:
    heading = str(slide.get("heading") or "")
    about = str(slide.get("about") or "")
    image = str(slide.get("imageUrl") or "")
    objects = [_rect(0, 0, width, height, palette["bg"], "bg")]
    text_x, text_w, text_top = 56, width - 112, height - 280
    if recipe == "split" and image:
        photo_w = int(width * 0.42)
        objects.append(_image(image, 48, 48, photo_w, height - 96))
        objects.append(_rect(int(width * 0.46), 0, width - int(width * 0.46), height, palette["bg"], "panel"))
        text_x = int(width * 0.50)
        text_w = width - text_x - 56
        text_top = 0
    elif recipe == "card" and image:
        objects.append(_image(image, 48, 48, width - 96, int(height * 0.52)))
        objects.append(_rect(0, int(height * 0.58), width, height - int(height * 0.58), palette["bg"], "panel"))
        text_top = int(height * 0.62)
    elif recipe == "band" and image:
        objects.append(_image(image, 0, 0, width, height))
        objects.append(_rect(0, height - 280, width, 280, palette["bg"], "band"))
        text_top = height - 236
    elif recipe == "top" and image:
        objects.append(_image(image, 0, 0, width, height))
        objects.append(_rect(0, 0, width, height, "#000000", "scrim", opacity=0.28))
        text_top = 64
    elif image:
        objects.append(_image(image, 0, 0, width, height))
        objects.append(_rect(0, 0, width, height, "#000000", "scrim", opacity=0.38))
        text_top = height - 280
    else:
        text_top = 120

    heading_h = _text_height(heading, 56, text_w)
    about_h = _text_height(about, 28, text_w) if about else 0
    block_h = heading_h + ((8 + about_h) if about else 0)
    if recipe == "split":
        text_top = max(72, int((height - block_h) / 2))
    if text_top + block_h > height - 36:
        text_top = max(36, height - 36 - block_h)
    ink, muted = _ink(recipe, palette)
    objects.append(_text(heading, text_x, text_top, text_w, heading_h, 56, ink, fonts["display"], "heading", "bold"))
    if about:
        objects.append(_text(about, text_x, text_top + heading_h + 8, text_w, about_h, 28, muted, fonts["body"], "about"))
    ink, muted = _ink(recipe, palette)
    if brand:
        objects.append(_text(brand, 56, 28, width * 0.4, 28, 20, muted, fonts["body"], "brand"))
    objects.append(_text(f"{index + 1:02} / {total:02}", width - 180, 28, 124, 28, 20, muted, fonts["body"], "page"))
    return objects


def _ink(recipe: str, palette: dict[str, str]) -> tuple[str, str]:
    if recipe in {"bottom", "top"}:
        return "#F7F5F0", "#E7E1D6"
    return palette["text"], palette["secondary"]


def _text_height(text: str, size: int, width: int) -> int:
    if not text:
        return size
    chars = max(8, int(width / (size * 0.52)))
    lines = max(1, (len(text) + chars - 1) // chars)
    return int(lines * size * 1.08) + 4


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
    weight: str = "normal",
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
        "fontWeight": weight,
        "textAlign": "left",
        "lineHeight": 1.05,
        "id": role,
        "name": role,
        "infinityLayerRole": role,
    }

"""Compose designed frames: ad posters, big presentation type, and HTML copy."""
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
    "ad": "pin",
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
_CARD_PALETTE = {
    "bg": "#FFFFFF",
    "text": "#242424",
    "secondary": "#808080",
    "accent": "#CB11AB",
    "surface": "#F6F6F9",
}
_SIZE = {
    "presentation": {"heading": (120, 96, 168), "about": (36, 28, 52)},
    "ad": {"heading": (40, 32, 48), "about": (26, 22, 30)},
    "reel": {"heading": (56, 36, 92), "about": (28, 18, 40)},
}


def fonts_for(language: str) -> tuple[str, ...]:
    return RU_FONTS if str(language or "").lower().startswith(("ru", "uk")) else EN_FONTS


def pick_fonts(language: str, rng: random.Random | None = None) -> dict[str, str]:
    pool = list(fonts_for(language))
    picker = rng or random.Random()
    display = picker.choice(pool)
    body_pool = [name for name in pool if name != display] or pool
    return {"display": display, "body": picker.choice(body_pool)}


def normalize_design(raw: Any, language: str, rng: random.Random | None = None, fmt: str = "") -> dict[str, Any]:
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
    if fmt == "ad":
        fonts = {"display": "Manrope", "body": "Manrope"}
    palette_in = data.get("palette") if isinstance(data.get("palette"), dict) else {}
    palette = dict(_CARD_PALETTE if fmt == "ad" else _FALLBACK_PALETTE)
    if fmt != "ad":
        for key in palette:
            value = str(palette_in.get(key) or "").strip()
            if _HEX.match(value):
                palette[key] = value
    image = data.get("image") if isinstance(data.get("image"), dict) else {}
    panel = data.get("panel") if isinstance(data.get("panel"), dict) else {}
    sizes = _SIZE.get(fmt) or _SIZE["reel"]
    mode = "card" if fmt == "ad" else "slide"
    return {
        "direction": str(data.get("direction") or "").strip()[:180],
        "palette": palette,
        "fonts": fonts,
        "mode": mode,
        "kicker": str(data.get("kicker") or data.get("brand") or "").strip()[:48],
        "price": str(data.get("price") or "").strip()[:24],
        "oldPrice": str(data.get("oldPrice") or data.get("old_price") or "").strip()[:24],
        "discount": str(data.get("discount") or "").strip()[:12],
        "rating": str(data.get("rating") or "").strip()[:8],
        "reviews": str(data.get("reviews") or "").strip()[:24],
        "cta": str(data.get("cta") or "").strip()[:32],
        "legal": str(data.get("legal") or "").strip()[:140],
        "accentLine": int(max(0, _num(data.get("accentLine"), 0))),
        "textX": _frac(data.get("textX"), 0.07 if fmt == "ad" else 0.08),
        "textY": _frac(data.get("textY"), 0.1 if fmt == "ad" else 0.62),
        "textW": max(0.28, _frac(data.get("textW"), 0.52 if fmt == "ad" else 0.78)),
        "align": "center" if str(data.get("align") or "") == "center" else "left",
        "image": {
            "x": _frac(image.get("x"), 0.46 if fmt == "ad" else 0),
            "y": _frac(image.get("y"), 0.18 if fmt == "ad" else 0),
            "w": max(0.2, _frac(image.get("w"), 0.54 if fmt == "ad" else 1)),
            "h": max(0.2, _frac(image.get("h"), 0.82 if fmt == "ad" else 1)),
        },
        "panel": {
            "show": bool(panel.get("show")) and fmt != "ad",
            "x": _frac(panel.get("x"), 0),
            "y": _frac(panel.get("y"), 0.55),
            "w": max(0.2, _frac(panel.get("w"), 1)),
            "h": max(0.12, _frac(panel.get("h"), 0.45)),
            "opacity": min(0.92, max(0.2, _frac(panel.get("opacity"), 0.72))),
        },
        "scrim": 0.0 if fmt == "ad" else min(0.55, max(0.0, _frac(data.get("scrim"), 0.28 if fmt == "presentation" else 0.35))),
        "accentBar": bool(data.get("accentBar")) and fmt != "ad",
        "headingSize": int(min(sizes["heading"][2], max(sizes["heading"][1], _num(data.get("headingSize"), sizes["heading"][0])))),
        "aboutSize": int(min(sizes["about"][2], max(sizes["about"][1], _num(data.get("aboutSize"), sizes["about"][0])))),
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
        design = normalize_design(frame.get("design"), language, picker, fmt)
        if fmt == "ad":
            design = {**design, "mode": "card", "kicker": design["kicker"] or str(brand or "").strip()[:48]}
            heading = heading or title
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
        objects = _layers(slide, design, index, len(frames), width, height, brand, fmt)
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
            "text": heading,
            "about": about,
            "design": design,
            "fonts": design["fonts"],
            "html": frame_html(heading, about, image, width, height, design),
        })
    first = slides[0]["design"] if slides else normalize_design({}, language, picker, fmt)
    render_name = "card" if first["mode"] == "card" else "html-overlay"
    meta = {
        "title": title,
        "theme": title[:40],
        "language": language,
        "brand": brand or "",
        "showBrand": bool(brand) and fmt != "ad",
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
        "render": render_name,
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
    if design.get("mode") == "card":
        return _card_html(heading, about, image, width, height, design)
    return _slide_html(heading, about, image, width, height, design)


def _card_html(heading: str, about: str, image: str, width: int, height: int, design: dict[str, Any]) -> str:
    palette = design["palette"]
    photo_h = int(height * 0.72)
    photo = f'<img class="photo" src="{html.escape(image, quote=True)}" alt="">' if image else ""
    badge = f'<div class="badge">{html.escape(design["discount"])}</div>' if design["discount"] else ""
    brand = f'<div class="brand">{html.escape(design["kicker"])}</div>' if design["kicker"] else ""
    price = ""
    if design["price"]:
        old = f'<s>{html.escape(design["oldPrice"])}</s>' if design["oldPrice"] else ""
        price = f'<div class="price"><b>{html.escape(design["price"])}</b>{old}</div>'
    rating = ""
    if design["rating"]:
        reviews = f' · {html.escape(design["reviews"])}' if design["reviews"] else ""
        rating = f'<div class="rating">★ {html.escape(design["rating"])}{reviews}</div>'
    about_html = f"<p>{html.escape(about)}</p>" if about else ""
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<link rel="stylesheet" href="{html.escape(config.google_font_url("Manrope"), quote=True)}">
<style>
html, body {{ margin: 0; width: {width}px; height: {height}px; background: {palette["bg"]}; }}
.card {{ width: {width}px; height: {height}px; overflow: hidden; background: {palette["bg"]}; color: {palette["text"]}; font-family: Manrope, Arial, sans-serif; }}
.photo-wrap {{ position: relative; width: {width}px; height: {photo_h}px; background: {palette["surface"]}; }}
.photo {{ width: 100%; height: 100%; object-fit: contain; display: block; }}
.badge {{ position: absolute; left: 24px; top: 24px; padding: 10px 16px; border-radius: 12px; background: {palette["accent"]}; color: #fff; font: 700 28px/1 Manrope, Arial, sans-serif; }}
.info {{ padding: 28px 36px 0; }}
.brand {{ margin-bottom: 8px; color: {palette["secondary"]}; font: 600 26px/1.2 Manrope, Arial, sans-serif; }}
h1 {{ margin: 0; font: 700 {design["headingSize"]}px/1.15 Manrope, Arial, sans-serif; }}
.price {{ display: flex; align-items: baseline; gap: 14px; margin-top: 16px; }}
.price b {{ font: 800 48px/1 Manrope, Arial, sans-serif; }}
.price s {{ color: {palette["secondary"]}; font: 600 28px/1 Manrope, Arial, sans-serif; }}
.rating {{ margin-top: 12px; color: {palette["text"]}; font: 600 26px/1.2 Manrope, Arial, sans-serif; }}
p {{ margin: 12px 0 0; color: {palette["secondary"]}; font: 500 {design["aboutSize"]}px/1.25 Manrope, Arial, sans-serif; }}
</style>
</head>
<body>
<section class="card">
<div class="photo-wrap">{photo}{badge}</div>
<div class="info">
{brand}
<h1>{html.escape(heading)}</h1>
{price}
{rating}
{about_html}
</div>
</section>
</body>
</html>
"""



def _slide_html(heading: str, about: str, image: str, width: int, height: int, design: dict[str, Any]) -> str:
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
h1 {{ margin: 0; font: 800 {design["headingSize"]}px/0.92 "{html.escape(fonts["display"])}", Arial, sans-serif; letter-spacing: -0.035em; }}
p {{ margin: 0; font: 500 {design["aboutSize"]}px/1.12 "{html.escape(fonts["body"])}", Arial, sans-serif; color: {palette["secondary"]}; }}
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
    fmt: str,
) -> list[dict[str, Any]]:
    palette = design["palette"]
    fonts = design["fonts"]
    if design["mode"] == "card":
        return _card_layers(slide, design, width, height)
    box = _geometry(design, str(slide.get("heading") or ""), str(slide.get("about") or ""), width, height)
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
    if brand and fmt != "ad":
        objects.append(_text(brand, 40, 28, width * 0.4, 28, 20, palette["secondary"], fonts["body"], "brand", "left"))
    if fmt != "ad":
        objects.append(_text(f"{index + 1:02} / {total:02}", width - 168, 28, 128, 28, 20, palette["secondary"], fonts["body"], "page", "right"))
    return objects


def _card_layers(slide: dict[str, Any], design: dict[str, Any], width: int, height: int) -> list[dict[str, Any]]:
    palette = design["palette"]
    fonts = design["fonts"]
    photo_h = int(height * 0.72)
    objects = [_rect(0, 0, width, height, palette["bg"], "bg"), _rect(0, 0, width, photo_h, palette["surface"], "photo-bg")]
    image = str(slide.get("imageUrl") or "")
    if image:
        objects.append(_image(image, 0, 0, width, photo_h))
    if design["discount"]:
        objects.append(_rect(24, 24, 160, 52, palette["accent"], "badge"))
        objects.append(_text(design["discount"], 24, 34, 160, 32, 28, "#FFFFFF", fonts["body"], "discount", "center"))
    y = photo_h + 28
    if design["kicker"]:
        objects.append(_text(design["kicker"], 36, y, width - 72, 32, 26, palette["secondary"], fonts["body"], "brand", "left"))
        y += 40
    heading = str(slide.get("heading") or "")
    objects.append(_text(heading, 36, y, width - 72, 96, design["headingSize"], palette["text"], fonts["display"], "heading", "left"))
    y += 108
    if design["price"]:
        objects.append(_text(design["price"], 36, y, 420, 56, 48, palette["text"], fonts["display"], "price", "left"))
        if design["oldPrice"]:
            objects.append(_text(design["oldPrice"], 470, y + 12, 280, 36, 28, palette["secondary"], fonts["body"], "old-price", "left"))
        y += 68
    if design["rating"]:
        label = f"★ {design['rating']}" + (f" · {design['reviews']}" if design["reviews"] else "")
        objects.append(_text(label, 36, y, width - 72, 32, 26, palette["text"], fonts["body"], "rating", "left"))
        y += 40
    about = str(slide.get("about") or "")
    if about:
        objects.append(_text(about, 36, y, width - 72, 64, design["aboutSize"], palette["secondary"], fonts["body"], "about", "left"))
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



def _text_height(text: str, size: int, width: float, *, wide: bool = False) -> int:
    if not text:
        return size
    factor = 0.62 if wide else 0.52
    chars = max(6, int(width / (size * factor)))
    lines = 0
    for part in str(text).split("\n"):
        lines += max(1, (len(part) + chars - 1) // chars) if part else 1
    leading = 0.96 if wide else 1.08
    return int(lines * size * leading) + 4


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
        "fontWeight": "bold" if role in {"heading", "kicker", "cta-label"} else "normal",
        "textAlign": align if align in {"left", "center", "right"} else "left",
        "lineHeight": 0.92 if role == "heading" else 1.05,
        "id": role,
        "name": role,
        "infinityLayerRole": role,
    }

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
_SIZE = {
    "presentation": {"heading": (120, 96, 168), "about": (36, 28, 52)},
    "ad": {"heading": (112, 72, 150), "about": (28, 20, 40)},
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
    palette_in = data.get("palette") if isinstance(data.get("palette"), dict) else {}
    palette = dict(_FALLBACK_PALETTE)
    for key in palette:
        value = str(palette_in.get(key) or "").strip()
        if _HEX.match(value):
            palette[key] = value
    image = data.get("image") if isinstance(data.get("image"), dict) else {}
    panel = data.get("panel") if isinstance(data.get("panel"), dict) else {}
    sizes = _SIZE.get(fmt) or _SIZE["reel"]
    mode = str(data.get("mode") or "").strip()
    if mode not in {"visual", "poster", "slide"}:
        mode = "poster" if fmt == "ad" else "slide"
    return {
        "direction": str(data.get("direction") or "").strip()[:180],
        "palette": palette,
        "fonts": fonts,
        "mode": mode,
        "kicker": str(data.get("kicker") or "").strip()[:48],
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
            design = _ad_mode(design, heading, about, brand)
            heading, about = (heading, about) if design["mode"] == "poster" else ("", "")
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
    render_name = {"visual": "image", "poster": "poster"}.get(first["mode"], "html-overlay")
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
    if design.get("mode") == "visual":
        return _visual_html(image, width, height, design)
    if design.get("mode") == "poster":
        return _poster_html(heading, about, image, width, height, design)
    return _slide_html(heading, about, image, width, height, design)


def _ad_mode(design: dict[str, Any], heading: str, about: str, brand: str | None) -> dict[str, Any]:
    mode = design["mode"]
    if mode != "visual" and (heading or about or design["cta"]):
        mode = "poster"
    elif not heading and not about and not design["cta"]:
        mode = "visual"
    kicker = design["kicker"] or (str(brand or "").strip()[:48] if mode == "poster" else "")
    return {**design, "mode": mode, "kicker": kicker, "scrim": 0.0, "panel": {**design["panel"], "show": False}, "accentBar": False}


def _visual_html(image: str, width: int, height: int, design: dict[str, Any]) -> str:
    photo = ""
    if image:
        photo = f'<img class="photo" src="{html.escape(image, quote=True)}" alt="">'
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<style>
html, body {{ margin: 0; width: {width}px; height: {height}px; background: {design["palette"]["bg"]}; }}
.frame {{ position: relative; width: {width}px; height: {height}px; overflow: hidden; }}
.photo {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
</style>
</head>
<body>
<section class="frame">
{photo}
</section>
</body>
</html>
"""


def _poster_html(heading: str, about: str, image: str, width: int, height: int, design: dict[str, Any]) -> str:
    palette = design["palette"]
    fonts = design["fonts"]
    box = _poster_geometry(design, heading, about, width, height)
    photo = ""
    if image:
        img = box["image"]
        photo = (
            f'<img class="photo" src="{html.escape(image, quote=True)}" alt="" '
            f'style="left:{img[0]}px;top:{img[1]}px;width:{img[2]}px;height:{img[3]}px">'
        )
    kicker = f'<div class="kicker">{html.escape(design["kicker"])}</div>' if design["kicker"] else ""
    heading_lines = _lines(heading)
    accent_at = design["accentLine"] if design["accentLine"] < len(heading_lines) else len(heading_lines) - 1
    lines = []
    for index, line in enumerate(heading_lines):
        klass = "line accent" if index == accent_at else "line"
        lines.append(f'<span class="{klass}">{html.escape(line)}</span>')
    about_html = f"<p>{html.escape(about)}</p>" if about else ""
    cta = f'<div class="cta">{html.escape(design["cta"])}</div>' if design["cta"] else ""
    legal = f'<div class="legal">{html.escape(design["legal"])}</div>' if design["legal"] else ""
    text = box["text"]
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<link rel="stylesheet" href="{html.escape(config.google_font_url(fonts["display"]), quote=True)}">
<link rel="stylesheet" href="{html.escape(config.google_font_url(fonts["body"]), quote=True)}">
<style>
html, body {{ margin: 0; width: {width}px; height: {height}px; background: {palette["bg"]}; }}
.frame {{ position: relative; width: {width}px; height: {height}px; overflow: hidden; background: {palette["bg"]}; }}
.photo {{ position: absolute; object-fit: cover; }}
.copy {{ position: absolute; display: flex; flex-direction: column; align-items: flex-start; gap: 10px; text-align: {design["align"]}; color: {palette["text"]}; }}
.kicker {{ font: 700 28px/1 "{html.escape(fonts["body"])}", Arial, sans-serif; letter-spacing: 0.02em; }}
h1 {{ margin: 0; display: flex; flex-direction: column; gap: 0; font: 800 {box["headingSize"]}px/0.9 "{html.escape(fonts["display"])}", Arial, sans-serif; letter-spacing: -0.04em; }}
.line {{ display: block; white-space: nowrap; }}
.line.accent {{ color: {palette["accent"]}; }}
p {{ margin: 0; font: 600 {design["aboutSize"]}px/1.05 "{html.escape(fonts["body"])}", Arial, sans-serif; color: {palette["secondary"]}; }}
.cta {{ margin-top: 8px; padding: 16px 28px; border-radius: 999px; background: {palette["accent"]}; color: {_ink_on(palette["accent"], palette)}; font: 700 26px/1 "{html.escape(fonts["body"])}", Arial, sans-serif; }}
.legal {{ position: absolute; left: 36px; right: 36px; bottom: 22px; font: 500 16px/1.2 "{html.escape(fonts["body"])}", Arial, sans-serif; color: {palette["secondary"]}; }}
</style>
</head>
<body>
<section class="frame">
{photo}
<div class="copy" style="left:{text[0]}px;top:{text[1]}px;width:{text[2]}px">
{kicker}
<h1>{"".join(lines)}</h1>
{about_html}
{cta}
</div>
{legal}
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
    if design["mode"] == "visual":
        objects = [_rect(0, 0, width, height, palette["bg"], "bg")]
        image = str(slide.get("imageUrl") or "")
        if image:
            objects.append(_image(image, 0, 0, width, height))
        return objects
    if design["mode"] == "poster":
        return _poster_layers(slide, design, width, height)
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


def _poster_layers(slide: dict[str, Any], design: dict[str, Any], width: int, height: int) -> list[dict[str, Any]]:
    heading = str(slide.get("heading") or "")
    about = str(slide.get("about") or "")
    box = _poster_geometry(design, heading, about, width, height)
    palette = design["palette"]
    fonts = design["fonts"]
    objects = [_rect(0, 0, width, height, palette["bg"], "bg")]
    image = str(slide.get("imageUrl") or "")
    if image:
        objects.append(_image(image, *box["image"]))
    y = box["text"][1]
    x = box["text"][0]
    text_w = box["text"][2]
    if design["kicker"]:
        objects.append(_text(design["kicker"], x, y, text_w, 32, 28, palette["text"], fonts["body"], "kicker", design["align"]))
        y += 42
    objects.append(_text(heading, x, y, text_w, box["headingH"], box["headingSize"], palette["text"], fonts["display"], "heading", design["align"]))
    y += box["headingH"] + 10
    if about:
        objects.append(_text(about, x, y, text_w, box["aboutH"], design["aboutSize"], palette["secondary"], fonts["body"], "about", design["align"]))
        y += box["aboutH"] + 12
    if design["cta"]:
        cta_w = min(text_w, max(180, 28 * len(design["cta"]) + 56))
        objects.append(_rect(x, y, cta_w, 58, palette["accent"], "cta"))
        objects.append(_text(design["cta"], x, y + 14, cta_w, 32, 26, _ink_on(palette["accent"], palette), fonts["body"], "cta-label", "center"))
    if design["legal"]:
        objects.append(_text(design["legal"], 36, height - 48, width - 72, 28, 16, palette["secondary"], fonts["body"], "legal", "left"))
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


def _poster_geometry(design: dict[str, Any], heading: str, about: str, width: int, height: int) -> dict[str, Any]:
    longest = max((len(line) for line in _lines(heading)), default=1)
    needed = longest * design["headingSize"] * 0.66 + 12
    text_w = min(width * 0.64, max(220, design["textW"] * width, needed))
    text_x = min(width - text_w - 32, max(32, design["textX"] * width))
    heading_size = _fit_heading(heading, design["headingSize"], text_w)
    _, block_h = _poster_block(design, heading, about, heading_size, text_w)
    floor = height - (64 if design["legal"] else 32)
    text_y = min(max(32, floor - block_h), max(32, design["textY"] * height))
    image = design["image"]
    image_box = _box(image["x"] * width, image["y"] * height, image["w"] * width, image["h"] * height, width, height)
    occupied = (text_x - 12, text_y - 12, text_w + 24, block_h + 24)
    if _overlap(image_box, occupied):
        image_box = _free_region(occupied, width, height)
    if image_box[0] >= text_x + text_w - 8:
        text_w = min(width - text_x - 32, max(text_w, image_box[0] - text_x - 28))
    elif image_box[0] + image_box[2] <= text_x + 8:
        grown = text_x - (image_box[0] + image_box[2] + 28)
        if grown > 0:
            text_x -= grown
            text_w += grown
    heading_size = _fit_heading(heading, design["headingSize"], text_w)
    heading_h, block_h = _poster_block(design, heading, about, heading_size, text_w)
    about_h = _text_height(about, design["aboutSize"], text_w) if about else 0
    text_y = min(max(32, floor - block_h), max(32, design["textY"] * height))
    text = (round(text_x, 1), round(text_y, 1), round(text_w, 1))
    occupied = (text[0] - 12, text[1] - 12, text[2] + 24, block_h + 24)
    if _overlap(image_box, occupied):
        image_box = _free_region(occupied, width, height)
    return {
        "image": image_box,
        "text": text,
        "headingH": heading_h,
        "aboutH": about_h,
        "blockH": block_h,
        "headingSize": heading_size,
    }


def _poster_block(design: dict[str, Any], heading: str, about: str, heading_size: int, text_w: float) -> tuple[int, int]:
    heading_h = int(len(_lines(heading)) * heading_size * 0.92) + 4
    about_h = _text_height(about, design["aboutSize"], text_w) if about else 0
    block_h = heading_h
    if design["kicker"]:
        block_h += 42
    if about:
        block_h += 10 + about_h
    if design["cta"]:
        block_h += 78
    return heading_h, block_h


def _free_region(occupied: tuple[float, float, float, float], width: int, height: int) -> tuple[float, float, float, float]:
    ox, oy, ow, oh = occupied
    right = (ox + ow, 0.0, width - (ox + ow), float(height))
    left = (0.0, 0.0, ox, float(height))
    bottom = (0.0, oy + oh, float(width), height - (oy + oh))
    top = (0.0, 0.0, float(width), oy)
    center = ox + ow / 2
    if center <= width * 0.62 and right[2] >= 240:
        return _box(*right, width, height)
    if center >= width * 0.38 and left[2] >= 240:
        return _box(*left, width, height)
    best = max((bottom, top, right, left), key=lambda item: max(0, item[2]) * max(0, item[3]))
    if best[2] < 160 or best[3] < 160:
        return _box(width * 0.42, height * 0.28, width * 0.58, height * 0.72, width, height)
    return _box(*best, width, height)


def _overlap(left: tuple[float, float, float, float], right: tuple[float, float, float, float]) -> bool:
    return left[0] < right[0] + right[2] and left[0] + left[2] > right[0] and left[1] < right[1] + right[3] and left[1] + left[3] > right[1]


def _fit_heading(heading: str, size: int, width: float) -> int:
    longest = max((len(line) for line in _lines(heading)), default=1)
    fitted = size
    while fitted > 72 and longest * fitted * 0.66 > width:
        fitted -= 2
    return fitted


def _lines(text: str) -> list[str]:
    parts = [part.strip() for part in str(text or "").split("\n")]
    return [part for part in parts if part] or [""]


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


def _ink_on(color: str, palette: dict[str, str]) -> str:
    raw = color.lstrip("#")
    red, green, blue = int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)
    luma = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    return palette["bg"] if luma > 150 else palette["text"]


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

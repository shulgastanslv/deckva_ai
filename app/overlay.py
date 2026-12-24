"""Put separately generated copy on top of a text-free image with HTML."""
from __future__ import annotations

import html
from typing import Any

import formats as formats_mod
from fabric import build_fabric_doc

_LAYOUT = {
    "presentation": "split",
    "ad": "full_bleed",
    "reel": "full_bleed",
}
_CANVAS = {
    "presentation": "wide",
    "ad": "square",
    "reel": "story",
}
_PALETTE = {
    "bg": "#111111",
    "text": "#F7F5F0",
    "secondary": "#C8C2B8",
    "accent": "#E8FF47",
    "surface": "#1C1C1C",
}


def compose(
    fmt: str,
    frames: list[dict[str, str]],
    *,
    title: str,
    language: str,
    brand: str | None = None,
) -> dict[str, Any]:
    canvas = _CANVAS.get(fmt, "pin")
    layout = _LAYOUT.get(fmt, "photo_top")
    width, height = formats_mod.size(canvas)
    slides = []
    rendered = []
    for frame in frames:
        heading = str(frame.get("text") or "").strip()
        about = str(frame.get("about") or "").strip()
        image = str(frame.get("url") or "").strip()
        slide = {
            "mode": "A" if image else "B",
            "heading": heading,
            "about": about,
            "imageUrl": image,
            "assetBg": bool(image),
        }
        slides.append(slide)
        rendered.append({**frame, "html": frame_html(fmt, heading, about, image, width, height)})
    meta = {
        "title": title,
        "theme": title[:40],
        "language": language,
        "brand": brand or "",
        "showBrand": bool(brand),
        "showArrow": False,
        "palette": dict(_PALETTE),
        "fonts": {"display": "Manrope", "body": "Manrope"},
        "sizes": {"heading": 64 if fmt != "presentation" else 56, "about": 30, "meta": 22, "arrow": 32},
        "layout": layout,
        "frame": True,
        "canvas": {"format": canvas, "formats": formats_mod.ids()},
        "style": "g_overlay",
        "format": fmt,
        "render": "html-overlay",
    }
    fabric = build_fabric_doc({"meta": meta, "slides": slides})
    return {"slides": slides, "frames": rendered, "fabric": fabric, "meta": meta, "canvas": canvas}


def frame_html(fmt: str, heading: str, about: str, image: str, width: int, height: int) -> str:
    photo = (
        f'<img class="photo" src="{html.escape(image, quote=True)}" alt="">'
        if image
        else '<div class="photo empty"></div>'
    )
    about_html = f"<p>{html.escape(about)}</p>" if about else ""
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<style>
html, body {{ margin: 0; width: {width}px; height: {height}px; background: #111; }}
.frame {{ position: relative; width: {width}px; height: {height}px; overflow: hidden; color: #F7F5F0; font-family: Manrope, Arial, sans-serif; }}
.photo {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
.photo.empty {{ background: #1C1C1C; }}
.copy {{ position: absolute; left: 64px; right: 64px; bottom: 72px; display: grid; gap: 18px; }}
h1 {{ margin: 0; font-size: {56 if fmt == "presentation" else 64}px; line-height: 1.05; font-weight: 700; }}
p {{ margin: 0; font-size: 30px; line-height: 1.25; color: #E7E1D6; }}
.scrim {{ position: absolute; inset: 0; background: linear-gradient(180deg, rgba(0,0,0,.08), rgba(0,0,0,.62)); }}
</style>
</head>
<body>
<section class="frame {html.escape(fmt)}">
{photo}
<div class="scrim"></div>
<div class="copy">
<h1>{html.escape(heading)}</h1>
{about_html}
</div>
</section>
</body>
</html>
"""

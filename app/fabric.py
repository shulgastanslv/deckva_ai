"""Fabric.js JSON per slide — именованные слои с ролями."""
from __future__ import annotations

import uuid
from typing import Any

import config

W, H = 1080, 1350


def _font(value: object) -> str:
    return config.font_family_name(value)


def _flag(meta: dict[str, Any], camel: str, snake: str, default: bool = True) -> bool:
    if camel in meta:
        return bool(meta[camel])
    if snake in meta:
        return bool(meta[snake])
    return default


def _text_obj(
    text: str,
    x: float,
    y: float,
    size: float,
    color: str,
    font: str,
    *,
    name: str,
    role: str,
    weight: str = "normal",
    width: float | None = None,
) -> dict[str, Any]:
    return {
        "type": "textbox",
        "version": "6.0.0",
        "originX": "left",
        "originY": "top",
        "left": x,
        "top": y,
        "width": width or 900,
        "text": text,
        "fontSize": size,
        "fill": color,
        "fontFamily": font,
        "fontWeight": weight,
        "textAlign": "left",
        "lineHeight": 1.1,
        "objectCaching": True,
        "name": name,
        "infinityLayerRole": role,
        "id": str(uuid.uuid4()),
    }


def slide_to_fabric(meta: dict[str, Any], slide: dict[str, Any], index: int, total: int) -> dict[str, Any]:
    pal = meta["palette"]
    fonts = meta["fonts"]
    sizes = meta["sizes"]
    slide_no = index + 1
    slide_key = f"slide-{slide_no}"
    display = _font(fonts.get("display"))
    body = _font(fonts.get("body"))
    show_brand = _flag(meta, "showBrand", "show_brand", True)
    show_counter = _flag(meta, "showCounter", "show_counter", True)

    objects: list[dict[str, Any]] = [
        {
            "type": "rect",
            "version": "6.0.0",
            "left": 0,
            "top": 0,
            "width": W,
            "height": H,
            "fill": pal["bg"],
            "selectable": False,
            "name": "Background",
            "infinityLayerRole": "bg",
            "id": f"{slide_key}-bg",
        }
    ]

    if slide.get("imageUrl"):
        objects.append(
            {
                "type": "image",
                "version": "6.0.0",
                "left": 0,
                "top": 0,
                "width": W,
                "height": H,
                "src": slide["imageUrl"],
                "crossOrigin": "anonymous",
                "selectable": True,
                "name": "Image",
                "infinityLayerRole": "image",
                "id": f"{slide_key}-image",
            }
        )

    heading = _text_obj(
        str(slide.get("heading") or ""),
        80,
        120,
        sizes["heading"],
        pal["text"],
        display,
        name="Heading",
        role="heading",
        weight="bold",
        width=920,
    )
    heading["id"] = f"{slide_key}-heading"
    objects.append(heading)

    about = _text_obj(
        str(slide.get("about") or ""),
        80,
        900,
        sizes["about"],
        pal["secondary"],
        body,
        name="Body",
        role="about",
        width=920,
    )
    about["id"] = f"{slide_key}-about"
    objects.append(about)

    if show_brand:
        brand = _text_obj(
            str(meta.get("brand") or ""),
            80,
            1250,
            sizes["meta"],
            pal["text"],
            body,
            name="Brand",
            role="brand",
            width=500,
        )
        brand["id"] = f"{slide_key}-brand"
        objects.append(brand)

    if show_counter:
        page = _text_obj(
            f"{slide_no}/{total}",
            900,
            1250,
            sizes["meta"],
            pal["text"],
            body,
            name="Page",
            role="page",
            width=100,
        )
        page["id"] = f"{slide_key}-page"
        objects.append(page)

    return {
        "version": "6.0.0",
        "objects": objects,
        "background": pal["bg"],
        "width": W,
        "height": H,
        "slideIndex": index,
        "slideLabel": f"Frame {slide_no}",
    }


def build_fabric_doc(data: dict[str, Any]) -> dict[str, Any]:
    slides = data.get("slides") or []
    total = len(slides)
    meta = data["meta"]
    return {
        "meta": meta,
        "slides": [slide_to_fabric(meta, s, i, total) for i, s in enumerate(slides)],
    }

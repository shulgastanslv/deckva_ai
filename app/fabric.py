from __future__ import annotations

import uuid
from typing import Any

import config
import formats as formats_mod

W, H = formats_mod.size()
FORMATS = {name: (item["width"], item["height"]) for name, item in formats_mod.items().items()}


def canvas_size(meta: dict[str, Any]) -> tuple[int, int]:
    canvas = meta.get("canvas") if isinstance(meta.get("canvas"), dict) else {}
    named = str(canvas.get("format") or meta.get("format") or "").strip().lower()
    if named in FORMATS:
        return FORMATS[named]
    try:
        width = int(canvas.get("width") or W)
        height = int(canvas.get("height") or H)
    except (TypeError, ValueError):
        return W, H
    return width, height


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


def _slide_heading(slide: dict[str, Any]) -> str:
    return str(slide.get("heading") or slide.get("question") or "").strip()


def _slide_about(slide: dict[str, Any]) -> str:
    about = str(slide.get("about") or slide.get("answer") or "").strip()
    if about:
        return about
    chips = slide.get("chips") or slide.get("questions") or slide.get("tags")
    if isinstance(chips, list) and chips:
        return "\n".join(str(item).strip() for item in chips if str(item).strip())
    features = slide.get("features")
    if isinstance(features, list) and features:
        lines = []
        for item in features:
            if isinstance(item, dict):
                title = str(item.get("title") or "").strip()
                detail = str(item.get("about") or "").strip()
                lines.append(" — ".join(part for part in (title, detail) if part))
            elif str(item).strip():
                lines.append(str(item).strip())
        return "\n".join(line for line in lines if line)
    return str(slide.get("subheading") or "").strip()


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
    width, height = canvas_size(meta)

    objects: list[dict[str, Any]] = [
        {
            "type": "rect",
            "version": "6.0.0",
            "left": 0,
            "top": 0,
            "width": width,
            "height": height,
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
                "width": width,
                "height": height,
                "src": slide["imageUrl"],
                "crossOrigin": "anonymous",
                "selectable": True,
                "name": "Image",
                "infinityLayerRole": "image",
                "id": f"{slide_key}-image",
            }
        )

    heading = _text_obj(
        _slide_heading(slide),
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
        _slide_about(slide),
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
        "width": width,
        "height": height,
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

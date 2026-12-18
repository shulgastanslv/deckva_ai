from __future__ import annotations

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
    object_id: str,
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
        "id": object_id,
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


def _estimate_text_height(text: str, size: float, width: float, line_height: float = 1.12) -> float:
    raw = (text or "").strip()
    if not raw:
        return size * line_height
    chars_per_line = max(12, int(width / max(size * 0.55, 1)))
    lines = 0
    for paragraph in raw.splitlines() or [""]:
        chunk = paragraph.strip() or " "
        lines += max(1, (len(chunk) + chars_per_line - 1) // chars_per_line)
    return max(size * line_height, lines * size * line_height)


def slide_to_fabric(meta: dict[str, Any], slide: dict[str, Any], index: int, total: int) -> dict[str, Any]:
    pal = meta["palette"]
    fonts = meta["fonts"]
    sizes = meta["sizes"]
    slide_no = index + 1
    display = _font(fonts.get("display"))
    body = _font(fonts.get("body"))
    show_brand = _flag(meta, "showBrand", "show_brand", True)
    show_counter = _flag(meta, "showCounter", "show_counter", True)
    width, height = canvas_size(meta)

    pad_x = 72
    pad_top = 64
    pad_bottom = 96
    content_w = width - pad_x * 2
    footer_y = height - pad_bottom
    has_image = bool(slide.get("imageUrl"))
    asset_bg = bool(slide.get("assetBg")) and has_image
    mode = str(slide.get("mode") or "").upper()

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
            "name": "bg",
            "infinityLayerRole": "bg",
            "id": "bg",
        }
    ]

    heading_text = _slide_heading(slide)
    about_text = _slide_about(slide)
    heading_h = _estimate_text_height(heading_text, sizes["heading"], content_w, 1.08)
    about_h = _estimate_text_height(about_text, sizes["about"], content_w, 1.25)
    gap = 20

    if asset_bg:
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
                "selectable": False,
                "name": "bg-image",
                "infinityLayerRole": "bg-image",
                "id": "bg-image",
            }
        )

    if has_image and mode == "A" and not asset_bg:
        # Компактный mode A: фото-блок сверху, текст сразу под ним (без огромной дыры).
        image_h = int(height * 0.52)
        objects.append(
            {
                "type": "image",
                "version": "6.0.0",
                "left": pad_x,
                "top": pad_top,
                "width": content_w,
                "height": image_h,
                "src": slide["imageUrl"],
                "crossOrigin": "anonymous",
                "selectable": True,
                "name": "image",
                "infinityLayerRole": "image",
                "id": "image",
            }
        )
        heading_y = pad_top + image_h + 28
        about_y = heading_y + heading_h + gap
        # Если текст не влезает — чуть поджимаем about к футеру.
        max_about_bottom = footer_y - 16
        if about_y + about_h > max_about_bottom:
            about_y = max(heading_y + gap, max_about_bottom - about_h)
    else:
        # Mode B / без фото: блок текста в верхней трети, about сразу под heading.
        heading_y = int(height * 0.18)
        about_y = heading_y + heading_h + gap
        block_h = heading_h + gap + about_h
        # Если блок короткий — чуть опускаем к визуальному центру, но без «воздуха на пол-кадра».
        if block_h < height * 0.28:
            shift = int((height * 0.42 - block_h) / 2)
            heading_y = max(pad_top + 24, shift)
            about_y = heading_y + heading_h + gap

    objects.append(
        _text_obj(
            heading_text,
            pad_x,
            heading_y,
            sizes["heading"],
            pal["text"],
            display,
            name="heading",
            role="heading",
            object_id="heading",
            weight="bold",
            width=content_w,
        )
    )
    objects.append(
        _text_obj(
            about_text,
            pad_x,
            about_y,
            sizes["about"],
            pal["secondary"],
            body,
            name="paragraph",
            role="paragraph",
            object_id="paragraph",
            width=content_w,
        )
    )

    if show_brand:
        objects.append(
            _text_obj(
                str(meta.get("brand") or ""),
                pad_x,
                footer_y,
                sizes["meta"],
                pal["text"],
                body,
                name="brand",
                role="brand",
                object_id="brand",
                width=content_w * 0.55,
            )
        )

    if show_counter:
        objects.append(
            _text_obj(
                f"{slide_no}/{total}",
                width - pad_x - 100,
                footer_y,
                sizes["meta"],
                pal["text"],
                body,
                name="page",
                role="page",
                object_id="page",
                width=100,
            )
        )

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

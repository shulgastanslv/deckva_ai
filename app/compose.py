"""Turn planned groups into editable Fabric layers."""
from __future__ import annotations

import re
from typing import Any

import config

FORMATS = {
    "pin": {"label": "Pin 4:5", "width": 1080, "height": 1350},
    "story": {"label": "Story 9:16", "width": 1080, "height": 1920},
    "square": {"label": "Square 1:1", "width": 1080, "height": 1080},
    "wide": {"label": "Wide 16:9", "width": 1920, "height": 1080},
}
CANVAS_FOR = {
    "carousel": "pin",
    "presentation": "wide",
    "ad": "square",
    "reel": "story",
    "image": "pin",
}
ASPECT_FOR = {
    "carousel": "3:4",
    "presentation": "16:9",
    "ad": "1:1",
    "reel": "9:16",
    "image": "3:4",
}
FONTS = (
    "Inter",
    "Manrope",
    "Onest",
    "Unbounded",
    "Montserrat",
    "Rubik",
    "Nunito",
    "Playfair Display",
    "Cormorant Garamond",
    "Literata",
    "DM Sans",
    "Fraunces",
)
LAYOUTS = (
    "cover",
    "split",
    "stack",
    "columns",
    "cards",
    "metrics",
    "quote",
    "close",
    "fullbleed",
)
_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
_FALLBACK = {
    "bg": "#F4F1EA",
    "text": "#171717",
    "secondary": "#6B6560",
    "accent": "#C4531A",
    "surface": "#E7E0D4",
}
_TEXT_KINDS = {"kicker", "heading", "body", "caption", "metric", "label", "cta", "quote"}
_SIZE = {
    "presentation": {"heading": 92, "body": 32, "kicker": 22, "metric": 84, "quote": 56},
    "carousel": {"heading": 56, "body": 28, "kicker": 20, "metric": 72, "quote": 40},
    "ad": {"heading": 48, "body": 26, "kicker": 20, "metric": 64, "quote": 36},
    "reel": {"heading": 64, "body": 28, "kicker": 22, "metric": 72, "quote": 44},
}


def canvas_id(fmt: str) -> str:
    return CANVAS_FOR.get(fmt, "pin")


def canvas_size(fmt: str) -> tuple[int, int]:
    item = FORMATS[canvas_id(fmt)]
    return int(item["width"]), int(item["height"])


def aspect_for(fmt: str) -> str:
    return ASPECT_FOR.get(fmt, "3:4")


def hex_color(value: object, fallback: str) -> str:
    raw = str(value or "").strip()
    if not raw:
        return fallback
    if not raw.startswith("#"):
        raw = f"#{raw}"
    if len(raw) == 4:
        raw = f"#{raw[1] * 2}{raw[2] * 2}{raw[3] * 2}"
    if not _HEX.match(raw):
        return fallback
    return raw.upper()


def font_name(value: object, fallback: str) -> str:
    name = config.font_family_name(value or fallback)
    return name if name in FONTS else fallback


def _num(value: object, fallback: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback


def _frac(value: object, fallback: float) -> float:
    return min(1.0, max(0.0, _num(value, fallback)))


def _luma(color: str) -> float:
    raw = color.lstrip("#")
    r, g, b = int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def palette_of(raw: object) -> dict[str, str]:
    data = raw if isinstance(raw, dict) else {}
    palette = {key: hex_color(data.get(key), fallback) for key, fallback in _FALLBACK.items()}
    if abs(_luma(palette["text"]) - _luma(palette["bg"])) < 70:
        palette["text"] = "#F7F5F0" if _luma(palette["bg"]) < 140 else "#171717"
    if abs(_luma(palette["secondary"]) - _luma(palette["bg"])) < 40:
        palette["secondary"] = palette["text"]
    return palette


def fonts_of(raw: object) -> dict[str, str]:
    data = raw if isinstance(raw, dict) else {}
    display = font_name(data.get("display") or data.get("displayFont"), "Manrope")
    body = font_name(data.get("body") or data.get("bodyFont"), display)
    return {"display": display, "body": body}


def box_of(raw: object, fallback: tuple[float, float, float, float]) -> dict[str, float]:
    data = raw if isinstance(raw, dict) else {}
    x = _frac(data.get("x"), fallback[0])
    y = _frac(data.get("y"), fallback[1])
    w = max(0.12, _frac(data.get("w"), fallback[2]))
    h = max(0.08, _frac(data.get("h"), fallback[3]))
    if x + w > 1:
        w = max(0.12, 1 - x)
    if y + h > 1:
        h = max(0.08, 1 - y)
    return {"x": x, "y": y, "w": w, "h": h}


def preset_groups(layout: str, fmt: str) -> list[dict[str, Any]]:
    layout = layout if layout in LAYOUTS else "stack"
    wide = fmt == "presentation"
    if layout == "cover":
        return [
            {"id": "copy", "box": {"x": 0.06, "y": 0.2, "w": 0.5 if wide else 0.88, "h": 0.62}},
            {"id": "media", "box": {"x": 0.58, "y": 0.12, "w": 0.36, "h": 0.76}} if wide else {"id": "media", "box": {"x": 0.08, "y": 0.58, "w": 0.84, "h": 0.3}},
        ]
    if layout == "split":
        if wide:
            return [
                {"id": "media", "box": {"x": 0.05, "y": 0.14, "w": 0.44, "h": 0.72}},
                {"id": "copy", "box": {"x": 0.53, "y": 0.18, "w": 0.42, "h": 0.66}},
            ]
        return [
            {"id": "media", "box": {"x": 0.08, "y": 0.12, "w": 0.84, "h": 0.4}},
            {"id": "copy", "box": {"x": 0.08, "y": 0.56, "w": 0.84, "h": 0.32}},
        ]
    if layout == "fullbleed":
        return [
            {"id": "media", "box": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}},
            {"id": "copy", "box": {"x": 0.07, "y": 0.58, "w": 0.86, "h": 0.32}},
        ]
    if layout in {"columns", "cards"}:
        count = 3 if wide else 2
        gap = 0.03
        width = (0.88 - gap * (count - 1)) / count
        return [
            {"id": "copy", "box": {"x": 0.06, "y": 0.1, "w": 0.88, "h": 0.2}},
            *[
                {"id": f"card-{index}", "box": {"x": 0.06 + index * (width + gap), "y": 0.34, "w": width, "h": 0.52}}
                for index in range(count)
            ],
        ]
    if layout == "metrics":
        count = 3 if wide else 2
        gap = 0.03
        width = (0.88 - gap * (count - 1)) / count
        return [
            {"id": "copy", "box": {"x": 0.06, "y": 0.1, "w": 0.88, "h": 0.22}},
            *[
                {"id": f"metric-{index}", "box": {"x": 0.06 + index * (width + gap), "y": 0.4, "w": width, "h": 0.42}}
                for index in range(count)
            ],
        ]
    if layout == "quote":
        return [{"id": "copy", "box": {"x": 0.1, "y": 0.28, "w": 0.8, "h": 0.44}}]
    if layout == "close":
        return [{"id": "copy", "box": {"x": 0.1, "y": 0.3, "w": 0.8, "h": 0.4}}]
    return [{"id": "copy", "box": {"x": 0.08, "y": 0.16, "w": 0.84, "h": 0.68}}]


def _item(raw: object, fmt: str) -> dict[str, Any] | None:
    data = raw if isinstance(raw, dict) else {}
    kind = str(data.get("kind") or data.get("type") or "").strip().lower()
    if kind in {"title", "headline"}:
        kind = "heading"
    if kind in {"text", "about", "paragraph"}:
        kind = "body"
    if kind in {"photo", "imageUrl"}:
        kind = "image"
    if kind not in _TEXT_KINDS | {"image", "card", "shape"}:
        return None
    sizes = _SIZE.get(fmt) or _SIZE["carousel"]
    text = str(data.get("text") or data.get("title") or "").strip()
    about = str(data.get("about") or data.get("body") or "").strip()
    item = {
        "kind": kind,
        "text": text[:240],
        "about": about[:320],
        "prompt": str(data.get("prompt") or "").strip()[:800],
        "src": str(data.get("src") or data.get("url") or "").strip(),
        "size": int(max(14, min(180, _num(data.get("size") or data.get("fontSize"), sizes.get(kind, sizes["body"]))))),
        "align": str(data.get("align") or "left") if str(data.get("align") or "") in {"left", "center", "right"} else "left",
        "weight": "bold" if kind in {"heading", "metric", "cta", "quote"} or str(data.get("weight") or "") == "bold" else "normal",
        "font": "display" if kind in {"heading", "metric", "quote"} else "body",
        "color": str(data.get("color") or "").strip(),
    }
    if kind == "image" and not item["prompt"] and not item["src"]:
        return None
    if kind in _TEXT_KINDS and not item["text"]:
        return None
    if kind == "card" and not item["text"] and not item["about"]:
        return None
    return item


def normalize_slide(raw: object, index: int, fmt: str) -> dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    layout = str(data.get("layout") or "").strip().lower()
    if layout not in LAYOUTS:
        layout = "cover" if index == 0 else "stack"
    presets = {item["id"]: item["box"] for item in preset_groups(layout, fmt)}
    groups_in = data.get("groups") if isinstance(data.get("groups"), list) else []
    groups: list[dict[str, Any]] = []
    for offset, group_raw in enumerate(groups_in):
        group = group_raw if isinstance(group_raw, dict) else {}
        group_id = str(group.get("id") or f"group-{offset + 1}").strip() or f"group-{offset + 1}"
        fallback = presets.get(group_id) or next(iter(presets.values()), {"x": 0.08, "y": 0.16, "w": 0.84, "h": 0.68})
        items = [item for item in (_item(entry, fmt) for entry in (group.get("items") or [])) if item]
        if not items and not group.get("box"):
            continue
        groups.append({
            "id": group_id,
            "box": box_of(group.get("box"), (fallback["x"], fallback["y"], fallback["w"], fallback["h"])),
            "items": items,
        })
    if not groups:
        heading = str(data.get("heading") or data.get("text") or "").strip()
        about = str(data.get("about") or "").strip()
        items = []
        if heading:
            items.append(_item({"kind": "heading", "text": heading}, fmt))
        if about:
            items.append(_item({"kind": "body", "text": about}, fmt))
        prompt = str(data.get("prompt") or data.get("imagePrompt") or "").strip()
        src = str(data.get("imageUrl") or data.get("src") or "").strip()
        built = preset_groups(layout, fmt)
        groups = []
        for preset in built:
            group_items = items if preset["id"] == "copy" else []
            if preset["id"] == "media" and (prompt or src):
                group_items = [_item({"kind": "image", "prompt": prompt, "src": src}, fmt)]
            groups.append({"id": preset["id"], "box": preset["box"], "items": [item for item in group_items if item]})
    heading = next((item["text"] for group in groups for item in group["items"] if item["kind"] == "heading"), "")
    about = next((item["text"] for group in groups for item in group["items"] if item["kind"] in {"body", "quote"}), "")
    image = next((item for group in groups for item in group["items"] if item["kind"] == "image"), None)
    return {
        "layout": layout,
        "heading": heading or str(data.get("heading") or "").strip(),
        "about": about or str(data.get("about") or "").strip(),
        "imageUrl": (image or {}).get("src") or "",
        "imagePrompt": (image or {}).get("prompt") or "",
        "groups": groups,
    }


def normalize_design(raw: object, fmt: str) -> dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    slides_in = data.get("slides") if isinstance(data.get("slides"), list) else []
    slides = [normalize_slide(slide, index, fmt) for index, slide in enumerate(slides_in)]
    fonts = fonts_of(data.get("fonts") if isinstance(data.get("fonts"), dict) else data)
    return {
        "title": str(data.get("title") or "").strip()[:80],
        "direction": str(data.get("direction") or data.get("artDirection") or "").strip()[:240],
        "palette": palette_of(data.get("palette")),
        "fonts": fonts,
        "slides": slides,
    }


def _px(box: dict[str, float], width: int, height: int) -> tuple[float, float, float, float]:
    x = round(box["x"] * width, 1)
    y = round(box["y"] * height, 1)
    w = round(max(24.0, box["w"] * width), 1)
    h = round(max(24.0, box["h"] * height), 1)
    if x + w > width:
        w = max(24.0, width - x)
    if y + h > height:
        h = max(24.0, height - y)
    return x, y, w, h


def _text_height(text: str, size: int, width: float) -> float:
    chars = max(6, int(width / max(8.0, size * 0.52)))
    lines = 0
    for part in str(text).split("\n"):
        lines += max(1, (len(part) + chars - 1) // chars) if part else 1
    return lines * size * 1.12 + 4


def _fit_size(text: str, size: int, width: float, height: float) -> int:
    current = size
    while current > 16 and _text_height(text, current, width) > height:
        current -= 2
    return current


def _rect(x: float, y: float, w: float, h: float, fill: str, role: str, object_id: str, group_id: str, *, opacity: float = 1, selectable: bool = True) -> dict[str, Any]:
    return {
        "type": "rect",
        "version": "6.0.0",
        "left": x,
        "top": y,
        "width": w,
        "height": h,
        "fill": fill,
        "opacity": opacity,
        "selectable": selectable,
        "id": object_id,
        "name": role,
        "infinityLayerRole": role,
        "infinityGroupId": group_id,
    }


def _image(src: str, x: float, y: float, w: float, h: float, object_id: str, group_id: str) -> dict[str, Any]:
    return {
        "type": "image",
        "version": "6.0.0",
        "src": src,
        "crossOrigin": "anonymous",
        "left": x,
        "top": y,
        "width": w,
        "height": h,
        "id": object_id,
        "name": "image",
        "infinityLayerRole": "image",
        "infinityGroupId": group_id,
        "infinityFitMode": "cover",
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
    object_id: str,
    group_id: str,
    *,
    align: str,
    weight: str,
) -> dict[str, Any]:
    return {
        "type": "textbox",
        "version": "6.0.0",
        "originX": "left",
        "originY": "top",
        "left": x,
        "top": y,
        "width": w,
        "height": max(h, size),
        "text": value,
        "fontSize": size,
        "fill": color,
        "fontFamily": font,
        "fontWeight": weight,
        "textAlign": align,
        "lineHeight": 1.08 if role == "heading" else 1.16,
        "id": object_id,
        "name": role,
        "infinityLayerRole": role,
        "infinityGroupId": group_id,
    }


def _color_for(item: dict[str, Any], palette: dict[str, str]) -> str:
    if _HEX.match(str(item.get("color") or "")):
        return str(item["color"]).upper()
    if item["kind"] in {"kicker", "metric", "cta"}:
        return palette["accent"]
    if item["kind"] in {"body", "caption", "label"}:
        return palette["secondary"]
    return palette["text"]


def slide_objects(meta: dict[str, Any], slide: dict[str, Any], index: int, total: int) -> list[dict[str, Any]]:
    fmt = str(meta.get("format") or "carousel")
    width, height = canvas_size(fmt)
    palette = palette_of(meta.get("palette"))
    fonts = fonts_of(meta.get("fonts"))
    objects: list[dict[str, Any]] = [
        _rect(0, 0, width, height, palette["bg"], "bg", "bg", "bg", selectable=False)
    ]
    pad = 18 if fmt == "presentation" else 16
    for group in slide.get("groups") or []:
        group_id = f"s{index}-{group['id']}"
        gx, gy, gw, gh = _px(group["box"], width, height)
        items = list(group.get("items") or [])
        has_card = any(item["kind"] in {"card", "metric"} for item in items)
        media_only = items and all(item["kind"] == "image" for item in items)
        if has_card or (items and not media_only and group["id"] != "copy"):
            objects.append(_rect(gx, gy, gw, gh, palette["surface"], "surface", f"{group_id}-surface", group_id))
        cursor = gy + (0 if media_only else pad)
        inner_x = gx + (0 if media_only else pad)
        inner_w = gw if media_only else max(40.0, gw - pad * 2)
        for offset, item in enumerate(items):
            object_id = f"{group_id}-{offset}-{item['kind']}"
            if item["kind"] == "image" and item.get("src"):
                objects.append(_image(item["src"], gx, gy, gw, gh, object_id, group_id))
                continue
            if item["kind"] == "shape":
                objects.append(_rect(inner_x, cursor, 72, 6, palette["accent"], "accent", object_id, group_id))
                cursor += 18
                continue
            if item["kind"] == "card":
                title_size = _fit_size(item["text"], max(22, item["size"] - 8), inner_w, gh * 0.28)
                title_h = _text_height(item["text"], title_size, inner_w)
                objects.append(_text(item["text"], inner_x, cursor, inner_w, title_h, title_size, palette["text"], fonts["display"], "heading", f"{object_id}-title", group_id, align=item["align"], weight="bold"))
                cursor += title_h + 8
                if item["about"]:
                    body_size = _fit_size(item["about"], 22, inner_w, max(40.0, gy + gh - cursor - pad))
                    body_h = _text_height(item["about"], body_size, inner_w)
                    objects.append(_text(item["about"], inner_x, cursor, inner_w, body_h, body_size, palette["secondary"], fonts["body"], "body", f"{object_id}-body", group_id, align=item["align"], weight="normal"))
                    cursor += body_h + 12
                continue
            font = fonts["display"] if item.get("font") == "display" or item.get("kind") in {"heading", "metric", "quote"} else fonts["body"]
            remain = max(28.0, gy + gh - cursor - pad)
            size = _fit_size(item["text"], item["size"], inner_w, remain)
            text_h = min(remain, _text_height(item["text"], size, inner_w))
            objects.append(_text(item["text"], inner_x, cursor, inner_w, text_h, size, _color_for(item, palette), font, item["kind"], object_id, group_id, align=item["align"], weight=item["weight"]))
            cursor += text_h + 10
    brand = str(meta.get("brand") or "").strip()
    footer_id = f"s{index}-footer"
    if brand and fmt != "ad":
        objects.append(_text(brand, 48, 28, width * 0.42, 28, 20, palette["secondary"], fonts["body"], "brand", f"{footer_id}-brand", footer_id, align="left", weight="normal"))
    if fmt != "ad":
        objects.append(_text(f"{index + 1:02} / {total:02}", width - 176, 28, 128, 28, 20, palette["secondary"], fonts["body"], "page", f"{footer_id}-page", footer_id, align="right", weight="normal"))
    return objects


def assert_inside(objects: list[dict[str, Any]], width: int, height: int) -> None:
    for obj in objects:
        left = float(obj.get("left") or 0)
        top = float(obj.get("top") or 0)
        box_w = float(obj.get("width") or 0)
        box_h = float(obj.get("height") or 0)
        if left < -0.5 or top < -0.5 or left + box_w > width + 1 or top + box_h > height + 1:
            raise ValueError(f"object {obj.get('id')} is outside the canvas")


def build_fabric(meta: dict[str, Any], slides: list[dict[str, Any]]) -> dict[str, Any]:
    fmt = str(meta.get("format") or "carousel")
    width, height = canvas_size(fmt)
    slides = [normalize_slide(slide, index, fmt) for index, slide in enumerate(slides)]
    fabric_slides = []
    for index, slide in enumerate(slides):
        objects = slide_objects(meta, slide, index, len(slides))
        assert_inside(objects, width, height)
        fabric_slides.append({
            "version": "6.0.0",
            "objects": objects,
            "background": palette_of(meta.get("palette"))["bg"],
            "width": width,
            "height": height,
            "slideIndex": index,
            "slideLabel": f"Frame {index + 1}",
        })
    fonts = fonts_of(meta.get("fonts"))
    packed_meta = {
        **meta,
        "fonts": fonts,
        "fontUrls": {
            "display": config.google_font_url(fonts["display"]),
            "body": config.google_font_url(fonts["body"]),
        },
        "canvas": {"format": canvas_id(fmt), "formats": list(FORMATS)},
    }
    return {"meta": packed_meta, "slides": fabric_slides}


def image_jobs(slides: list[dict[str, Any]]) -> list[tuple[int, int, int, dict[str, Any]]]:
    jobs = []
    for slide_index, slide in enumerate(slides):
        for group_index, group in enumerate(slide.get("groups") or []):
            for item_index, item in enumerate(group.get("items") or []):
                if item.get("kind") == "image" and item.get("prompt") and not item.get("src"):
                    jobs.append((slide_index, group_index, item_index, item))
    return jobs

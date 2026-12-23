from __future__ import annotations

import json
import re
import textwrap
from typing import Any

import config
import formats as formats_mod
import frame as frame_mod
import mockups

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


def _slide_url(slide: dict[str, Any]) -> str:
    raw = str(slide.get("url") or "").strip()
    if not raw:
        return ""
    return re.sub(r"^https?://", "", raw, flags=re.I).rstrip("/")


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


_QUESTIONS = {"s_lifehacks", "s_faq", "s_mini_lessons"}
_OPINIONS = {"s_objection", "s_hot_take"}
_SERIF = {"s_industry_secrets", "s_flash_sale"}
_CENTERED = _OPINIONS | _SERIF | {"s_finish_phrase", "s_checklist"}
_FULL_PHOTO = _CENTERED | _QUESTIONS | {"s_aesthetic", "s_vibe", "s_hidden_features"}

# Header left/right, then footer left/center/right. Keep the same reading order as HTML.
_POSITIONS = {
    "s_aesthetic": ("brand", "page", "category", "", ""),
    "s_base": ("brand", "page", "category", "", "arrow"),
    "s_cheatsheet": ("brand", "category", "page", "", "pill"),
    "s_checklist": ("category", "page", "note", "", "brand"),
    "s_finish_phrase": ("category", "topic", "brand", "page", "arrow"),
    "s_flash_sale": ("brand", "page", "category", "", "arrow"),
    "s_hidden_features": ("brand", "category", "", "", "page"),
    "s_hot_take": ("page", "arrow", "", "brand", "category"),
    "s_industry_secrets": ("category", "page", "brand", "", "arrow"),
    "s_mood": ("category", "brand", "caption", "", "page"),
    "s_objection": ("category", "arrow", "page", "brand", ""),
    "s_vibe": ("", "category", "brand", "", "page"),
}


def _photo_grid(urls: list[str], width: int, height: int) -> list[tuple]:
    """One to four separate editable photos, without repeating missing cells."""
    count = len(urls)
    if count == 1:
        return [(urls[0], 0, 0, width, height)]
    w, h = (width - 5) / 2, (height - 5) / 2
    if count == 2:
        if height > 1.5 * width:
            return [(url, 0, n * (h + 5), width, h) for n, url in enumerate(urls)]
        return [(url, n * (w + 5), 0, w, height) for n, url in enumerate(urls)]
    if count == 3:
        return [(urls[0], 0, 0, w, height), (urls[1], w + 5, 0, w, h), (urls[2], w + 5, h + 5, w, h)]
    return [(url, n % 2 * (w + 5), n // 2 * (h + 5), w, h) for n, url in enumerate(urls)]


def _content_blocks(style: str, slide: dict, sizes: dict, has_image: bool) -> tuple[list, str]:
    """Resolve mutually exclusive fields before measuring the text, as the HTML templates do."""
    title = _slide_heading(slide)
    detail = str(slide.get("about") or "").strip()
    word = str(slide.get("accentWord") or slide.get("highlightWord") or "").strip()
    if style in _QUESTIONS | _OPINIONS | _SERIF | {"s_vibe", "s_checklist"}:
        mark = re.search(r"\[([^\]]+)\]", title)
        if mark:
            word = mark[1].strip()
        title = re.sub(r"\[([^\]]+)\]", lambda m: m[1].strip(), title)
    if style == "s_vibe" and not word:
        word = title.partition(" ")[0]
    if style in {"s_vibe", "s_cheatsheet"}:
        title, word = title.upper(), word.upper()
    heading_size = sizes["heading"]
    before, after = [], []
    if style == "s_cheatsheet":
        items = slide.get("chips") or slide.get("questions") or []
        raw = slide.get("bigNumber")
        number = "" if raw is None else str(raw).strip()
        before.append(("bigNumber", number, 168) if number else ("kicker", slide.get("kicker"), 28))
        if items or number or has_image:
            heading_size = min(heading_size, 70)
        if isinstance(items, list):
            after.extend((f"item-{i}", f"{i:02}   {item}", 32) for i, item in enumerate(items, 1))
    elif style == "s_checklist":
        if slide.get("slideKind") == "list":
            heading_size = round(heading_size * .72)
            rows = [line.strip() for line in detail.splitlines() if line.strip()]
            after.extend((f"item-{i}", line, sizes["about"]) for i, line in enumerate(rows[:7], 1))
            detail = ""
        after.append(("instruction", slide.get("paragraph"), 30))
    elif style == "s_hidden_features" and isinstance(slide.get("features"), list):
        for i, feature in enumerate(slide["features"][:3], 1):
            if not isinstance(feature, dict):
                continue
            parts = [str(feature.get(key) or "").strip() for key in ("title", "about")]
            line = " — ".join(dict.fromkeys(filter(None, parts)))
            if line:
                after.append((f"feature-{i}", line, sizes["about"]))
        if after:
            detail = ""
    elif style == "s_finish_phrase" and slide.get("tags"):
        detail = ""
    elif style in _QUESTIONS:
        detail = str(slide.get("answer") or "").strip() or detail
    elif style == "s_base" and not has_image:
        heading_size = round(heading_size * 1.32)
    elif not style:
        detail = _slide_about(slide)
    blocks = [*before, ("heading", title, heading_size)]
    if style in _QUESTIONS:
        blocks.append(("question", slide.get("question"), 40))
    elif style in _OPINIONS | _SERIF:
        blocks.append(("subheading", slide.get("subheading"), 48 if style in _OPINIONS else 34))
    blocks.append(("paragraph", detail, sizes["about"]))
    blocks.extend(after)
    seen = set()
    content = []
    for role, value, size in blocks:
        text = str(value or "").strip()
        key = re.sub(r'[«»“”„"]', "", text.casefold()).rstrip(".!?…")
        if not text or (role in {"paragraph", "question", "subheading", "instruction"} and key in seen):
            continue
        content.append((role, text, size))
        seen.add(key)
    return content, word


def _star(x: float, y: float, color: str, *, glint: bool, rounded: bool) -> dict:
    # Shapes are paths so their proportions do not depend on the exported font.
    path = [
        ["M", 22, 0], ["Q", 24, 20, 44, 22], ["Q", 24, 24, 22, 44],
        ["Q", 20, 24, 0, 22], ["Q", 20, 20, 22, 0], ["Z"],
    ] if glint else [
        ["M", 19, 0], ["L", 19, 38], ["M", 0, 19], ["L", 38, 19],
        ["M", 5.565, 5.565], ["L", 32.435, 32.435], ["M", 5.565, 32.435], ["L", 32.435, 5.565],
    ]
    return {
        "type": "path", "version": "6.0.0", "left": x, "top": y, "path": path,
        "stroke": None if glint else color, "strokeWidth": 0 if glint else 6,
        "strokeLineCap": "round" if rounded else "butt", "fill": color if glint else None,
        "id": "star", "name": "star", "infinityLayerRole": "decoration",
    }


def _feature_icon(role: str, unlocked: bool, x: float, y: float, size: float, color: str) -> dict:
    check = [["M", 2, 12], ["L", 9, 19], ["L", 22, 5]]
    lock = [
        ["M", 3, 10], ["L", 21, 10], ["L", 21, 23], ["L", 3, 23], ["Z"],
        ["M", 6, 10], ["L", 6, 7], ["C", 6, -1, 18, -1, 18, 7], ["L", 18, 10],
        ["M", 12, 15], ["L", 12, 18],
    ]
    return {
        "type": "path", "version": "6.0.0", "left": x, "top": y + size * (.25 if unlocked else .1),
        "path": check if unlocked else lock, "stroke": color, "fill": None, "strokeWidth": 2.2,
        "scaleX": size / 24, "scaleY": size / 24, "strokeLineCap": "round", "strokeLineJoin": "round",
        "id": f"icon-{role}", "name": "check" if unlocked else "lock", "infinityLayerRole": "decoration",
    }


def _fit_blocks(blocks: list, column: int, available: float, display: str) -> tuple[list, float]:
    """Estimate word wrapping before placing editable textboxes and the photo."""
    for percent in range(100, 39, -5):
        flow = []
        for role, value, size in blocks:
            if not value:
                continue
            large = role in ("heading", "bigNumber")
            unit = .94 if large and display == "Unbounded" else .62
            longest = max(map(len, str(value).split()), default=1)
            size = min(round(size * percent / 100), column / (unit * longest))
            indent = size * 1.35 if role.startswith(("feature-", "item-")) else 0
            chars = max(1, int((column - indent) / (size * unit)))
            lines = sum(max(1, len(textwrap.wrap(line, chars))) for line in str(value).splitlines())
            flow.append((role, value, size, lines * size * 1.28 + 20))
        block_h = sum(row[3] for row in flow) - 20
        if block_h <= available:
            break
    return flow, block_h


def _editorial_layers(meta: dict, slide: dict, index: int, total: int, objects: list) -> None:
    """Keep template-specific content editable in Fabric, which does not load HTML/CSS."""
    width, height = canvas_size(meta)
    pad = 64
    space = width - 2 * pad
    pal, sizes = meta["palette"], meta["sizes"]
    body, display = (_font(meta["fonts"][name]) for name in ("body", "display"))
    style = meta.get("style") or ""
    sheet = style == "s_cheatsheet"
    hacks = style == "s_lifehacks"
    mood = style == "s_mood"
    checklist = style == "s_checklist"
    if checklist and not slide.get("slideKind"):
        kind = "cover" if not index else "cta" if index == total - 1 else "list"
        slide = {**slide, "slideKind": kind}
    use_photo = str(slide.get("mode")).upper() == "A" or slide.get("assetBg")
    extra = slide.get("imageUrls") if checklist else None
    sources = [slide.get("imageUrl"), *(extra if isinstance(extra, list) else [])]
    urls = list(dict.fromkeys(u for u in sources if isinstance(u, str) and u.strip()))[:4] if use_photo else []
    image = urls[0] if urls else None
    # Portrait photo slides fill the frame edge to edge. Wide slides keep the split column.
    split_photo = bool(image) and style not in _FULL_PHOTO and width > height and not slide.get("assetBg")
    full = bool(image) and not split_photo
    if not image:
        full = style in _FULL_PHOTO
    centered = (style in _CENTERED and slide.get("slideKind") != "list") or (mood and not image)
    bg, ink, accent = pal["bg"], pal["text"], pal["accent"]
    items = slide.get("chips") or slide.get("questions") or []
    number = str(slide["bigNumber"]).strip() if slide.get("bigNumber") is not None else ""
    if not meta.get("brandKit"):
        if sheet:
            variant = str(slide.get("variant") or "").lower()
            if variant not in {"blue", "light", "black"}:
                variant = "black" if items else "light" if number or index else "blue"
            if variant == "blue":
                bg = "#1948EF"
            elif variant == "light":
                bg, ink, accent = pal["surface"], bg, "#1948EF"
        elif mood and not image:
            bg, ink, accent = ink, bg, "#E7B194"
    objects[0]["fill"] = bg

    def label(role, value, x, y, w, size, color=ink, *, align="left", weight="normal", font=body):
        value = str(value or "").strip()
        if not value:
            return
        obj = _text_obj(value, x, y, size, color, font, name=role, role=role,
                        object_id=role, width=w, weight=weight)
        obj["textAlign"] = align
        objects.append(obj)
        return obj

    blocks, word = _content_blocks(style, slide, sizes, bool(image))
    split = image and not full and width > height
    column = int(space * .46) if split else space
    if full:
        column = min(column, 1340 if centered else 1140)
    x = width - pad - column if split else (width - column) / 2 if centered else pad
    top, bottom = pad + 96, height - pad - 96
    tags = slide.get("tags") if style == "s_finish_phrase" else None
    if isinstance(tags, list) and tags:
        for n, value in enumerate(tags[:4]):
            right = n in (1, 2)
            label(f"tag-{n + 1}", value, width / 2 if right else pad,
                  top if n in (0, 2) else bottom - 42, space / 2, sizes["meta"],
                  align="right" if right else "left")
        top += 80
        bottom -= 80
    available = bottom - top
    if image and not full and not split:
        available *= .65
    flow, block_h = _fit_blocks(blocks, column, available, display)
    y = (top + bottom - block_h) / 2
    if image and not split and (not full or style in _QUESTIONS or style == "s_hidden_features"):
        y = bottom - block_h
    elif image and style == "s_vibe":
        y = top + (available - block_h) / 6
    if image:
        cells = _photo_grid(urls, width, height)
        if not full:
            photo_w = space - column - 48 if split else space
            photo_h = bottom - top if split else y - top - 36
            cells = [(image, pad, top, photo_w, photo_h)]
        layers = []
        for n, (src, left, photo_y, w, h) in enumerate(cells):
            key = f"image-{n + 1}" if n else "image"
            layers.append({
                "type": "image", "version": "6.0.0", "src": src, "crossOrigin": "anonymous",
                "left": left, "top": photo_y, "width": w, "height": h,
                "id": key, "name": key, "infinityLayerRole": "image",
            })
        if full:
            layers.append({**objects[0], "id": "scrim", "name": "scrim", "opacity": .62})
        objects[1:1] = layers
    nudge = int(slide.get("nudge") or 0) if slide.get("imperfect") or meta.get("imperfect") else 0
    x += nudge
    for role, value, size, advance in flow:
        large = role in ("heading", "bigNumber")
        color = accent if role in ("question", "bigNumber") else ink
        if role == "heading" and style in _OPINIONS:
            color = accent
        indent = 0
        if checklist and role.startswith("item-"):
            indent = size * 1.35
            objects.append({
                "type": "rect", "version": "6.0.0", "id": f"box-{role}", "name": f"box-{role}",
                "left": x, "top": y + size * .2, "width": size * .75, "height": size * .75,
                "strokeWidth": 2, "stroke": accent, "fill": "transparent", "selectable": False,
            })
        if role.startswith("feature-"):
            unlocked = slide["features"][int(role.split("-")[1]) - 1].get("unlocked")
            if isinstance(unlocked, bool):
                indent = size * 1.35
                objects.append(_feature_icon(role, unlocked, x, y, size, accent if unlocked else ink))
        obj = label(role, value, x + indent, y, column - indent, size, color, font=display if large else body,
                    weight="bold" if large else "normal", align="center" if centered else "left")
        if obj and role == "heading" and style in _SERIF:
            obj["fontStyle"] = "italic"
        if obj and role == "heading" and word and word.lower() in value.lower():
            start = value.lower().index(word.lower())
            emphasis = {"fill": ink if color == accent else accent}
            if mood:
                emphasis["fontStyle"] = "italic"
            if style == "s_finish_phrase":
                emphasis = {"fill": ink, "textBackgroundColor": accent}
            obj["styles"] = [{"start": start, "end": start + len(word), "style": emphasis}]
        y += advance

    _frame_labels(meta, slide, index, total, label, objects, accent, pad)


def _frame_labels(meta, slide, index, total, label, objects, accent, pad):
    width, height = canvas_size(meta)
    space = width - pad * 2
    style = meta.get("style")
    small = meta["sizes"]["meta"]
    footer = height - pad - 44
    category = slide.get("tag") or meta.get("theme")
    if style == "s_cheatsheet":
        category = slide.get("category") or meta.get("category") or category
    if style in _QUESTIONS:
        category = "  /  ".join(str(v) for v in (slide.get("eyebrow") or category, slide.get("part")) if v)
    counter = meta.get("counter") or f"{index + 1:02} / {total:02}"
    arrow_on = index + 1 < total and _flag(meta, "showArrow", "show_arrow", bool(meta.get("arrow")))
    values = {
        "brand": meta.get("brand") if _flag(meta, "showBrand", "show_brand") else "",
        "page": counter if _flag(meta, "showCounter", "show_counter") else "",
        "arrow": meta.get("arrow", "→") if arrow_on else "",
        "category": category,
        "caption": slide.get("caption"),
        "pill": slide.get("pill"),
        "topic": slide.get("topic") if slide.get("topic") != category else "",
        "note": meta.get("footer_left") if meta.get("footer_left") != category else "",
    }
    inset = 64 if style in {"s_cheatsheet", "s_lifehacks"} else 0
    if inset or style in {"s_mood", "s_vibe"}:
        objects.append(_star(width / 2 - 22 if style == "s_mood" else pad, pad, accent,
                             glint=not inset, rounded=style == "s_lifehacks"))
    roles = _POSITIONS.get(style, ("category", "brand", "page", "", "arrow"))
    half = space / 2 - 32
    side = space / 3 - 12 if roles[3] else half
    slots = [
        (pad + inset, pad + 4, half - inset, "left"),
        (width / 2 + 32, pad + 4, half, "right"),
        (pad, footer, side, "left"),
        (pad + space / 3, footer, space / 3, "center"),
        (width - pad - side, footer, side, "right"),
    ]
    for role, (x, y, w, align) in zip(roles, slots):
        if role and values[role]:
            size = meta["sizes"].get("arrow", 40) if role == "arrow" else small
            label(role, values[role], x, y, w, size, align=align, weight="bold" if role == "pill" else "normal")
    if values["page"] and style in {"s_hidden_features", "s_lifehacks", "s_mini_lessons"}:
        start = pad if style == "s_hidden_features" else pad + 180
        track = 180 if style == "s_hidden_features" else width - pad - 180 - start
        for name, length, opacity in (("track", track, .25), ("progress", track * (index + 1) / total, 1)):
            objects.append({
                "type": "rect", "version": "6.0.0", "name": name, "id": name,
                "left": start, "top": footer + 16, "width": length, "height": 4,
                "opacity": opacity, "fill": accent, "selectable": False,
            })


def _mockup_layers(meta: dict, slide: dict, index: int, total: int, objects: list) -> None:
    """Threads 4:5 card: one claim, then a device mockup with the screenshot in the screen hole."""
    width, height = canvas_size(meta)
    pad = 72 if height >= width else 64
    pal, sizes = meta["palette"], meta["sizes"]
    body, display = (_font(meta["fonts"][name]) for name in ("body", "display"))
    ink, accent = pal["text"], pal["accent"]
    style = str(meta.get("style") or "")
    image = slide.get("imageUrl") if str(slide.get("mode")).upper() == "A" or slide.get("assetBg") else None
    if not isinstance(image, str) or not image.strip():
        image = None
    wide = width > height
    text_w = int((width - pad * 2) * (0.42 if wide else 1))
    heading = str(slide.get("heading") or "").strip()
    about = str(slide.get("about") or "").strip()
    href = _slide_url(slide)
    blocks = [("heading", heading, sizes["heading"])]
    if about:
        blocks.append(("paragraph", about, sizes["about"]))
    if href:
        blocks.append(("url", href, sizes["meta"]))
    text_top = pad + 64
    footer = 52
    text_budget = (height - text_top - pad - footer) * (0.88 if not image else (0.30 if not wide else 0.62))
    flow, block_h = _fit_blocks(blocks, text_w, max(120, text_budget), display)
    y = text_top if image else max(text_top, (height - block_h) / 2)
    heading_ink = accent if style == "s_dev_tools" else ink
    for role, value, size, advance in flow:
        if role == "heading":
            name, color, font, weight = "heading", heading_ink, display, "bold"
        elif role == "url":
            name, color, font, weight = "url", accent, body, "bold"
        else:
            name = "about"
            color = pal["secondary"] if style != "s_dev_tools" else ink
            font, weight = body, "normal"
        objects.append(_text_obj(
            value, pad, y, size, color, font,
            name=name, role=name, object_id=name,
            width=text_w, weight=weight,
        ))
        y += advance

    if image:
        filename = mockups.device_file(style, slide.get("device"))
        hole = mockups.screen_hole(filename) or {
            "x": 0.08, "y": 0.04, "width": 0.84, "height": 0.9,
            "naturalWidth": 900, "naturalHeight": 1800,
        }
        box_left = pad + text_w + 36 if wide else pad
        box_top = pad + 36 if wide else y + 28
        box_w = width - pad - box_left
        box_h = max(180, height - pad - footer - box_top)
        dev_w, dev_h = mockups.fit_contain(hole["naturalWidth"], hole["naturalHeight"], box_w, box_h)
        portrait = hole["naturalHeight"] > hole["naturalWidth"]
        if portrait and not wide:
            dev_w, dev_h = mockups.fit_contain(
                hole["naturalWidth"], hole["naturalHeight"], box_w * 0.78, box_h,
            )
        dev_left = box_left + (box_w - dev_w) / 2
        dev_top = box_top + (box_h - dev_h) / 2
        shot_left = dev_left + hole["x"] * dev_w
        shot_top = dev_top + hole["y"] * dev_h
        shot_w = hole["width"] * dev_w
        shot_h = hole["height"] * dev_h
        spec = json_spec(filename, image)
        objects.append({
            "type": "image", "version": "6.0.0", "src": image, "crossOrigin": "anonymous",
            "left": round(shot_left, 1), "top": round(shot_top, 1),
            "width": round(shot_w, 1), "height": round(shot_h, 1),
            "id": "screenshot", "name": "screenshot", "infinityLayerRole": "image",
            "infinityFitMode": "cover",
        })
        objects.append({
            "type": "image", "version": "6.0.0", "src": mockups.device_src(filename),
            "crossOrigin": "anonymous",
            "left": round(dev_left, 1), "top": round(dev_top, 1),
            "width": round(dev_w, 1), "height": round(dev_h, 1),
            "id": "mockup", "name": "mockup", "infinityLayerRole": "image",
            "infinityFitMode": "contain",
            "infinityInsertKind": "mockup",
            "infinityInsertSpec": spec,
        })

    category = str(slide.get("tag") or meta.get("theme") or meta.get("category") or "").strip()
    counter = f"{index + 1:02} / {total:02}"
    brand = meta.get("brand") if _flag(meta, "showBrand", "show_brand") else ""
    small = sizes["meta"]
    kicker_ink = accent if style == "s_resources" else pal["secondary"]
    if category:
        objects.append(_text_obj(category, pad, pad, small, kicker_ink, body,
                                 name="category", role="category", object_id="category", width=width / 2))
    if brand:
        objects.append(_text_obj(str(brand), width / 2, pad, small, ink, body,
                                 name="brand", role="brand", object_id="brand", width=width / 2 - pad))
        objects[-1]["textAlign"] = "right"
    if _flag(meta, "showCounter", "show_counter"):
        objects.append(_text_obj(counter, pad, height - pad - 28, small, pal["secondary"], body,
                                 name="page", role="page", object_id="page", width=width - pad * 2))
        objects[-1]["textAlign"] = "right"


def _logo_layers(meta: dict, slide: dict, index: int, total: int, objects: list) -> None:
    """Tool card: claim plus the official logo, without a device frame."""
    width, height = canvas_size(meta)
    pad = 72 if height >= width else 64
    pal, sizes = meta["palette"], meta["sizes"]
    body, display = (_font(meta["fonts"][name]) for name in ("body", "display"))
    ink, accent = pal["text"], pal["accent"]
    image = slide.get("imageUrl") if str(slide.get("mode")).upper() == "A" or slide.get("assetBg") else None
    if not isinstance(image, str) or not image.strip():
        image = None
    wide = width > height
    text_w = int((width - pad * 2) * (0.42 if wide else 1))
    heading = str(slide.get("heading") or "").strip()
    about = str(slide.get("about") or "").strip()
    href = _slide_url(slide)
    blocks = [("heading", heading, sizes["heading"])]
    if about:
        blocks.append(("paragraph", about, sizes["about"]))
    if href:
        blocks.append(("url", href, sizes["meta"]))
    text_top = pad + 64
    footer = 52
    text_budget = (height - text_top - pad - footer) * (0.88 if not image else (0.34 if not wide else 0.62))
    flow, block_h = _fit_blocks(blocks, text_w, max(120, text_budget), display)
    y = text_top if image else max(text_top, (height - block_h) / 2)
    for role, value, size, advance in flow:
        if role == "heading":
            name, color, font, weight = "heading", accent, display, "bold"
        elif role == "url":
            name, color, font, weight = "url", accent, body, "bold"
        else:
            name, color, font, weight = "about", ink, body, "normal"
        objects.append(_text_obj(
            value, pad, y, size, color, font,
            name=name, role=name, object_id=name,
            width=text_w, weight=weight,
        ))
        y += advance

    if image:
        box_left = pad + text_w + 36 if wide else pad
        box_top = pad + 36 if wide else y + 28
        box_w = width - pad - box_left
        box_h = max(180, height - pad - footer - box_top)
        side = min(box_w, box_h, 420 if not wide else 380)
        left = box_left + (box_w - side) / 2
        top = box_top + (box_h - side) / 2
        objects.append({
            "type": "image", "version": "6.0.0", "src": image, "crossOrigin": "anonymous",
            "left": round(left, 1), "top": round(top, 1),
            "width": round(side, 1), "height": round(side, 1),
            "id": "logo", "name": "logo", "infinityLayerRole": "image",
            "infinityFitMode": "contain",
        })

    category = str(slide.get("tag") or meta.get("theme") or meta.get("category") or "").strip()
    counter = f"{index + 1:02} / {total:02}"
    brand = meta.get("brand") if _flag(meta, "showBrand", "show_brand") else ""
    small = sizes["meta"]
    if category:
        objects.append(_text_obj(category, pad, pad, small, pal["secondary"], body,
                                 name="category", role="category", object_id="category", width=width / 2))
    if brand:
        objects.append(_text_obj(str(brand), width / 2, pad, small, ink, body,
                                 name="brand", role="brand", object_id="brand", width=width / 2 - pad))
        objects[-1]["textAlign"] = "right"
    if _flag(meta, "showCounter", "show_counter"):
        objects.append(_text_obj(counter, pad, height - pad - 28, small, pal["secondary"], body,
                                 name="page", role="page", object_id="page", width=width - pad * 2))
        objects[-1]["textAlign"] = "right"


def json_spec(filename: str, screenshot: str) -> str:
    return json.dumps({"mockupId": filename.removesuffix(".webp"), "screenshot": screenshot}, ensure_ascii=False)


def slide_to_fabric(meta: dict[str, Any], slide: dict[str, Any], index: int, total: int) -> dict[str, Any]:
    pal = meta["palette"]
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
            "name": "bg",
            "infinityLayerRole": "bg",
            "id": "bg",
        }
    ]

    style_id = str(meta.get("style") or "")
    if meta.get("frame") or style_id.startswith(("g_", "p_", "c_")):
        objects = frame_mod.slide_objects(meta, slide, index, total)
        frame_mod.assert_inside(objects, width, height)
    elif meta.get("style") in mockups.LOGO_STYLES:
        _logo_layers(meta, slide, index, total, objects)
    elif meta.get("style") in mockups.MOCKUP_STYLES:
        _mockup_layers(meta, slide, index, total, objects)
    else:
        _editorial_layers(meta, slide, index, total, objects)
    return {
        "version": "6.0.0",
        "objects": objects,
        "background": objects[0]["fill"],
        "width": width,
        "height": height,
        "slideIndex": index,
        "slideLabel": f"Frame {index + 1}",
    }


def build_fabric_doc(data: dict[str, Any]) -> dict[str, Any]:
    slides = data.get("slides") or []
    total = len(slides)
    meta = data["meta"]
    return {
        "meta": meta,
        "slides": [slide_to_fabric(meta, s, i, total) for i, s in enumerate(slides)],
    }

"""Carousel pins: find a filtered Are.na photo, then convert it into Fabric layers."""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import compose
import config
import llm
import media
import models
import search
from search import search_arena_for_images

_CHECK_SYSTEM = """Look at this image and decide if it can be a carousel background.
Return JSON only: {"ok": true}
ok is true only for a photograph or aesthetic visual: people, objects, places, textures, fashion, street, food, nature.
ok is false for a screenshot, UI, comments thread, book or magazine page, document, scan, PDF, poster, slide, or any picture whose main content is readable text.
"""

_CONVERT_SYSTEM = """You convert one found Pinterest-style photo into editable Fabric layers.
Return JSON only:
{
  "layout": "cover",
  "palette": {"bg":"#FFFFFF","text":"#000000","secondary":"#777777","accent":"#FF5C34"},
  "fonts": {"display":"PT Serif","body":"Manrope"},
  "groups": [
    {"id":"media","box":{"x":0.0,"y":0.0,"w":1.0,"h":1.0},"items":[{"kind":"image"}]},
    {"id":"copy","box":{"x":0.08,"y":0.62,"w":0.84,"h":0.28},"items":[
      {"kind":"heading","text":"<exact heading>","size":72,"align":"left"},
      {"kind":"body","text":"<exact body>","size":34,"align":"left"}
    ]}
  ]
}
Rules:
- Keep the exact heading and body given in the brief. Do not rewrite, translate, or shorten them. Never return an empty text item.
- The generated image is one media layer. Do not invent extra photos.
- Place the copy group only in the quiet area of this image. Never cover the face, product, or focal subject.
- Match THIS pin. Do not reuse the same text box on every slide.
- Boxes are fractions of the canvas, from 0 to 1. Keep text inside 6% margins.
- Fonts must be chosen from the allowed list. Display and body may differ.
- Heading size 64-112. Body size 36-44, regular weight, never bold. Text blocks stack and never overlap.
- Fonts are basic Cyrillic faces from the allowed list.
- Do not add kickers, captions, emoji, hashtags, or a lone leftover word. Keep the given heading and body only.
- Palette comes from the pin: background, type, secondary, accent. Type must contrast the area behind it.
- layout is one of: cover, split, stack, quote, close.
"""


def _image_url(result: dict[str, Any]) -> str:
    images = result.get("images") or []
    first = images[0] if images and isinstance(images[0], dict) else {}
    url = str(first.get("url") or "")
    if not url and first.get("b64_json"):
        url = "data:image/png;base64," + str(first.get("b64_json"))
    return url


def background_ok(url: str) -> bool:
    if not url:
        return False
    try:
        raw = llm.chat_json(
            system=_CHECK_SYSTEM,
            user=[
                {"type": "text", "text": "Can this image be a clean carousel background?"},
                {"type": "image_url", "image_url": {"url": url}},
            ],
            temperature=0.1,
            timeout=45,
            title="carousel-bg-check",
            model=models.for_task("vision"),
        )
    except Exception:
        return False
    return bool(raw.get("ok"))


def generate_background(prompt: str, photo_filter: dict[str, str], assets: list[str] | None = None) -> str:
    scene = (
        f"{prompt}. {photo_filter.get('query') or 'aesthetic photo'}. "
        "Pinterest-style vertical photograph for a carousel background. "
        "Real subject, tactile light, quiet area for later type. "
        "No text, no letters, no words, no captions, no logos, no watermarks, no screenshots, no book pages, no UI."
    )[:1800]
    try:
        result = media.generate_image(
            scene,
            model=models.image_for("carousel"),
            aspect_ratio=compose.aspect_for("carousel"),
            references=[item for item in (assets or []) if item][:4],
            resolution="2K",
        )
    except Exception:
        return ""
    return _image_url(result)


def _claim(url: str, used: set[str], lock: threading.Lock) -> bool:
    if not url:
        return False
    with lock:
        if url in used:
            return False
        used.add(url)
        return True


def photo_led(slide: dict[str, Any]) -> bool:
    for group in slide.get("groups") or []:
        if not any(item.get("kind") == "image" for item in group.get("items") or []):
            continue
        box = group.get("box") or {}
        try:
            area = float(box.get("w") or 0) * float(box.get("h") or 0)
        except (TypeError, ValueError):
            area = 0.0
        if area >= 0.75:
            return True
    return False


def _pin_slide(slide: dict[str, Any], index: int, url: str, prompt: str, chosen: dict[str, str]) -> dict[str, Any]:
    image_prompt = f"{prompt} {chosen['query']}".strip()
    groups = []
    placed = False
    for group in slide.get("groups") or []:
        items = []
        for item in group.get("items") or []:
            next_item = dict(item)
            if not placed and next_item.get("kind") == "image":
                next_item["src"] = url
                next_item["prompt"] = image_prompt
                placed = True
            items.append(next_item)
        groups.append({**group, "items": items})
    if not placed:
        layout = str(slide.get("layout") or "cover")
        box = {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0} if layout in {"cover", "fullbleed"} else {"x": 0.08, "y": 0.12, "w": 0.84, "h": 0.4}
        groups.insert(0, {
            "id": "media",
            "box": box,
            "items": [{"kind": "image", "src": url, "prompt": image_prompt, "text": "", "about": "", "size": 28, "align": "left", "weight": "normal", "font": "body", "color": ""}],
        })
    return compose.normalize_slide({**slide, "groups": groups, "imageUrl": url, "imagePrompt": prompt}, index, "carousel")


def wants_image(slide: dict[str, Any]) -> bool:
    if str(slide.get("imageUrl") or slide.get("imagePrompt") or "").strip():
        return True
    return any(
        str(group.get("id") or "").startswith("media")
        or any(item.get("kind") == "image" for item in group.get("items") or [])
        for group in slide.get("groups") or []
    )


def search_pins(
    slides: list[dict[str, Any]],
    *,
    topic: str,
    photo_filter: str | None = None,
    assets: list[str] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    chosen = search.pick_photo_filter(photo_filter)
    if not any(wants_image(slide) for slide in slides):
        return slides, chosen
    token = config.require_env("ARENA_TOKEN")
    used: set[str] = set()
    lock = threading.Lock()

    want = max(6, len(slides))

    def pick(prompt: str, heading: str) -> str:
        for _attempt in range(2):
            with lock:
                exclude = set(used)
            found = search_arena_for_images(
                topic,
                want,
                bearer_token=token,
                photo_kind=chosen["id"],
                image_prompt=prompt,
                heading=heading,
                exclude_urls=exclude,
            )
            for candidate in found:
                if not _claim(candidate, used, lock):
                    continue
                if background_ok(candidate):
                    return candidate
        return ""

    def one(pair: tuple[int, dict[str, Any]]) -> dict[str, Any]:
        index, slide = pair
        if not wants_image(slide):
            return slide
        prompt = str(slide.get("imagePrompt") or slide.get("heading") or topic).strip() or topic
        url = pick(prompt, str(slide.get("heading") or ""))
        if not url:
            url = generate_background(prompt, chosen, assets)
        if not url:
            url = generate_background(prompt, chosen, assets)
        if url:
            _claim(url, used, lock)
        return _pin_slide(slide, index, url, prompt, chosen)

    workers = min(6, max(1, len(slides)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        out = list(pool.map(one, list(enumerate(slides))))
    return out, chosen


def _fallback_slide(slide: dict[str, Any], index: int) -> dict[str, Any]:
    url = str(slide.get("imageUrl") or "")
    prompt = str(slide.get("imagePrompt") or "")
    copy_items = [item for group in slide.get("groups") or [] for item in group.get("items") or [] if item.get("kind") != "image"]
    quiet_top = index % 2 == 1
    groups = [
        {"id": "media", "box": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}, "items": [{"kind": "image", "src": url, "prompt": prompt}]},
        {"id": "copy", "box": {"x": 0.08, "y": 0.08 if quiet_top else 0.62, "w": 0.84, "h": 0.28}, "items": copy_items},
    ]
    return compose.normalize_slide({**slide, "groups": groups, "imageUrl": url, "imagePrompt": prompt}, index, "carousel")


def convert_pin(slide: dict[str, Any], *, language: str, index: int, total: int) -> dict[str, Any]:
    url = str(slide.get("imageUrl") or "")
    if not url:
        return _fallback_slide(slide, index)
    heading = str(slide.get("heading") or "")
    about = str(slide.get("about") or "")
    try:
        raw = llm.chat_json(
            system=_CONVERT_SYSTEM + "\nAllowed fonts: " + ", ".join(compose.FONTS),
            user=[
                {
                    "type": "text",
                    "text": (
                        f"Language: {language}\nSlide {index + 1} of {total}\n"
                        f"Exact heading: {heading}\nExact body: {about or '-'}\n"
                        "Convert this pin into Fabric groups."
                    ),
                },
                {"type": "image_url", "image_url": {"url": url}},
            ],
            temperature=0.3,
            timeout=90,
            title="carousel-pin-convert",
            model=models.for_task("vision"),
        )
    except Exception:
        return _fallback_slide(slide, index)
    groups = []
    for group in raw.get("groups") or []:
        if not isinstance(group, dict):
            continue
        items = []
        for item in group.get("items") or []:
            if not isinstance(item, dict):
                continue
            next_item = dict(item)
            if next_item.get("kind") == "image" or group.get("id") == "media":
                next_item = {"kind": "image", "src": url, "prompt": slide.get("imagePrompt") or ""}
            items.append(next_item)
        if items:
            groups.append({"id": group.get("id") or f"group-{len(groups) + 1}", "box": group.get("box"), "items": items})
    if not any(item.get("kind") == "image" for group in groups for item in group.get("items") or []):
        groups.insert(0, {"id": "media", "box": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}, "items": [{"kind": "image", "src": url, "prompt": slide.get("imagePrompt") or ""}]})
    text_groups = [group for group in groups if group.get("id") != "media"]
    texts = [item for group in text_groups for item in group.get("items") or [] if item.get("kind") != "image"]
    if heading:
        heading_item = next((item for item in texts if item.get("kind") == "heading"), None)
        if heading_item:
            heading_item["text"] = heading
        elif text_groups:
            text_groups[0].setdefault("items", []).insert(0, {"kind": "heading", "text": heading, "size": 64})
        else:
            groups.append({"id": "heading", "box": {"x": 0.08, "y": 0.62, "w": 0.84, "h": 0.28}, "items": [{"kind": "heading", "text": heading, "size": 64}]})
            text_groups = [groups[-1]]
    if about:
        body_item = next((item for item in texts if item.get("kind") in {"body", "list", "quote"}), None)
        if body_item:
            body_item["text"] = about
        elif text_groups:
            text_groups[-1].setdefault("items", []).append({"kind": "body", "text": about, "size": 42})
        else:
            groups.append({"id": "paragraph", "box": {"x": 0.08, "y": 0.72, "w": 0.84, "h": 0.2}, "items": [{"kind": "body", "text": about, "size": 42}]})
    converted = compose.normalize_slide(
        {**slide, "layout": raw.get("layout") or slide.get("layout") or "cover", "groups": groups or slide.get("groups"), "imageUrl": url},
        index,
        "carousel",
    )
    converted["palette"] = raw.get("palette") if isinstance(raw.get("palette"), dict) else {}
    converted["fonts"] = raw.get("fonts") if isinstance(raw.get("fonts"), dict) else {}
    return converted


def convert_pins(slides: list[dict[str, Any]], *, language: str) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    total = len(slides)

    def one(pair: tuple[int, dict[str, Any]]) -> dict[str, Any]:
        index, slide = pair
        if not str(slide.get("imageUrl") or "").strip() or not photo_led(slide):
            return slide
        return convert_pin(slide, language=language, index=index, total=total)

    workers = min(6, max(1, total))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        converted = list(pool.map(one, list(enumerate(slides))))
    palette: dict[str, Any] = {}
    fonts: dict[str, Any] = {}
    cleaned = []
    for slide in converted:
        if not palette and isinstance(slide.get("palette"), dict):
            palette = dict(slide.get("palette") or {})
        if not fonts and isinstance(slide.get("fonts"), dict):
            fonts = dict(slide.get("fonts") or {})
        cleaned.append({key: value for key, value in slide.items() if key not in {"palette", "fonts"}})
    return cleaned, palette, fonts

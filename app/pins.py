"""Carousel pins: generate a unique Pinterest image, then convert it into Fabric layers."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

import compose
import llm
import media
import models

_PIN_RULES = """Create one vertical Pinterest pin, 3:4, save-worthy, 2026 feed aesthetic.
Look: editorial, tactile, photographic or graphic-poster, unique to this slide. Not a PowerPoint card, not a UI mockup, not a template with empty boxes.
Each slide in the carousel must look different: change crop, camera distance, color field, and where the quiet area sits.
The subject is real and specific to the brief. No generic stock smile, no collage of random icons.
Leave one quiet region for later typography: top band, lower third, or a side column. The quiet region stays calm enough for large type.
Fill the frame. No large empty unused canvas, no tiny centered object floating in a void.
No text, no letters, no words, no numbers, no captions, no logos, no watermarks, no UI, no stickers with writing.
"""

_CONVERT_SYSTEM = """You convert one generated Pinterest pin into editable Fabric layers.
Return JSON only:
{
  "layout": "cover",
  "palette": {"bg":"#F4F1EA","text":"#171717","secondary":"#6B6560","accent":"#C4531A"},
  "fonts": {"display":"Playfair Display","body":"Manrope"},
  "groups": [
    {"id":"media","box":{"x":0.0,"y":0.0,"w":1.0,"h":1.0},"items":[{"kind":"image"}]},
    {"id":"copy","box":{"x":0.08,"y":0.62,"w":0.84,"h":0.28},"items":[
      {"kind":"heading","text":"","size":64,"align":"left"},
      {"kind":"body","text":"","size":28,"align":"left"}
    ]}
  ]
}
Rules:
- Keep the exact heading and body given in the brief. Do not rewrite, translate, or shorten them.
- The generated image is one media layer. Do not invent extra photos.
- Place the copy group only in the quiet area of this image. Never cover the face, product, or focal subject.
- Match THIS pin. Do not reuse the same text box on every slide.
- Boxes are fractions of the canvas, from 0 to 1. Keep text inside 6% margins.
- Fonts must be chosen from the allowed list. Display and body may differ.
- Heading size 52-76. Body size 26-34. Text blocks stack and never overlap.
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


def pin_prompt(slide: dict[str, Any], *, topic: str, index: int, total: int) -> str:
    quiet = ("lower third", "top band", "left column", "right column")[index % 4]
    heading = str(slide.get("heading") or "").strip()
    about = str(slide.get("about") or slide.get("imagePrompt") or "").strip()
    subject = str(slide.get("imagePrompt") or heading or topic).strip() or topic
    return (
        f"{_PIN_RULES}\n"
        f"Slide {index + 1} of {total}.\n"
        f"Brief: {topic}.\n"
        f"Subject: {subject}.\n"
        f"Slide idea: {heading}. {about}\n"
        f"Quiet area for type: {quiet}.\n"
        "No text, no letters, no words, no captions, no logos, no watermarks."
    )[:1800]


def generate_pins(slides: list[dict[str, Any]], *, topic: str, assets: list[str]) -> list[dict[str, Any]]:
    refs = [item for item in assets if item][:4]
    total = len(slides)

    def one(pair: tuple[int, dict[str, Any]]) -> tuple[int, str, str]:
        index, slide = pair
        prompt = pin_prompt(slide, topic=topic, index=index, total=total)
        try:
            result = media.generate_image(
                prompt,
                model=models.image_for("carousel"),
                aspect_ratio=compose.aspect_for("carousel"),
                references=refs,
                resolution="2K",
            )
        except Exception:
            return index, "", prompt
        return index, _image_url(result), prompt

    workers = min(3, max(1, total))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rendered = list(pool.map(one, list(enumerate(slides))))
    out = []
    for index, slide in enumerate(slides):
        url = next((item[1] for item in rendered if item[0] == index), "")
        prompt = next((item[2] for item in rendered if item[0] == index), str(slide.get("imagePrompt") or topic))
        groups = [
            {
                "id": "media",
                "box": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0},
                "items": [{"kind": "image", "src": url, "prompt": prompt, "text": "", "about": "", "size": 28, "align": "left", "weight": "normal", "font": "body", "color": ""}],
            },
            {
                "id": "copy",
                "box": {"x": 0.08, "y": 0.62, "w": 0.84, "h": 0.28},
                "items": [item for group in slide.get("groups") or [] for item in group.get("items") or [] if item.get("kind") != "image"],
            },
        ]
        if not groups[1]["items"]:
            heading = str(slide.get("heading") or "").strip()
            about = str(slide.get("about") or "").strip()
            items = []
            if heading:
                items.append({"kind": "heading", "text": heading, "size": 64, "align": "left", "weight": "bold", "font": "display", "prompt": "", "src": "", "about": "", "color": ""})
            if about:
                items.append({"kind": "body", "text": about, "size": 28, "align": "left", "weight": "normal", "font": "body", "prompt": "", "src": "", "about": "", "color": ""})
            groups[1]["items"] = items
        out.append(compose.normalize_slide({**slide, "layout": slide.get("layout") or "cover", "groups": groups, "imageUrl": url, "imagePrompt": prompt}, index, "carousel"))
    return out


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
    copy = next((group for group in groups if group.get("id") == "copy"), None)
    if copy:
        texts = [item for item in copy.get("items") or [] if item.get("kind") != "image"]
        if heading and not any(item.get("kind") == "heading" for item in texts):
            texts.insert(0, {"kind": "heading", "text": heading, "size": 64})
        if about and not any(item.get("kind") == "body" for item in texts):
            texts.append({"kind": "body", "text": about, "size": 28})
        for item in texts:
            if item.get("kind") == "heading" and heading:
                item["text"] = heading
            if item.get("kind") == "body" and about:
                item["text"] = about
        copy["items"] = texts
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
        return convert_pin(slide, language=language, index=index, total=total)

    workers = min(3, max(1, total))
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

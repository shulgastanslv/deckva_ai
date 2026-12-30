"""Find or generate separate slide objects. Search first, generate only missing pieces."""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import compose
import config
import media
import models
from search import search_arena_for_images


def fill_objects(
    slides: list[dict[str, Any]],
    *,
    topic: str,
    fmt: str,
    assets: list[str] | None = None,
) -> list[dict[str, Any]]:
    pending_assets = [item for item in (assets or []) if item]
    used: set[str] = set()
    jobs: list[tuple[int, int, int]] = []
    out = _clone(slides)
    asset_cursor = 0
    for slide_index, slide in enumerate(out):
        for group_index, group in enumerate(slide.get("groups") or []):
            for item_index, item in enumerate(group.get("items") or []):
                if item.get("kind") not in {"image", "illustration"}:
                    continue
                src = str(item.get("src") or "").strip()
                if src:
                    used.add(src)
                    continue
                if item.get("kind") == "image" and asset_cursor < len(pending_assets):
                    item["src"] = pending_assets[asset_cursor]
                    used.add(pending_assets[asset_cursor])
                    asset_cursor += 1
                    continue
                jobs.append((slide_index, group_index, item_index))
    if not jobs:
        return [_stamp(slide, index, fmt) for index, slide in enumerate(out)]

    lock = threading.Lock()

    def one(job: tuple[int, int, int]) -> tuple[int, int, int, str]:
        slide_index, group_index, item_index = job
        item = out[slide_index]["groups"][group_index]["items"][item_index]
        heading = str(out[slide_index].get("heading") or "")
        prompt = str(item.get("prompt") or heading or topic).strip() or topic
        illustration = item.get("kind") == "illustration"
        url = "" if illustration else _search_one(topic, heading, prompt, used, lock)
        if not url:
            url = _generate_one(prompt, fmt, topic, illustration=illustration)
        if url:
            with lock:
                used.add(url)
        return slide_index, group_index, item_index, url

    workers = min(6, max(1, len(jobs)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        filled = list(pool.map(one, jobs))
    for slide_index, group_index, item_index, url in filled:
        if not url:
            continue
        out[slide_index]["groups"][group_index]["items"][item_index]["src"] = url
    return [_stamp(slide, index, fmt) for index, slide in enumerate(out)]


def _clone(slides: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {**slide, "groups": [{**group, "items": [dict(item) for item in group.get("items") or []]} for group in slide.get("groups") or []]}
        for slide in slides
    ]


def _stamp(slide: dict[str, Any], index: int, fmt: str) -> dict[str, Any]:
    normalized = compose.normalize_slide(slide, index, fmt)
    media = [item for group in normalized.get("groups") or [] for item in group.get("items") or [] if item.get("kind") in {"image", "illustration"}]
    photo = next((item for item in media if item.get("kind") == "image" and item.get("src")), None)
    fallback = next((item for item in media if item.get("src")), None)
    chosen = photo or fallback
    image = (chosen or {}).get("src") or ""
    prompt = next((item.get("prompt") for item in media if item.get("kind") == "image"), "") or next((item.get("prompt") for item in media), "")
    normalized["imageUrl"] = image or ""
    normalized["imagePrompt"] = prompt or ""
    return normalized


def _search_one(topic: str, heading: str, prompt: str, used: set[str], lock: threading.Lock) -> str:
    token = config.optional_env("ARENA_TOKEN")
    if not token:
        return ""
    with lock:
        exclude = set(used)
    try:
        found = search_arena_for_images(
            topic,
            6,
            bearer_token=token,
            image_prompt=prompt,
            heading=heading,
            exclude_urls=exclude,
        )
    except Exception:
        return ""
    for url in found:
        with lock:
            if url in used:
                continue
            used.add(url)
            return url
    return ""


def _generate_one(prompt: str, fmt: str, topic: str, *, illustration: bool = False) -> str:
    if illustration:
        scene = (
            f"{prompt or topic}. Isolated Pinterest Style filler object: arrow, doodle, sticker, or small illustration. "
            "One object only, plain clean background, no text, no letters, no words, no captions, no logos, no watermarks."
        )[:1800]
        aspect = "1:1"
    else:
        scene = (
            f"{prompt or topic}. Isolated object or photograph for a designed slide. "
            "Show the real subject. No text, no letters, no words, no captions, no logos, no watermarks."
        )[:1800]
        aspect = compose.aspect_for(fmt)
    try:
        result = media.generate_image(
            scene,
            model=models.image_for(fmt),
            aspect_ratio=aspect,
            resolution="1K",
        )
    except Exception:
        return ""
    images = result.get("images") or []
    first = images[0] if images and isinstance(images[0], dict) else {}
    url = str(first.get("url") or "")
    if not url and first.get("b64_json"):
        url = "data:image/png;base64," + str(first.get("b64_json"))
    return url

"""Generate finished frames: Astra plans, GPT Image draws, Seedream and Seedance make media."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

import brief as brief_mod
import language as language_mod
import llm
import media
import models
import overlay
import plain
import theory
import vision

_MAX_FRAMES = 8
_REEL_FRAMES = 4


def visual(
    fmt: str,
    topic: str,
    answers: list[str],
    assets: list[str],
    language: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    plan = _plan_frames(fmt, topic, answers, assets, language, payload)
    frames = plan["frames"]
    aspect = _aspect(fmt, payload)
    model = models.image_for(fmt)
    rendered = _draw(frames, model=model, aspect=aspect, references=_refs(assets, payload))
    composed = overlay.compose(
        fmt,
        rendered,
        title=str(plan.get("title") or topic[:80]),
        language=language,
        brand=str(payload.get("brand") or "") or None,
    )
    return {
        "format": fmt,
        "language": language,
        "content": {
            "meta": {**composed["meta"], "model": model},
            "title": plan.get("title") or "",
            "frames": composed["frames"],
            "slides": composed["slides"],
        },
        "fabric": composed["fabric"],
        "html": [item.get("html") or "" for item in composed["frames"]],
        "media": {
            "kind": "image",
            "model": model,
            "images": [{"url": item.get("url"), "prompt": item.get("prompt")} for item in rendered],
        },
        "canvas": {"format": composed["canvas"]},
        "brief": {"answers": answers},
    }


def photo(
    topic: str,
    answers: list[str],
    assets: list[str],
    language: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    plan = llm.chat_json(
        system=(
            "Write one image prompt for Seedream. Return JSON only: "
            '{"prompt":"","caption":""}. '
            "Use only facts from the brief. The prompt is in English. "
            "The caption is in the request language."
        ),
        user=_brief_blob(topic, answers, assets, language, "image"),
        temperature=0.4,
        timeout=60,
        title="agent-image",
    )
    prompt = str(plan.get("prompt") or topic).strip()
    media_result = media.generate_image(
        prompt,
        model=models.for_task("image"),
        aspect_ratio=str(payload.get("aspect_ratio") or "3:4"),
        resolution="2K",
        references=_refs(assets, payload),
    )
    return {
        "format": "image",
        "language": language,
        "content": {
            "meta": {"title": plan.get("caption") or topic[:80], "language": language, "format": "image"},
            "prompt": prompt,
            "caption": plan.get("caption") or "",
        },
        "media": media_result,
        "brief": {"answers": answers},
    }


def clip(
    topic: str,
    answers: list[str],
    assets: list[str],
    language: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    plan = llm.chat_json(
        system=(
            "Write one Seedance video prompt. Return JSON only: "
            '{"prompt":"","caption":"","duration":5}. '
            "Use only facts from the brief. The prompt is in English. "
            "The caption is in the request language."
        ),
        user=_brief_blob(topic, answers, assets, language, "video"),
        temperature=0.4,
        timeout=60,
        title="agent-video",
    )
    prompt = str(plan.get("prompt") or topic).strip()
    duration = int(payload.get("duration") or plan.get("duration") or 5)
    media_result = media.submit_video(
        prompt,
        model=models.for_task("video"),
        duration=duration,
        aspect_ratio=str(payload.get("aspect_ratio") or "9:16"),
        resolution=str(payload.get("resolution") or "720p"),
    )
    return {
        "format": "video",
        "language": language,
        "content": {
            "meta": {"title": plan.get("caption") or topic[:80], "language": language, "format": "video"},
            "prompt": prompt,
            "caption": plan.get("caption") or "",
            "duration": duration,
        },
        "media": media_result,
        "brief": {"answers": answers},
    }


def _plan_frames(
    fmt: str,
    topic: str,
    answers: list[str],
    assets: list[str],
    language: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    locked = brief_mod.lock(topic, slides_count=int(payload.get("slides_count") or 0) or None)
    count = _frame_count(fmt, payload, locked)
    notes = vision.inspect_images(assets, topic=topic, language=language) if assets else {}
    data = llm.chat_json(
        system=(
            "You are a designer, not a template picker. Invent a unique visual direction for this brief. "
            "Return JSON only: "
            '{"title":"","artDirection":"","palette":{"bg":"#111111","text":"#F7F5F0","secondary":"#D9D3C7","accent":"#E8FF47","surface":"#1C1C1C"},'
            '"displayFont":"","bodyFont":"","frames":[{"text":"","about":"","prompt":"",'
            '"design":{"textX":0.08,"textY":0.62,"textW":0.7,"align":"left",'
            '"image":{"x":0,"y":0,"w":1,"h":1},"panel":{"show":false,"x":0,"y":0.55,"w":1,"h":0.4,"opacity":0.7},'
            '"scrim":0.3,"accentBar":true,"headingSize":56,"aboutSize":28}}]}. '
            f"Return exactly {count} frames. "
            "Keep one palette and one font pair for the whole set, but give each frame its own composition. "
            "Do not repeat the same text position on every frame. "
            "An ad, a presentation, and a reel must not share one layout. "
            "text and about are HTML copy in the request language. "
            "prompt is an English picture prompt with no letters. Say where the picture should leave empty space for the HTML text. "
            f"displayFont and bodyFont must be chosen from: {', '.join(overlay.fonts_for(language))}. "
            "Use only facts from the brief. If the user wrote slide text, keep that wording. "
            "Do not use long dashes."
        ),
        user=(
            _brief_blob(topic, answers, assets, language, fmt)
            + f"\nFrames: {count}\n"
            + f"Locked slides: {locked.get('slides') or []}\n"
            + f"Vision notes: {notes.get('notes') or '-'}\n"
            + f"Theory:\n{theory.notes_for('creative' if fmt == 'ad' else 'presentation' if fmt == 'presentation' else 'shared')}"
        ),
        temperature=0.4,
        timeout=90,
        title="astra-frames",
        model=models.for_task("astra"),
    )
    frames = _normalize_frames(data, count, locked, language)
    return {"title": str(data.get("title") or "").strip(), "frames": frames}


def _normalize_frames(plan: dict[str, Any], count: int, locked: dict[str, Any], language: str) -> list[dict[str, Any]]:
    raw = plan.get("frames")
    items = [item for item in (raw or []) if isinstance(item, dict)]
    shared = {
        "direction": plan.get("artDirection") or "",
        "palette": plan.get("palette") if isinstance(plan.get("palette"), dict) else {},
        "displayFont": plan.get("displayFont") or "",
        "bodyFont": plan.get("bodyFont") or "",
    }
    locked_slides = list(locked.get("slides") or [])
    frames: list[dict[str, str]] = []
    for index in range(count):
        item = items[index] if index < len(items) else {}
        text = str(item.get("text") or item.get("heading") or "").strip()
        about = str(item.get("about") or "").strip()
        locked_here = index < len(locked_slides)
        if locked_here:
            text = str(locked_slides[index].get("heading") or text).strip()
            about = str(locked_slides[index].get("about") or about).strip()
        elif text or about:
            text = plain.plainify(text, "ru")
            about = plain.plainify(about, "ru")
        design_raw = item.get("design") if isinstance(item.get("design"), dict) else {}
        design = overlay.normalize_design({**shared, **design_raw, "direction": shared["direction"]}, language)
        prompt = str(item.get("prompt") or "").strip() or "Editorial photograph composed around empty space."
        side = "left" if design["textX"] < 0.34 else "right" if design["textX"] > 0.5 else "center"
        vertical = "top" if design["textY"] < 0.34 else "bottom" if design["textY"] > 0.55 else "middle"
        prompt = (
            f"{prompt}\nArt direction: {design['direction'] or 'unique editorial design'}. "
            f"Leave the {vertical} {side} area visually quiet for a headline. "
            "No text, no letters, no words, no captions, no logos, no watermarks."
        )
        frames.append({"text": text[:180], "about": about[:400], "prompt": prompt[:2000], "design": design})
    return frames


def _draw(
    frames: list[dict[str, str]],
    *,
    model: str,
    aspect: str,
    references: list[str],
) -> list[dict[str, str]]:
    def one(frame: dict[str, str]) -> dict[str, str]:
        result = media.generate_image(
            frame["prompt"],
            model=model,
            aspect_ratio=aspect,
            references=references,
            quality="high",
        )
        images = result.get("images") or []
        first = images[0] if images and isinstance(images[0], dict) else {}
        url = str(first.get("url") or first.get("b64_json") or "")
        return {**frame, "url": url}

    workers = min(3, max(1, len(frames)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(one, frames))


def _frame_count(fmt: str, payload: dict[str, Any], locked: dict[str, Any]) -> int:
    if fmt == "ad":
        return 1
    if fmt == "reel":
        return _REEL_FRAMES
    wanted = locked.get("slides_count") or payload.get("slides_count") or 6
    return max(1, min(_MAX_FRAMES, int(wanted)))


def _aspect(fmt: str, payload: dict[str, Any]) -> str:
    requested = str(payload.get("aspect_ratio") or "").strip()
    if requested:
        return requested
    if fmt == "presentation":
        return "16:9"
    if fmt == "reel":
        return "9:16"
    return "1:1"


def _refs(assets: list[str], payload: dict[str, Any]) -> list[str]:
    refs: list[str] = []
    for item in [*(assets or []), *(payload.get("references") or [])]:
        if isinstance(item, str) and item.strip() and item not in refs:
            refs.append(item.strip())
        if len(refs) >= 4:
            break
    return refs


def _brief_blob(topic: str, answers: list[str], assets: list[str], language: str, fmt: str) -> str:
    return (
        f"Format: {fmt}\nLanguage: {language} ({language_mod.language_name(language)})\n"
        f"Brief:\n{topic}\n"
        f"Answers:\n" + ("\n".join(answers) if answers else "- none") + "\n"
        f"User images: {len(assets)}"
    )

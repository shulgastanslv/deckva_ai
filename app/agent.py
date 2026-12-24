"""One brief in, layered Fabric slides out."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

import analyze as analyze_mod
import brief as brief_mod
import compose
import intake
import llm
import media
import models
import orchestrator

_MAX_SLIDES = 12


def analyze(payload: dict[str, Any]) -> dict[str, Any]:
    prepared = intake.prepare(payload)
    if prepared.can_generate_now(payload.get("answers")):
        ready = analyze_mod.ready(prepared.language, prepared.answers)
        ready["language"] = prepared.language
        ready["format"] = prepared.fmt
        ready["extracted"] = prepared.payload.get("extracted")
        ready["sources"] = prepared.payload.get("sources")
        ready["suggested_formats"] = prepared.payload.get("suggested_formats")
        return ready
    result = analyze_mod.analyze(
        prepared.topic,
        language=prepared.language,
        answers=prepared.answers,
        context=prepared.topic,
    )
    result["language"] = prepared.language
    result["format"] = prepared.fmt
    result["extracted"] = prepared.payload.get("extracted")
    result["sources"] = prepared.payload.get("sources")
    result["suggested_formats"] = prepared.payload.get("suggested_formats")
    return result


def produce(payload: dict[str, Any]) -> dict[str, Any]:
    prepared = intake.prepare(payload)
    fmt = prepared.fmt
    if fmt == "text":
        result = _text(prepared)
    elif fmt == "image":
        result = _image(prepared)
    elif fmt == "video":
        result = _video(prepared)
    else:
        result = _visual(prepared, "carousel" if fmt not in compose.CANVAS_FOR else fmt)
    result["extracted"] = prepared.payload.get("extracted")
    result["sources"] = {
        "files": (prepared.payload.get("sources") or {}).get("files") or [],
        "facts": (prepared.payload.get("sources") or {}).get("facts") or [],
    }
    result["suggested_formats"] = prepared.payload.get("suggested_formats")
    result["assist"] = _assist(result.get("content") or {}, prepared.language, str(result.get("format") or fmt))
    return result


def _visual(prepared: intake.Prepared, fmt: str) -> dict[str, Any]:
    payload = prepared.payload
    locked = brief_mod.lock(prepared.topic, slides_count=int(payload.get("slides_count") or 0) or None)
    count = _slide_count(fmt, payload, locked)
    brand = str(payload.get("brand") or "").strip() or None
    style_name = str(payload.get("style_name") or "").strip() or None
    design = orchestrator.plan_design(
        topic=prepared.topic,
        answers=prepared.answers,
        assets=prepared.assets,
        language=prepared.language,
        fmt=fmt,
        slides_count=count,
        style_name=style_name,
        brand=brand,
    )
    design = orchestrator.write_groups(
        design,
        topic=prepared.topic,
        answers=prepared.answers,
        assets=prepared.assets,
        language=prepared.language,
        fmt=fmt,
        brand=brand,
    )
    design["slides"] = _lock_copy(design["slides"], locked, fmt)
    design["slides"] = _attach_user_images(design["slides"], prepared.assets)
    design["slides"] = _render_images(design["slides"], fmt, prepared.assets)
    try:
        design = orchestrator.place_text(design, language=prepared.language, fmt=fmt)
    except Exception:
        pass
    design["slides"] = _lock_copy(design["slides"], locked, fmt)
    meta = {
        "title": design.get("title") or prepared.topic[:80],
        "language": prepared.language,
        "brand": brand or "",
        "showBrand": bool(brand),
        "palette": design["palette"],
        "fonts": design["fonts"],
        "format": fmt,
        "style": style_name or "custom",
        "direction": design.get("direction") or "",
        "model": models.image_for(fmt),
    }
    fabric = compose.build_fabric(meta, design["slides"])
    slides = [
        {
            "heading": slide.get("heading") or "",
            "about": slide.get("about") or "",
            "imageUrl": slide.get("imageUrl") or None,
            "imagePrompt": slide.get("imagePrompt") or "",
            "layout": slide.get("layout"),
            "groups": slide.get("groups") or [],
        }
        for slide in design["slides"]
    ]
    return {
        "format": fmt,
        "language": prepared.language,
        "style": meta["style"],
        "brand": brand,
        "content": {"meta": fabric["meta"], "title": meta["title"], "slides": slides},
        "fabric": fabric,
        "canvas": {"format": compose.canvas_id(fmt)},
        "media": {
            "kind": "image",
            "model": models.image_for(fmt),
            "images": [{"url": slide.get("imageUrl"), "prompt": slide.get("imagePrompt")} for slide in slides if slide.get("imageUrl")],
        },
        "brief": {"answers": prepared.answers},
    }


def _text(prepared: intake.Prepared) -> dict[str, Any]:
    plan = llm.chat_json(
        system=(
            "Write a social post. Return JSON only: "
            '{"title":"","hook":"","body":"","cta":"","hashtags":[]}. '
            "Use only facts from the brief. Write in the request language."
        ),
        user=f"Language: {prepared.language}\nBrief:\n{prepared.topic}\nAnswers:\n" + ("\n".join(prepared.answers) or "- none"),
        temperature=0.45,
        timeout=90,
        title="agent-text",
    )
    content = {
        "meta": {"title": plan.get("title") or prepared.topic[:80], "language": prepared.language, "format": "text"},
        "title": plan.get("title") or "",
        "hook": plan.get("hook") or "",
        "body": plan.get("body") or "",
        "cta": plan.get("cta") or "",
        "hashtags": plan.get("hashtags") or [],
    }
    return {"format": "text", "language": prepared.language, "content": content, "brief": {"answers": prepared.answers}}


def _image(prepared: intake.Prepared) -> dict[str, Any]:
    plan = llm.chat_json(
        system=(
            "Write one image prompt for Nano Banana. Return JSON only: "
            '{"prompt":"","caption":""}. The prompt is English and must not ask for letters or captions. '
            "The caption is in the request language."
        ),
        user=f"Language: {prepared.language}\nBrief:\n{prepared.topic}",
        temperature=0.4,
        timeout=60,
        title="agent-image",
    )
    prompt = _photo_prompt(str(plan.get("prompt") or prepared.topic), prepared.topic)
    media_result = media.generate_image(
        prompt,
        model=models.for_task("image"),
        aspect_ratio=str(prepared.payload.get("aspect_ratio") or "3:4"),
        resolution="2K",
        references=_refs(prepared),
    )
    return {
        "format": "image",
        "language": prepared.language,
        "content": {
            "meta": {"title": plan.get("caption") or prepared.topic[:80], "language": prepared.language, "format": "image"},
            "prompt": prompt,
            "caption": plan.get("caption") or "",
        },
        "media": media_result,
        "brief": {"answers": prepared.answers},
    }


def _video(prepared: intake.Prepared) -> dict[str, Any]:
    plan = llm.chat_json(
        system=(
            "Write one Seedance video prompt. Return JSON only: "
            '{"prompt":"","caption":"","duration":5}. The prompt is English and must not ask for on-screen text. '
            "The caption is in the request language."
        ),
        user=f"Language: {prepared.language}\nBrief:\n{prepared.topic}",
        temperature=0.4,
        timeout=60,
        title="agent-video",
    )
    prompt = str(plan.get("prompt") or prepared.topic).strip()
    duration = int(prepared.payload.get("duration") or plan.get("duration") or 5)
    media_result = media.submit_video(
        prompt,
        model=models.for_task("video"),
        duration=duration,
        aspect_ratio=str(prepared.payload.get("aspect_ratio") or "9:16"),
        resolution=str(prepared.payload.get("resolution") or "720p"),
    )
    return {
        "format": "video",
        "language": prepared.language,
        "content": {
            "meta": {"title": plan.get("caption") or prepared.topic[:80], "language": prepared.language, "format": "video"},
            "prompt": prompt,
            "caption": plan.get("caption") or "",
            "duration": duration,
        },
        "media": media_result,
        "brief": {"answers": prepared.answers},
    }


def _slide_count(fmt: str, payload: dict[str, Any], locked: dict[str, Any]) -> int:
    if fmt == "ad":
        return 1
    if fmt == "reel":
        return 4
    wanted = locked.get("slides_count") or payload.get("slides_count") or (8 if fmt == "presentation" else 6)
    return max(1, min(_MAX_SLIDES, int(wanted)))


def _lock_copy(slides: list[dict[str, Any]], locked: dict[str, Any], fmt: str) -> list[dict[str, Any]]:
    out = [dict(slide) for slide in slides]
    for item in locked.get("slides") or []:
        index = int(item.get("index") or 0) - 1
        if index < 0 or index >= len(out):
            continue
        heading = str(item.get("heading") or "").strip()
        about = str(item.get("about") or "").strip()
        if heading:
            out[index]["heading"] = heading
            out[index] = _replace_kind(out[index], "heading", heading, fmt, index)
        if about:
            out[index]["about"] = about
            out[index] = _replace_kind(out[index], "body", about, fmt, index)
    return out


def _replace_kind(slide: dict[str, Any], kind: str, text: str, fmt: str, index: int) -> dict[str, Any]:
    groups = []
    replaced = False
    for group in slide.get("groups") or []:
        items = []
        for item in group.get("items") or []:
            next_item = dict(item)
            if not replaced and next_item.get("kind") == kind:
                next_item["text"] = text
                replaced = True
            items.append(next_item)
        groups.append({**group, "items": items})
    if not replaced:
        if not groups:
            groups = [{"id": "copy", "box": compose.preset_groups("stack", fmt)[0]["box"], "items": []}]
        groups[0]["items"] = [{"kind": kind, "text": text, "size": 56 if kind == "heading" else 28, "align": "left", "weight": "bold" if kind == "heading" else "normal", "font": "display" if kind == "heading" else "body", "prompt": "", "src": "", "about": "", "color": ""}, *groups[0].get("items", [])]
    return compose.normalize_slide({**slide, "groups": groups}, index, fmt)


def _attach_user_images(slides: list[dict[str, Any]], assets: list[str]) -> list[dict[str, Any]]:
    pending = [item for item in assets if item]
    if not pending:
        return slides
    out = []
    cursor = 0
    for slide in slides:
        groups = []
        used = False
        for group in slide.get("groups") or []:
            items = []
            for item in group.get("items") or []:
                next_item = dict(item)
                if not used and next_item.get("kind") == "image" and cursor < len(pending):
                    next_item["src"] = pending[cursor]
                    cursor += 1
                    used = True
                items.append(next_item)
            groups.append({**group, "items": items})
        image = next((item.get("src") for group in groups for item in group.get("items") or [] if item.get("kind") == "image" and item.get("src")), "")
        out.append({**slide, "groups": groups, "imageUrl": image or slide.get("imageUrl") or ""})
    return out


def _render_images(slides: list[dict[str, Any]], fmt: str, assets: list[str]) -> list[dict[str, Any]]:
    jobs = compose.image_jobs(slides)
    if not jobs:
        return slides
    aspect = compose.aspect_for(fmt)
    refs = [item for item in assets if item][:4]

    def one(job: tuple[int, int, int, dict[str, Any]]) -> tuple[int, int, int, str]:
        slide_index, group_index, item_index, item = job
        prompt = _photo_prompt(str(item.get("prompt") or ""), str(item.get("text") or ""))
        try:
            result = media.generate_image(prompt, model=models.image_for(fmt), aspect_ratio=aspect, references=refs, resolution="2K")
        except Exception:
            return slide_index, group_index, item_index, ""
        images = result.get("images") or []
        first = images[0] if images and isinstance(images[0], dict) else {}
        url = str(first.get("url") or "")
        if not url and first.get("b64_json"):
            url = "data:image/png;base64," + str(first.get("b64_json"))
        return slide_index, group_index, item_index, url

    workers = min(3, max(1, len(jobs)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rendered = list(pool.map(one, jobs))
    out = [{**slide, "groups": [{**group, "items": [dict(item) for item in group.get("items") or []]} for group in slide.get("groups") or []]} for slide in slides]
    for slide_index, group_index, item_index, url in rendered:
        if not url:
            continue
        out[slide_index]["groups"][group_index]["items"][item_index]["src"] = url
        if not out[slide_index].get("imageUrl"):
            out[slide_index]["imageUrl"] = url
    return out


def _photo_prompt(prompt: str, topic: str) -> str:
    subject = prompt.strip() or topic
    return (
        f"{subject}. Photograph or clean visual strictly about: {topic}. "
        "Leave a quiet area for a headline. "
        "No text, no letters, no words, no captions, no logos, no watermarks."
    )[:1800]


def _refs(prepared: intake.Prepared) -> list[str]:
    refs: list[str] = []
    for item in [*(prepared.assets or []), *(prepared.references or [])]:
        if item and item not in refs:
            refs.append(item)
        if len(refs) >= 4:
            break
    return refs


def _assist(content: dict[str, Any], language: str, fmt: str) -> dict[str, Any]:
    slides = [slide for slide in (content.get("slides") or []) if isinstance(slide, dict)]
    heading = str((slides[0].get("heading") if slides else content.get("hook") or content.get("title") or content.get("caption") or "")).strip()
    body = str(content.get("body") or content.get("caption") or "").strip()
    if not body and slides:
        body = " ".join(str(slide.get("about") or "").strip() for slide in slides if slide.get("about"))
    return {
        "caption": "\n\n".join(part for part in (heading, body[:280]) if part),
        "hashtags": [],
        "cta": str(content.get("cta") or (slides[-1].get("heading") if slides else "")).strip(),
        "hooks": [heading] if heading else [],
        "language": language,
        "format": fmt,
    }

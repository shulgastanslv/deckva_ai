"""AI design agent: one brief in, the right social format out."""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException

import analyze as analyze_mod
import assist
import config
import engine
import files as files_mod
import formats as formats_mod
import frame as frame_mod
import guard
import humanize
import intent
import language as language_mod
import llm
import looks
import theory
import media
import models
import params as params_mod
import template as template_mod
import vision
import visuals

_FORMAT_PROMPT = (config.PROMPTS_DIR / "format.txt").read_text(encoding="utf-8")


def _prompt_text(payload: dict[str, Any]) -> str:
    return str(payload.get("prompt") or payload.get("topic") or "").strip()


def _prepare(payload: dict[str, Any]) -> tuple[str, list[str], list[str], list[str], str, str, dict[str, Any]]:
    topic = _prompt_text(payload)
    if not topic:
        raise HTTPException(status_code=400, detail="Нужен текст запроса.")
    answers = [a.strip() for a in (payload.get("answers") or []) if isinstance(a, str) and a.strip()]
    assets = [a.strip() for a in (payload.get("assets") or []) if isinstance(a, str) and a.strip()][:8]
    references = [a.strip() for a in (payload.get("references") or []) if isinstance(a, str) and a.strip()][:8]
    digest = files_mod.read_files(payload.get("files") if isinstance(payload.get("files"), list) else [])
    if digest.get("text"):
        guard.enforce(str(digest["text"])[:2000], language=str(payload.get("language") or "ru"))
    language = language_mod.resolve_language(
        " ".join([topic, *answers, str(digest.get("text") or "")[:500]]),
        str(payload.get("language") or "") or None,
    )
    guard.enforce(topic, language=language)
    merged = params_mod.merge(payload, params_mod.extract(" ".join([topic, *answers])))
    merged["sources"] = digest
    merged["suggested_formats"] = files_mod.suggest_formats(digest, topic) if digest.get("files") else []
    fmt = intent.guess_format(topic, str(merged.get("format") or "auto"))
    if fmt == "carousel" and str(payload.get("format") or "auto") in {"", "auto"} and merged["suggested_formats"]:
        named = intent.guess_format(topic, "auto")
        if named == "carousel" and not any(word in topic.casefold() for word in ("карусел", "carousel")):
            fmt = str(merged["suggested_formats"][0]["format"])
    answers = [a.strip() for a in (merged.get("answers") or answers) if isinstance(a, str) and a.strip()]
    if digest.get("brief"):
        answers.append("File facts:\n" + str(digest["brief"]))
        topic = topic + "\n\nFacts from files:\n" + str(digest["brief"])
    return topic, answers, assets, references, language, fmt, merged


def analyze(payload: dict[str, Any]) -> dict[str, Any]:
    topic, answers, assets, references, language, fmt, merged = _prepare(payload)
    has_file_facts = bool((merged.get("sources") or {}).get("facts"))
    if (has_file_facts or intent.brief_is_complete(topic, answers, assets)) and not payload.get("answers"):
        ready = analyze_mod._ready(language, answers)
        ready["language"] = language
        ready["format"] = fmt
        ready["extracted"] = merged.get("extracted")
        ready["sources"] = merged.get("sources")
        ready["suggested_formats"] = merged.get("suggested_formats")
        return ready

    style_rules = None
    style_name = str(payload.get("style_name") or "").strip()
    if style_name:
        try:
            style_rules = engine.load_style_rules(engine.resolve_style(style_name)["md"])
        except HTTPException:
            style_rules = None
    result = analyze_mod.analyze(
        topic,
        language=language,
        answers=answers,
        style_rules=style_rules,
        context=intent.context_blob(topic, answers=answers, assets=assets, references=references, fmt=fmt),
    )
    result["language"] = language
    result["format"] = intent.guess_format(topic, str(result.get("format") or fmt))
    result["extracted"] = merged.get("extracted")
    result["sources"] = merged.get("sources")
    result["suggested_formats"] = merged.get("suggested_formats")
    return result


def produce(payload: dict[str, Any]) -> dict[str, Any]:
    topic, answers, assets, references, language, fmt, merged = _prepare(payload)
    if fmt == "carousel":
        result = _carousel(merged, topic, answers, assets, references, language)
    elif fmt == "presentation":
        result = _presentation(topic, answers, assets, language, merged)
    elif fmt in {"text", "ad", "reel", "image", "video"}:
        result = _media_format(fmt, topic, answers, assets, language, merged)
    else:
        result = _carousel(merged, topic, answers, assets, references, language)
    content = result.get("content") if isinstance(result.get("content"), dict) else {}
    result["assist"] = assist.pack(content, language=language, fmt=str(result.get("format") or fmt))
    result["extracted"] = merged.get("extracted")
    result["sources"] = {
        "files": (merged.get("sources") or {}).get("files") or [],
        "facts": (merged.get("sources") or {}).get("facts") or [],
    }
    result["suggested_formats"] = merged.get("suggested_formats")
    lock = ((result.get("content") or {}).get("meta") or {}).get("brief_lock")
    if lock:
        result["brief_lock"] = lock
    return result


def _carousel(
    payload: dict[str, Any],
    topic: str,
    answers: list[str],
    assets: list[str],
    references: list[str],
    language: str,
) -> dict[str, Any]:
    result = engine.run(
        topic=topic,
        style_name=payload.get("style_name"),
        slides_count=int(payload.get("slides_count") or 6),
        brand=payload.get("brand"),
        language=language,
        questions=payload.get("questions") or None,
        answers=answers or None,
        assets=assets or None,
        references=references or None,
        show_arrow=bool(payload.get("show_arrow", True)),
        selection=payload.get("selection"),
        imperfect=bool(payload.get("imperfect")),
        canvas_format=payload.get("canvas_format"),
    )
    result["format"] = "carousel"
    result["language"] = language
    return result


def _plan(fmt: str, topic: str, answers: list[str], assets: list[str], language: str) -> dict[str, Any]:
    notes = vision.inspect_images(assets, topic=topic, language=language) if assets else {}
    user = (
        f"Format: {fmt}\nLanguage: {language} ({language_mod.language_name(language)})\n"
        f"Brief:\n{topic}\n"
        f"Answers:\n" + ("\n".join(answers) if answers else "- none") + "\n"
        f"User images: {len(assets)}\n"
        f"Vision notes: {notes.get('notes') or '-'}\n"
        f"Photo queries: {', '.join(notes.get('photo_queries') or []) or '-'}\n"
        f"Theory:\n{theory.notes_for('creative' if fmt == 'ad' else 'presentation' if fmt == 'presentation' else 'shared')}"
    )
    plan = llm.chat_json(
        system=_FORMAT_PROMPT,
        user=user,
        temperature=0.45,
        timeout=90,
        title=f"agent-{fmt}",
    )
    plan["_vision"] = notes
    return plan


def _presentation(
    topic: str,
    answers: list[str],
    assets: list[str],
    language: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    slides_count = int(payload.get("slides_count") or 8)
    look = looks.choose("presentation", topic, str(payload.get("style_name") or "") or None)
    result = engine.run(
        topic=topic,
        style_name=look["id"] if not assets else (payload.get("style_name") or look["id"]),
        slides_count=slides_count,
        brand=payload.get("brand"),
        language=language,
        questions=[theory.notes_for("presentation")],
        answers=answers or None,
        assets=assets or None,
        show_arrow=False,
        imperfect=bool(payload.get("imperfect")),
        canvas_format=str(payload.get("canvas_format") or look.get("canvas") or "wide"),
        public_format="presentation",
    )
    result["format"] = "presentation"
    result["language"] = language
    return result


def _post_frame(
    *,
    heading: str,
    about: str,
    image_url: str,
    language: str,
    brand: str | None,
    palette: dict[str, str] | None,
    layout: str,
    canvas: str,
) -> dict[str, Any]:
    colors = palette or {
        "bg": "#F7F5F0",
        "text": "#171717",
        "secondary": "#605D57",
        "accent": "#D95D39",
        "surface": "#EAE6DE",
    }
    content = {
        "meta": {
            "title": heading,
            "theme": heading[:40],
            "language": language,
            "brand": brand or "",
            "showBrand": bool(brand),
            "showArrow": False,
            "palette": colors,
            "fonts": {"display": "Manrope", "body": "Manrope"},
            "sizes": {"heading": 64, "about": 32, "meta": 24, "arrow": 36},
            "layout": layout,
            "frame": True,
            "canvas": {"format": canvas, "formats": formats_mod.ids()},
            "style": "g_frame",
        },
        "slides": [
            {
                "mode": "A" if image_url else "B",
                "heading": heading,
                "about": about,
                "imageUrl": image_url,
                "assetBg": bool(image_url),
            }
        ],
    }
    fabric = {
        "meta": content["meta"],
        "slides": [
            {
                "version": "6.0.0",
                "objects": frame_mod.slide_objects(content["meta"], content["slides"][0], 0, 1),
                "background": colors["bg"],
                "width": formats_mod.size(canvas)[0],
                "height": formats_mod.size(canvas)[1],
                "slideIndex": 0,
                "slideLabel": "Frame 1",
            }
        ],
    }
    width, height = formats_mod.size(canvas)
    frame_mod.assert_inside(fabric["slides"][0]["objects"], width, height)
    return {"content": content, "fabric": fabric}


def _media_format(
    fmt: str,
    topic: str,
    answers: list[str],
    assets: list[str],
    language: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    plan = _plan(fmt, topic, answers, assets, language)
    content: dict[str, Any] = {
        "meta": {"title": plan.get("title") or topic[:80], "language": language, "format": fmt},
        **{key: value for key, value in plan.items() if not str(key).startswith("_")},
    }
    lock_copy = bool(intent.parse_user_copy(topic))
    content = humanize.humanize_content(
        content,
        source_text=" ".join([topic, *answers]),
        language=language,
        lock_copy=lock_copy,
        imperfect=bool(payload.get("imperfect")),
        fmt=fmt,
    )
    image_info = {"source": "user" if assets else "none", "url": assets[0] if assets else ""}
    if fmt in {"text", "ad"} and not image_info["url"]:
        image_info = visuals.pick_image(
            topic,
            heading=str(content.get("headline") or content.get("hook") or content.get("title") or ""),
        )
    created = None
    if assets or image_info.get("url"):
        created = template_mod.create_from_photos(
            assets or [str(image_info.get("url"))],
            topic=topic,
            palette=payload.get("palette") if isinstance(payload.get("palette"), dict) else None,
        )
    heading = str(content.get("headline") or content.get("hook") or content.get("title") or topic[:80])
    about = str(content.get("primary") or content.get("body") or content.get("caption") or "")
    look = looks.choose("creative", topic, str(payload.get("style_name") or "") or None) if fmt == "ad" else None
    canvas = str(payload.get("canvas_format") or (look or {}).get("canvas") or ("square" if fmt == "ad" else "pin"))
    framed = _post_frame(
        heading=heading,
        about=about[:280],
        image_url=str(image_info.get("url") or ""),
        language=language,
        brand=payload.get("brand"),
        palette=payload.get("palette") if isinstance(payload.get("palette"), dict) else ((look or {}).get("palette") or (created or {}).get("palette")),
        layout=str((look or created or {}).get("layout") or "photo_top"),
        canvas=canvas if canvas in formats_mod.ids() else "pin",
    )
    if look:
        framed["content"]["meta"]["style"] = look["id"]
        framed["content"]["meta"]["look"] = look["id"]
    media_result = None
    make_media = bool(payload.get("generate_media"))
    if fmt == "image" or (fmt == "ad" and make_media):
        prompt = str(plan.get("prompt") or plan.get("visual_prompt") or topic)
        media_result = media.generate_image(
            prompt,
            model=models.image_for(fmt),
            aspect_ratio=str(payload.get("aspect_ratio") or ("1:1" if fmt == "ad" else "3:4")),
        )
    elif fmt in {"video", "reel"} and make_media:
        prompt = str(plan.get("video_prompt") or plan.get("prompt") or topic)
        media_result = media.submit_video(
            prompt,
            model=models.for_task("video"),
            duration=int(payload.get("duration") or plan.get("duration") or 5),
            aspect_ratio=str(payload.get("aspect_ratio") or "9:16"),
        )
    content["image"] = image_info
    if created:
        content["meta"]["generated_style"] = created["id"]
        content["meta"]["layout"] = created["layout"]
    return {
        "format": fmt,
        "language": language,
        "content": {**content, "slides": framed["content"]["slides"], "meta": {**content.get("meta", {}), **framed["content"]["meta"]}},
        "fabric": framed["fabric"],
        "media": media_result,
        "canvas": {"format": canvas},
        "brief": {"answers": answers},
        "template": created,
    }

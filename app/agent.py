"""AI design agent: one brief in, the right social format out."""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException

import analyze as analyze_mod
import config
import engine
import formats as formats_mod
import humanize
import intent
import language as language_mod
import llm
import media
import vision

_FORMAT_PROMPT = (config.PROMPTS_DIR / "format.txt").read_text(encoding="utf-8")


def _prompt_text(payload: dict[str, Any]) -> str:
    return str(payload.get("prompt") or payload.get("topic") or "").strip()


def analyze(payload: dict[str, Any]) -> dict[str, Any]:
    topic = _prompt_text(payload)
    if not topic:
        raise HTTPException(status_code=400, detail="Нужен текст запроса.")
    answers = [a.strip() for a in (payload.get("answers") or []) if isinstance(a, str) and a.strip()]
    assets = [a for a in (payload.get("assets") or []) if isinstance(a, str) and a.strip()]
    references = [a for a in (payload.get("references") or []) if isinstance(a, str) and a.strip()]
    language = language_mod.resolve_language(
        " ".join([topic, *answers]),
        str(payload.get("language") or "") or None,
    )
    fmt = intent.guess_format(topic, str(payload.get("format") or "auto"))
    if intent.brief_is_complete(topic, answers, assets) and not answers:
        ready = analyze_mod._ready(language, answers)
        ready["language"] = language
        ready["format"] = fmt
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
    return result


def produce(payload: dict[str, Any]) -> dict[str, Any]:
    topic = _prompt_text(payload)
    if not topic:
        raise HTTPException(status_code=400, detail="Нужен текст запроса.")
    answers = [a.strip() for a in (payload.get("answers") or []) if isinstance(a, str) and a.strip()]
    assets = [a.strip() for a in (payload.get("assets") or []) if isinstance(a, str) and a.strip()][:8]
    references = [a.strip() for a in (payload.get("references") or []) if isinstance(a, str) and a.strip()][:8]
    language = language_mod.resolve_language(
        " ".join([topic, *answers]),
        str(payload.get("language") or "") or None,
    )
    fmt = intent.guess_format(topic, str(payload.get("format") or "auto"))
    if fmt == "carousel":
        return _carousel(payload, topic, answers, assets, references, language)
    if fmt == "presentation":
        return _presentation(topic, answers, assets, language, payload)
    if fmt in {"text", "ad", "reel", "image", "video"}:
        return _media_format(fmt, topic, answers, assets, language, payload)
    return _carousel(payload, topic, answers, assets, references, language)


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
        f"Photo queries: {', '.join(notes.get('photo_queries') or []) or '-'}"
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
    result = engine.run(
        topic=topic,
        style_name="s_base",
        slides_count=slides_count,
        brand=payload.get("brand"),
        language=language,
        answers=answers or None,
        assets=assets or None,
        show_arrow=False,
        imperfect=bool(payload.get("imperfect")),
        canvas_format="wide",
        public_format="presentation",
    )
    result["format"] = "presentation"
    result["language"] = language
    return result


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
    media_result = None
    make_media = bool(payload.get("generate_media"))
    if fmt == "image" or (fmt == "ad" and make_media):
        prompt = str(plan.get("prompt") or plan.get("visual_prompt") or topic)
        media_result = media.generate_image(
            prompt,
            aspect_ratio=str(payload.get("aspect_ratio") or ("1:1" if fmt == "ad" else "3:4")),
        )
    elif fmt in {"video", "reel"} and make_media:
        prompt = str(plan.get("video_prompt") or plan.get("prompt") or topic)
        media_result = media.submit_video(
            prompt,
            duration=int(payload.get("duration") or plan.get("duration") or 5),
            aspect_ratio=str(payload.get("aspect_ratio") or "9:16"),
        )
    return {
        "format": fmt,
        "language": language,
        "content": content,
        "media": media_result,
        "canvas": {
            "format": "story" if fmt in {"reel", "video"} else formats_mod.default_id(),
        },
        "brief": {"answers": answers},
    }

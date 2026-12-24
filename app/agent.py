"""AI design agent: one brief in, the right social format out."""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException

import analyze as analyze_mod
import assist
import config
import engine
import humanize
import intake
import intent
import llm
import render

_FORMAT_PROMPT = (config.PROMPTS_DIR / "format.txt").read_text(encoding="utf-8")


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

    style_rules = None
    style_name = str(payload.get("style_name") or "").strip()
    if style_name:
        try:
            style_rules = engine.load_style_rules(engine.resolve_style(style_name)["md"])
        except HTTPException:
            style_rules = None
    result = analyze_mod.analyze(
        prepared.topic,
        language=prepared.language,
        answers=prepared.answers,
        style_rules=style_rules,
        context=intent.context_blob(
            prepared.topic,
            answers=prepared.answers,
            assets=prepared.assets,
            references=prepared.references,
            fmt=prepared.fmt,
        ),
    )
    result["language"] = prepared.language
    result["format"] = intent.guess_format(prepared.topic, str(result.get("format") or prepared.fmt))
    result["extracted"] = prepared.payload.get("extracted")
    result["sources"] = prepared.payload.get("sources")
    result["suggested_formats"] = prepared.payload.get("suggested_formats")
    return result


def produce(payload: dict[str, Any]) -> dict[str, Any]:
    prepared = intake.prepare(payload)
    topic = prepared.topic
    answers = prepared.answers
    assets = prepared.assets
    references = prepared.references
    language = prepared.language
    fmt = prepared.fmt
    merged = prepared.payload
    if fmt == "carousel":
        result = _carousel(merged, topic, answers, assets, references, language)
    elif fmt == "text":
        result = _text(topic, answers, assets, language, merged)
    elif fmt in {"ad", "presentation", "reel"}:
        result = render.visual(fmt, topic, answers, assets, language, merged)
    elif fmt == "image":
        result = render.photo(topic, answers, assets, language, merged)
    elif fmt == "video":
        result = render.clip(topic, answers, assets, language, merged)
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


def _text(
    topic: str,
    answers: list[str],
    assets: list[str],
    language: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    plan = llm.chat_json(
        system=_FORMAT_PROMPT,
        user=(
            f"Format: text\nLanguage: {language}\n"
            f"Brief:\n{topic}\n"
            f"Answers:\n" + ("\n".join(answers) if answers else "- none") + "\n"
            f"User images: {len(assets)}\n"
            "Return a post as text only. Do not describe a layout."
        ),
        temperature=0.45,
        timeout=90,
        title="agent-text",
    )
    content = {
        "meta": {"title": plan.get("title") or topic[:80], "language": language, "format": "text"},
        "title": plan.get("title") or "",
        "hook": plan.get("hook") or "",
        "body": plan.get("body") or "",
        "cta": plan.get("cta") or "",
        "hashtags": plan.get("hashtags") or [],
    }
    content = humanize.humanize_content(
        content,
        source_text=" ".join([topic, *answers]),
        language=language,
        lock_copy=bool(intent.parse_user_copy(topic)),
        imperfect=bool(payload.get("imperfect")),
        fmt="text",
    )
    return {
        "format": "text",
        "language": language,
        "content": content,
        "brief": {"answers": answers},
    }

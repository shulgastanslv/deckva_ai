"""Threads-style copy branch: a real hook, a clear middle, one closing ask."""
from __future__ import annotations

import json
import re
from typing import Any

import humanize
import llm

ARCHETYPES = (
    "problem",
    "contrast",
    "checklist",
    "mistake",
    "identity",
    "result",
    "question",
    "myth",
    "before_after",
    "story",
    "number",
    "plain",
)

_WEAK = re.compile(
    r"^(some thoughts|thread|tips|советы|мысли|карусель про|пост про)\b",
    re.IGNORECASE,
)
_HYPE = re.compile(
    r"\b(secret|никто не говорит|you won't believe|изменит всё|10x|гарантир)\b",
    re.IGNORECASE,
)
_SPECIFIC = re.compile(
    r"(\d+|если |if |я |i |ты |you |когда |when )",
    re.IGNORECASE,
)


def choose_archetype(topic: str, fmt: str = "carousel") -> str:
    low = (topic or "").casefold()
    if any(word in low for word in ("ошиб", "mistake", "не делай")):
        return "mistake"
    if any(word in low for word in ("чек", "проверь", "checklist", "перед тем")):
        return "checklist"
    if any(word in low for word in ("миф", "на самом деле", "myth", "не работает")):
        return "myth"
    if any(word in low for word in ("до и после", "before", "было", "стало")):
        return "before_after"
    if any(word in low for word in ("истори", "клиент написал", "story")):
        return "story"
    if "?" in topic or any(word in low for word in ("почему", "какой", "why", "which")):
        return "question"
    if any(word in low for word in ("если ", "if you", "для тех")):
        return "problem"
    if fmt == "ad":
        return "result"
    if fmt == "presentation":
        return "plain"
    return "problem"


def score_hook(text: str) -> dict[str, Any]:
    hook = (text or "").strip()
    issues: list[str] = []
    if len(hook) < 18:
        issues.append("too_short")
    if len(hook) > 160:
        issues.append("too_long")
    if _WEAK.search(hook):
        issues.append("label_not_hook")
    if _HYPE.search(hook):
        issues.append("empty_hype")
    if not _SPECIFIC.search(hook):
        issues.append("not_specific")
    if hook.endswith(("...", "…")) and len(hook) < 28:
        issues.append("empty_cliff")
    return {
        "ok": not issues,
        "issues": issues,
        "length": len(hook),
    }


def rules_for(archetype: str, fmt: str) -> str:
    return (
        f"Hook archetype: {archetype}. Format: {fmt}. "
        "The first line is a filter, not a label. Name a real situation, open one gap, and promise only what the next slides deliver. "
        "Keep the hook under 150 characters when possible, but do not cut the meaning. "
        "Slide 2 names the problem or stakes. Middle slides carry one idea each, with a concrete detail from the brief. "
        "The last slide does one thing: a recap, one easy reply question, or one next step. "
        "Write like a person in a group chat. No clickbait, no fake numbers, no secret claims. "
        "Plain words, short sentences, no long dashes, no quotation marks. English stays at B1-B2. "
        "Do not turn the text into a dry outline. Each card needs a reason to swipe."
    )


def apply_copy(
    content: dict[str, Any],
    *,
    topic: str,
    language: str,
    fmt: str,
    lock_copy: bool,
) -> dict[str, Any]:
    data = dict(content)
    slides = [slide for slide in (data.get("slides") or []) if isinstance(slide, dict)]
    archetype = choose_archetype(topic, fmt)
    first = ""
    if slides:
        first = str(slides[0].get("heading") or "")
    elif data.get("hook") or data.get("headline"):
        first = str(data.get("hook") or data.get("headline") or "")
    report = score_hook(first)
    if lock_copy or not (slides or first):
        meta = dict(data.get("meta") or {})
        meta["hook"] = {"archetype": archetype, "score": report, "rewritten": False}
        data["meta"] = meta
        return data

    rewritten = _rewrite(data, topic=topic, language=language, fmt=fmt, archetype=archetype)
    if rewritten:
        data = rewritten
        slides = [slide for slide in (data.get("slides") or []) if isinstance(slide, dict)]
        first = str((slides[0].get("heading") if slides else data.get("hook") or data.get("headline")) or "")
        report = score_hook(first)
    meta = dict(data.get("meta") or {})
    meta["hook"] = {
        "archetype": archetype,
        "score": report,
        "rewritten": bool(rewritten),
        "first_line": first,
    }
    data["meta"] = meta
    return data


def _rewrite(
    content: dict[str, Any],
    *,
    topic: str,
    language: str,
    fmt: str,
    archetype: str,
) -> dict[str, Any] | None:
    slides = [slide for slide in (content.get("slides") or []) if isinstance(slide, dict)]
    payload = {
        "language": language,
        "format": fmt,
        "topic": topic[:2000],
        "archetype": archetype,
        "slides": [
            {"heading": slide.get("heading"), "about": slide.get("about")}
            for slide in slides
        ],
        "headline": content.get("headline") or content.get("hook") or content.get("title"),
        "body": content.get("body") or content.get("primary") or content.get("caption"),
        "cta": content.get("cta"),
    }
    try:
        result = llm.chat_json(
            system=(
                "You rewrite social copy for Threads. "
                + rules_for(archetype, fmt)
                + " Keep the same number of slides. Keep facts from the topic only. "
                "Return JSON: "
                '{"hook":"...","headline":"...","body":"...","cta":"...","slides":[{"heading":"...","about":"..."}]}'
            ),
            user=json.dumps(payload, ensure_ascii=False),
            temperature=0.45,
            timeout=60,
            title="threads-hook-copy",
        )
    except Exception:
        return None

    data = dict(content)
    if slides:
        fresh = result.get("slides")
        if not isinstance(fresh, list) or len(fresh) != len(slides):
            return None
        next_slides = []
        for original, item in zip(slides, fresh):
            slide = dict(original)
            if isinstance(item, dict):
                heading = humanize.plainify(str(item.get("heading") or ""), language)
                about = humanize.plainify(str(item.get("about") or ""), language)
                if heading:
                    slide["heading"] = heading
                if about:
                    slide["about"] = about
            next_slides.append(slide)
        data["slides"] = next_slides
    for key in ("hook", "headline", "body", "cta", "caption", "primary"):
        value = result.get(key)
        if isinstance(value, str) and value.strip():
            data[key] = humanize.plainify(value, language)
    return data

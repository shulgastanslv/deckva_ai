"""Lock the brief: slide count, per-slide text, and bans such as no stats."""
from __future__ import annotations

import re
from typing import Any

import intent
import params as params_mod

_LINE = re.compile(
    r"(?:^|\n)\s*(?:на\s+)?(?:слайд|slide|кадр)?\s*(\d{1,2})\s*[-:.)–]\s*(.+)",
    re.IGNORECASE,
)
_NO_STATS = re.compile(
    r"без\s+стат|без\s+ста\b|без\s+цифр|без\s+процент|no\s+stats|without\s+stats|no\s+numbers",
    re.IGNORECASE,
)
_TEXT_EACH = re.compile(
    r"текст(?:ом)?\s+на\s+кажд|на\s+каждом\s+слайде|text\s+on\s+(?:each|every)\s+slide",
    re.IGNORECASE,
)
_STAT = re.compile(r"\d+(?:[.,]\d+)?\s?%|\b\d+\s?(?:x|раз)\b", re.IGNORECASE)


def _clean_piece(value: str) -> str:
    text = value.strip().strip("()[]«»\"'")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def parse_slide_lines(text: str) -> list[dict[str, str]]:
    found: dict[int, str] = {}
    for match in _LINE.finditer(text or ""):
        index = int(match.group(1))
        body = _clean_piece(match.group(2))
        if 1 <= index <= 20 and body:
            found[index] = body
    if len(found) < 1:
        return []
    slides = []
    for index in range(1, max(found) + 1):
        body = found.get(index, "")
        if not body:
            continue
        slides.append({"index": index, "heading": body[:180], "about": ""})
    return slides


def lock(text: str, *, slides_count: int | None = None) -> dict[str, Any]:
    raw = text or ""
    extracted = params_mod.extract(raw)
    lines = parse_slide_lines(raw)
    pasted = intent.parse_user_copy(raw)
    slides = lines or [
        {"index": index, "heading": item.get("heading") or "", "about": item.get("about") or ""}
        for index, item in enumerate(pasted, 1)
    ]
    count = extracted.get("slides_count") or slides_count
    if slides:
        count = max(int(count or 0), max(item["index"] for item in slides), len(slides))
    return {
        "slides_count": int(count) if count else None,
        "slides": slides,
        "text_on_every_slide": bool(_TEXT_EACH.search(raw) or slides),
        "no_stats": bool(_NO_STATS.search(raw)),
        "locked": bool(slides or extracted.get("slides_count") or _NO_STATS.search(raw) or _TEXT_EACH.search(raw)),
    }


def can_skip_questions(text: str, answers: list[str] | None, assets: list[str] | None) -> bool:
    if lock(text).get("slides"):
        return True
    blob = " ".join([text or "", *(answers or [])]).strip()
    if len(blob) >= 280:
        return True
    if assets and len(blob) >= 80:
        return True
    return False


def apply(data: dict[str, Any], brief: dict[str, Any]) -> dict[str, Any]:
    slides = [dict(slide) for slide in (data.get("slides") or []) if isinstance(slide, dict)]
    wanted = int(brief.get("slides_count") or len(slides) or 1)
    wanted = max(1, min(20, wanted))
    while len(slides) < wanted:
        slides.append({"mode": "B", "heading": "", "about": ""})
    slides = slides[:wanted]
    for item in brief.get("slides") or []:
        index = int(item.get("index") or 0) - 1
        if index < 0 or index >= len(slides):
            continue
        heading = str(item.get("heading") or "").strip()
        about = str(item.get("about") or "").strip()
        if heading:
            slides[index]["heading"] = heading
        if about:
            slides[index]["about"] = about
        slides[index]["locked"] = True
    if brief.get("text_on_every_slide"):
        for slide in slides:
            if not str(slide.get("heading") or "").strip():
                slide["heading"] = str(slide.get("about") or "Текст слайда").strip()
            if not str(slide.get("about") or "").strip() and not slide.get("locked"):
                slide["about"] = str(slide.get("heading") or "").strip()
    if brief.get("no_stats"):
        for slide in slides:
            if slide.get("locked"):
                continue
            for key in ("heading", "about", "question", "answer"):
                if slide.get(key):
                    slide[key] = _STAT.sub("", str(slide[key]))
                    slide[key] = re.sub(r"\s{2,}", " ", str(slide[key])).strip()
    data = dict(data)
    data["slides"] = slides
    return data


def check(data: dict[str, Any], brief: dict[str, Any]) -> dict[str, Any]:
    slides = [slide for slide in (data.get("slides") or []) if isinstance(slide, dict)]
    issues: list[str] = []
    wanted = brief.get("slides_count")
    if wanted and len(slides) != int(wanted):
        issues.append(f"slides:{len(slides)}!={wanted}")
    for item in brief.get("slides") or []:
        index = int(item.get("index") or 0) - 1
        expected = str(item.get("heading") or "").strip()
        actual = str((slides[index].get("heading") if 0 <= index < len(slides) else "") or "").strip()
        if expected and actual != expected:
            issues.append(f"slide_{index + 1}_text")
    if brief.get("text_on_every_slide"):
        for index, slide in enumerate(slides, 1):
            if not str(slide.get("heading") or slide.get("about") or "").strip():
                issues.append(f"slide_{index}_empty")
    if brief.get("no_stats"):
        blob = " ".join(
            str(slide.get(key) or "")
            for slide in slides
            for key in ("heading", "about")
            if not slide.get("locked")
        )
        if _STAT.search(blob):
            issues.append("stats_present")
    return {"ok": not issues, "issues": issues, "brief": brief}

"""Уточняющие вопросы перед генерацией карусели."""
from __future__ import annotations

import re
from typing import Any

import config
import llm

MAX_QUESTIONS = 4


def _clean_answers(answers: list[str] | None) -> list[str]:
    out: list[str] = []
    for raw in answers or []:
        if isinstance(raw, str) and raw.strip():
            out.append(raw.strip())
    return out[:12]


def _ready(language: str, answers: list[str], message: str | None = None) -> dict[str, Any]:
    text = (message or "").strip()
    if not text:
        lang = str(language or "ru").lower()
        if lang.startswith("en"):
            text = "Ready to generate the carousel."
        elif lang.startswith("ru"):
            text = "Можно генерировать карусель."
        else:
            text = "Ready to generate the carousel."
    return {
        "message": text,
        "suggestions": [],
        "questions": [],
        "field": None,
        "brief": {"answers": answers},
        "ready_to_generate": True,
    }


def _normalize(data: dict[str, Any], language: str, answers: list[str]) -> dict[str, Any]:
    if bool(data.get("ready_to_generate")) or len(answers) >= MAX_QUESTIONS:
        return _ready(language, answers, str(data.get("message") or ""))

    message = str(data.get("message") or "").strip()
    if not message:
        return _ready(language, answers)

    field = str(data.get("field") or "").strip() or None
    suggestions = [str(item).strip() for item in (data.get("suggestions") or []) if str(item).strip()][:5]
    questions = [str(item).strip() for item in (data.get("questions") or []) if str(item).strip()][:MAX_QUESTIONS]
    if not field and not questions and not suggestions:
        return _ready(language, answers, message)
    return {
        "message": message,
        "suggestions": suggestions,
        "questions": questions or ([field] if field else []),
        "field": field,
        "brief": {"answers": answers},
        "ready_to_generate": False,
    }


def answers_to_rules(answers: list[str] | None) -> list[str]:
    rules: list[str] = []
    for raw in _clean_answers(answers):
        match = re.match(r"^([\w.-]+)\s*=\s*(.+)$", raw)
        text = f"{match.group(1)}: {match.group(2).strip()}" if match else raw
        if text not in rules:
            rules.append(text)
    return rules


def parse_slides_count(answers: list[str] | None) -> int | None:
    """Достаёт число слайдов из answers (slides_count=6 или просто «8»)."""
    for raw in reversed(_clean_answers(answers)):
        match = re.match(r"^slides[_-]?count\s*=\s*(.+)$", raw, re.I)
        text = match.group(1).strip() if match else raw
        digits = re.search(r"\b([1-9]|1[0-9]|20)\b", text)
        if digits and (match or text.strip().isdigit()):
            return int(digits.group(1))
    return None


def parse_brand(answers: list[str] | None) -> str | None:
    """Достаёт бренд/ник; None = без бренда / не задано."""
    for raw in reversed(_clean_answers(answers)):
        match = re.match(r"^brand\s*=\s*(.+)$", raw, re.I)
        if not match:
            continue
        value = match.group(1).strip()
        low = value.casefold()
        if low in {"", "-", "none", "no", "no brand", "без бренда", "без бренду", "без брэнда"}:
            return ""
        return value[:80]
    return None


def analyze(
    topic: str,
    language: str = "ru",
    answers: list[str] | None = None,
    style_rules: str | None = None,
) -> dict[str, Any]:
    cleaned = _clean_answers(answers)
    if len(cleaned) >= MAX_QUESTIONS:
        return _ready(language, cleaned)

    prompt = (config.PROMPTS_DIR / "analyze.txt").read_text(encoding="utf-8").replace("{max_q}", str(MAX_QUESTIONS))
    user = (
        f"Тема: {topic}\n"
        f"Язык: {language}\n"
        f"Уже данные ответы ({len(cleaned)} из {MAX_QUESTIONS}):\n"
        + ("\n".join(f"- {item}" for item in cleaned) if cleaned else "- пока нет")
        + "\n\nЕсли по теме уже можно собрать конкретную карусель, не задавай вопрос."
    )
    if style_rules:
        user += f"\n\nПравила выбранного стиля:\n{style_rules.strip()}"

    data = llm.chat_json(
        system=prompt,
        user=user,
        temperature=0.2,
        timeout=60,
        title="carousel-analyze",
    )
    return _normalize(data, language, cleaned)

"""Уточняющие вопросы перед генерацией. Число вопросов решает модель."""
from __future__ import annotations

import re
from typing import Any

import config
import intent
import language as language_mod
import llm

# Safety ceiling only. The model may stop after zero questions.
MAX_QUESTIONS = 8


def _clean_answers(answers: list[str] | None) -> list[str]:
    out: list[str] = []
    for raw in answers or []:
        if isinstance(raw, str) and raw.strip():
            out.append(raw.strip())
    return out[:16]


def _ready(language: str, answers: list[str], message: str | None = None) -> dict[str, Any]:
    text = (message or "").strip()
    if not text:
        lang = str(language or "en").lower()
        if lang.startswith("ru"):
            text = "Можно генерировать."
        elif lang.startswith("uk"):
            text = "Можна генерувати."
        else:
            text = "Ready to generate."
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
        ready = _ready(language, answers, str(data.get("message") or ""))
        if data.get("format"):
            ready["format"] = data.get("format")
        return ready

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
        "format": data.get("format"),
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
    context: str | None = None,
) -> dict[str, Any]:
    cleaned = _clean_answers(answers)
    resolved = language_mod.resolve_language(" ".join([topic, *cleaned]), language)
    if intent.parse_user_copy(topic) or len(cleaned) >= MAX_QUESTIONS:
        return _ready(resolved, cleaned)
    if intent.brief_is_complete(topic, cleaned, None) and not cleaned:
        return _ready(resolved, cleaned)

    prompt = (config.PROMPTS_DIR / "analyze.txt").read_text(encoding="utf-8")
    user = (
        f"Brief: {topic}\n"
        f"Language: {resolved} ({language_mod.language_name(resolved)})\n"
        f"Answers so far ({len(cleaned)}):\n"
        + ("\n".join(f"- {item}" for item in cleaned) if cleaned else "- none")
        + "\n\nIf the brief is already specific enough, do not ask a question."
    )
    if context:
        user += f"\n\nContext:\n{context}"
    if style_rules:
        user += f"\n\nSelected style rules:\n{style_rules.strip()}"

    data = llm.chat_json(
        system=prompt,
        user=user,
        temperature=0.2,
        timeout=60,
        title="design-analyze",
    )
    result = _normalize(data, resolved, cleaned)
    result["language"] = resolved
    return result

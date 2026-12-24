"""Уточняющие вопросы перед генерацией. Число вопросов решает модель."""
from __future__ import annotations

import re
from typing import Any

import brief as brief_mod
import language as language_mod
import llm
import params as params_mod

# Safety ceiling only. The model may stop after zero extra questions.
MAX_QUESTIONS = 8
_SLIDE_FORMATS = {"carousel", "presentation"}
_YES = {"да", "yes", "так", "y", "true", "1", "ставь", "нужна", "нужно", "с нумерацией", "with numbering"}
_NO = {"нет", "no", "ні", "n", "false", "0", "без", "не надо", "не нужно", "без нумерации", "without numbering"}


def _clean_answers(answers: list[str] | None) -> list[str]:
    out: list[str] = []
    for raw in answers or []:
        if isinstance(raw, str) and raw.strip():
            out.append(raw.strip())
    return out[:16]


def ready(language: str, answers: list[str], message: str | None = None) -> dict[str, Any]:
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


def _ask(language: str, answers: list[str], *, field: str, message: str, suggestions: list[str]) -> dict[str, Any]:
    return {
        "message": message,
        "suggestions": suggestions,
        "questions": [field],
        "field": field,
        "brief": {"answers": answers},
        "ready_to_generate": False,
        "language": language,
    }


def _copy(language: str, ru: str, uk: str, en: str) -> str:
    lang = str(language or "en").lower()
    if lang.startswith("ru"):
        return ru
    if lang.startswith("uk"):
        return uk
    return en


def chosen_language(topic: str, answers: list[str] | None, fallback: str) -> str:
    return language_mod.from_answers(answers) or language_mod.explicit_in_text(topic) or fallback


def known_slides_count(topic: str, answers: list[str] | None) -> int | None:
    counted = parse_slides_count(answers)
    if counted:
        return counted
    extracted = params_mod.extract(topic).get("slides_count")
    if extracted:
        return int(extracted)
    locked = brief_mod.lock(topic)
    if locked.get("slides"):
        return int(locked.get("slides_count") or len(locked["slides"]))
    return None


def required_question(topic: str, answers: list[str], fmt: str, ask_language: str) -> dict[str, Any] | None:
    if not language_mod.from_answers(answers) and not language_mod.explicit_in_text(topic):
        return _ask(
            ask_language,
            answers,
            field="language",
            message=_copy(
                ask_language,
                "На каком языке сделать материал?",
                "Якою мовою зробити матеріал?",
                "Which language should the material use?",
            ),
            suggestions=_copy_list(
                ask_language,
                ["Русский", "English", "Українська"],
                ["Українська", "English", "Русский"],
                ["English", "Russian", "Ukrainian"],
            ),
        )
    if fmt in _SLIDE_FORMATS and not known_slides_count(topic, answers):
        suggestions = ["6", "8", "10", "12"] if fmt == "presentation" else ["5", "6", "8", "10"]
        return _ask(
            ask_language,
            answers,
            field="slides_count",
            message=_copy(
                ask_language,
                "Сколько слайдов сделать в карусели или презентации?",
                "Скільки слайдів зробити в каруселі чи презентації?",
                "How many slides should the carousel or presentation have?",
            ),
            suggestions=suggestions,
        )
    if fmt in _SLIDE_FORMATS and parse_numbering(answers) is None:
        return _ask(
            ask_language,
            answers,
            field="numbering",
            message=_copy(
                ask_language,
                "Ставить нумерацию слайдов?",
                "Ставити нумерацію слайдів?",
                "Should the slides be numbered?",
            ),
            suggestions=_copy_list(
                ask_language,
                ["Да", "Нет"],
                ["Так", "Ні"],
                ["Yes", "No"],
            ),
        )
    return None


def _copy_list(language: str, ru: list[str], uk: list[str], en: list[str]) -> list[str]:
    lang = str(language or "en").lower()
    if lang.startswith("ru"):
        return ru
    if lang.startswith("uk"):
        return uk
    return en


def _normalize(data: dict[str, Any], language: str, answers: list[str]) -> dict[str, Any]:
    extra_answers = [item for item in answers if not re.match(r"^(language|slides[_-]?count|numbering)\s*=", item, re.I)]
    if bool(data.get("ready_to_generate")) or len(extra_answers) >= MAX_QUESTIONS:
        ready_result = ready(language, answers, str(data.get("message") or ""))
        if data.get("format"):
            ready_result["format"] = data.get("format")
        return ready_result

    message = str(data.get("message") or "").strip()
    if not message:
        return ready(language, answers)

    field = str(data.get("field") or "").strip() or None
    suggestions = [str(item).strip() for item in (data.get("suggestions") or []) if str(item).strip()][:5]
    questions = [str(item).strip() for item in (data.get("questions") or []) if str(item).strip()][:MAX_QUESTIONS]
    if field in {"language", "slides_count", "slides-count", "numbering"}:
        field = "detail"
    if not field and not questions and not suggestions:
        return ready(language, answers, message)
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


def parse_numbering(answers: list[str] | None) -> bool | None:
    """True/False from numbering=Да. None = вопрос ещё не закрыт."""
    for raw in reversed(_clean_answers(answers)):
        match = re.match(r"^numbering\s*=\s*(.+)$", raw, re.I)
        if not match:
            continue
        value = match.group(1).strip().casefold()
        if value in _YES or value.startswith("да") or value.startswith("yes") or value.startswith("так"):
            return True
        if value in _NO or value.startswith("нет") or value.startswith("no") or value.startswith("ні"):
            return False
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
    fmt: str = "carousel",
    assets: list[str] | None = None,
) -> dict[str, Any]:
    cleaned = _clean_answers(answers)
    detected = language_mod.resolve_language(" ".join([topic, *cleaned]), language)
    resolved = chosen_language(topic, cleaned, detected)
    required = required_question(topic, cleaned, fmt, resolved)
    if required:
        required["format"] = fmt
        return required

    pasted = bool(brief_mod.lock(topic).get("slides"))
    extra_answers = [item for item in cleaned if not re.match(r"^(language|slides[_-]?count|numbering)\s*=", item, re.I)]
    if pasted or len(extra_answers) >= MAX_QUESTIONS:
        result = ready(resolved, cleaned)
        result["language"] = resolved
        result["format"] = fmt
        return result

    prompt = (
        "You brief a social design job. Language and slide count are already known. "
        "Ask one next question that makes the result more accurate: audience, goal, offer, key facts, tone, constraints, CTA, or what must not appear. "
        "Ask at least one such question unless the brief already has those facts. "
        "Do not ask language, slide count, numbering, brand handle, fonts, colors, or canvas format. "
        "If the brief is already specific, set ready_to_generate=true. "
        "Return JSON only: "
        '{"message":"","suggestions":[],"field":"","questions":[],"ready_to_generate":false,"format":""}. '
        "message and suggestions use the chosen language."
    )
    user = (
        f"Brief: {topic}\n"
        f"Format: {fmt}\n"
        f"Language: {resolved} ({language_mod.language_name(resolved)})\n"
        f"User images: {len(assets or [])}\n"
        f"Answers so far ({len(cleaned)}):\n"
        + ("\n".join(f"- {item}" for item in cleaned) if cleaned else "- none")
        + "\n\nAsk a precision question if audience, goal, offer, or key facts are still unclear."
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
    result["format"] = data.get("format") or fmt
    return result

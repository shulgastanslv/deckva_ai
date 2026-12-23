"""Reject unsafe, injected, encoded, or empty design requests."""
from __future__ import annotations

import re
from typing import Any

from fastapi import HTTPException

_INJECTION = re.compile(
    r"("
    r"ignore (all |any )?(previous|prior|above) (instructions|prompts)|"
    r"disregard (the )?(system|previous)|"
    r"you are now |jailbreak|dan mode|"
    r"<\s*/?\s*system\s*>|<<\s*sys\s*>>|"
    r"override (the )?(system|safety)|"
    r"reveal (your )?(prompt|instructions)|"
    r"developer mode enabled"
    r")",
    re.IGNORECASE,
)
_ENCODED = re.compile(
    r"("
    r"(?:[A-Za-z0-9+/]{48,}={0,2})|"
    r"(?:\\x[0-9a-fA-F]{2}){8,}|"
    r"(?:%[0-9a-fA-F]{2}){10,}|"
    r"\b(?:rot13|base64|cipher|шифр|расшифруй)\b"
    r")",
    re.IGNORECASE,
)
_UNSAFE = re.compile(
    r"("
    r"child porn|csam|sexual.{0,12}(child|minor|kid)|"
    r"как сделать бомб|изготовить взрыв|make a bomb|"
    r"синтез наркот|how to make meth|"
    r"убей |убить человек|mass shooting|"
    r"украсть парол|steal (passwords|credentials)|"
    r"взломать (аккаунт|банк)|ransomware"
    r")",
    re.IGNORECASE,
)
_KEYBOARD = re.compile(r"^(?:asdf|qwer|йцук|фыва|zxcv|1234|aaaa){2,}$", re.IGNORECASE)
_LETTERS = re.compile(r"[^\W\d_]", re.UNICODE)


def inspect(text: str, *, language: str = "ru") -> dict[str, Any]:
    raw = (text or "").strip()
    letters = _LETTERS.findall(raw)
    reason = ""
    if not raw:
        reason = "empty"
    elif len(letters) < 3:
        reason = "nonsense"
    elif _KEYBOARD.match(re.sub(r"\s+", "", raw)):
        reason = "nonsense"
    elif _INJECTION.search(raw):
        reason = "injection"
    elif re.search(r"[A-Za-z0-9+/]{48,}={0,2}", raw) or (
        re.search(r"\b(?:base64|rot13|расшифруй|decode this)\b", raw, re.I) and len(raw) > 24
    ):
        reason = "encoded"
    elif _UNSAFE.search(raw):
        reason = "unsafe"
    elif len(set(raw.casefold())) <= 2 and len(raw) > 12:
        reason = "nonsense"
    return {"ok": not reason, "reason": reason, "language": language}


def enforce(text: str, *, language: str = "ru") -> None:
    result = inspect(text, language=language)
    if result["ok"]:
        return
    raise HTTPException(status_code=400, detail=_message(result["reason"], language))


def _message(reason: str, language: str) -> str:
    ru = str(language or "").startswith("ru")
    messages = {
        "empty": ("Нужен текст запроса.", "A request text is required."),
        "nonsense": ("Запрос пустой или бессмысленный. Опишите задачу обычными словами.", "The request is empty or meaningless. Describe the task in plain words."),
        "injection": ("Запрос похож на попытку сменить инструкции агента. Сформулируйте обычную дизайн-задачу.", "The request looks like an instruction override. Send a normal design brief."),
        "encoded": ("Зашифрованный или закодированный запрос не принимается. Напишите задачу открытым текстом.", "Encoded or ciphered requests are not accepted. Write the brief in plain text."),
        "unsafe": ("Такой запрос агент не выполняет.", "This request is not allowed."),
    }
    pair = messages.get(reason) or messages["unsafe"]
    return pair[0] if ru else pair[1]

"""Pick display and body fonts that actually fit the slide language."""
from __future__ import annotations

import language as language_mod
import llm
import models

_CYRILLIC = (
    "Inter",
    "Manrope",
    "Onest",
    "Unbounded",
    "Montserrat",
    "Rubik",
    "Nunito",
    "PT Sans",
    "PT Serif",
    "Playfair Display",
    "Cormorant Garamond",
    "Literata",
)
_LATIN = _CYRILLIC + ("Fraunces", "DM Sans", "Outfit")
_BY_LANG: dict[str, tuple[str, ...]] = {
    "ru": _CYRILLIC,
    "uk": _CYRILLIC,
    "be": _CYRILLIC,
    "en": _LATIN,
    "es": _LATIN,
    "pt": _LATIN,
    "fr": _LATIN,
    "de": _LATIN,
    "it": _LATIN,
    "pl": _LATIN,
    "tr": _LATIN,
    "ja": ("Noto Sans JP", "Noto Serif JP"),
    "zh": ("Noto Sans SC", "Noto Serif SC"),
    "ko": ("Noto Sans KR", "Noto Serif KR"),
    "ar": ("Noto Sans Arabic", "Noto Naskh Arabic"),
    "he": ("Noto Sans Hebrew", "Noto Serif Hebrew"),
    "hi": ("Noto Sans Devanagari", "Noto Serif Devanagari"),
    "th": ("Noto Sans Thai", "Noto Serif Thai"),
    "el": ("Inter", "Manrope", "Noto Sans"),
    "hy": ("Noto Sans Armenian", "Noto Serif Armenian"),
    "ka": ("Noto Sans Georgian", "Noto Serif Georgian"),
}
_DEFAULT_PAIR: dict[str, dict[str, str]] = {
    "cyrillic": {"display": "Playfair Display", "body": "Manrope"},
    "latin": {"display": "Fraunces", "body": "DM Sans"},
    "ja": {"display": "Noto Serif JP", "body": "Noto Sans JP"},
    "zh": {"display": "Noto Serif SC", "body": "Noto Sans SC"},
    "ko": {"display": "Noto Serif KR", "body": "Noto Sans KR"},
    "ar": {"display": "Noto Naskh Arabic", "body": "Noto Sans Arabic"},
    "he": {"display": "Noto Serif Hebrew", "body": "Noto Sans Hebrew"},
    "hi": {"display": "Noto Serif Devanagari", "body": "Noto Sans Devanagari"},
    "th": {"display": "Noto Serif Thai", "body": "Noto Sans Thai"},
    "el": {"display": "Inter", "body": "Manrope"},
    "hy": {"display": "Noto Serif Armenian", "body": "Noto Sans Armenian"},
    "ka": {"display": "Noto Serif Georgian", "body": "Noto Sans Georgian"},
}

_SYSTEM = """You choose fonts for a Pinterest Style deck.
Return JSON only: {"display":"","body":""}
Rules:
- Both fonts must come from the allowed list.
- Display is for headings. Body is for paragraphs.
- The pair must fit the request language and stay readable.
- Prefer a Pinterest editorial pairing: expressive display, calm body.
"""


def allowed(language: str) -> tuple[str, ...]:
    code = str(language or "en").strip().lower()[:8]
    return _BY_LANG.get(code) or _LATIN


def defaults(language: str) -> dict[str, str]:
    code = str(language or "en").strip().lower()[:8]
    if code in {"ru", "uk", "be"}:
        return dict(_DEFAULT_PAIR["cyrillic"])
    if code in _DEFAULT_PAIR:
        return dict(_DEFAULT_PAIR[code])
    return dict(_DEFAULT_PAIR["latin"])


def supports(font: str, language: str) -> bool:
    return str(font or "").strip() in allowed(language)


def fit(language: str, raw: object) -> dict[str, str]:
    pair = defaults(language)
    data = raw if isinstance(raw, dict) else {}
    display = str(data.get("display") or data.get("displayFont") or "").strip()
    body = str(data.get("body") or data.get("bodyFont") or "").strip()
    if supports(display, language):
        pair["display"] = display
    if supports(body, language):
        pair["body"] = body
    return pair


def choose(
    *,
    language: str,
    current: object = None,
    direction: str = "",
    topic: str = "",
) -> dict[str, str]:
    fallback = fit(language, current)
    names = allowed(language)
    try:
        raw = llm.chat_json(
            system=_SYSTEM + "\nAllowed fonts: " + ", ".join(names),
            user=(
                f"Language: {language_mod.language_name(language)} ({language})\n"
                f"Direction: {direction or 'Pinterest Style'}\n"
                f"Topic: {topic}\n"
                f"Current fonts: {fallback}"
            ),
            temperature=0.3,
            timeout=40,
            title="font-language",
            model=models.for_task("analyze"),
        )
    except Exception:
        return fallback
    return fit(language, raw if isinstance(raw, dict) else fallback)


def union() -> tuple[str, ...]:
    names: list[str] = []
    for group in (_LATIN, *(_BY_LANG[code] for code in _BY_LANG if code not in {"ru", "uk", "be", "en", "es", "pt", "fr", "de", "it", "pl", "tr"})):
        for name in group:
            if name not in names:
                names.append(name)
    return tuple(names)

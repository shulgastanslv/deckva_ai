"""Detect the user's language from the request text."""
from __future__ import annotations

import re
import unicodedata

_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)

_SCRIPT_LANG = (
    ("HIRAGANA", "ja"),
    ("KATAKANA", "ja"),
    ("HANGUL", "ko"),
    ("CJK", "zh"),
    ("ARABIC", "ar"),
    ("HEBREW", "he"),
    ("DEVANAGARI", "hi"),
    ("THAI", "th"),
    ("GREEK", "el"),
    ("ARMENIAN", "hy"),
    ("GEORGIAN", "ka"),
)

_LATIN_MARKERS = {
    "es": (" el ", " la ", " los ", " las ", " que ", " para ", " una ", " del ", " cómo ", " como "),
    "pt": (" não ", " uma ", " para ", " você ", " como ", " mais "),
    "fr": (" les ", " des ", " une ", " pour ", " dans ", " est ", " que ", " avec "),
    "de": (" der ", " die ", " das ", " und ", " für ", " nicht ", " mit ", " ein "),
    "it": (" che ", " per ", " una ", " sono ", " della ", " come ", " non "),
    "pl": (" nie ", " się ", " jest ", " oraz ", " jak ", " dla "),
    "tr": (" bir ", " ve ", " için ", " bu ", " nasıl "),
}


def _script_name(char: str) -> str:
    try:
        name = unicodedata.name(char)
    except ValueError:
        return ""
    return name.split(" ", 1)[0]


def detect_language(text: str) -> str | None:
    raw = (text or "").strip()
    if not raw:
        return None

    counts: dict[str, int] = {}
    letters = 0
    for char in raw:
        if not char.isalpha():
            continue
        letters += 1
        script = _script_name(char)
        counts[script] = counts.get(script, 0) + 1
    if not letters:
        return None

    cyrillic = counts.get("CYRILLIC", 0)
    if cyrillic / letters >= 0.3:
        low = raw.casefold()
        if any(mark in low for mark in ("ї", "є", "ґ", "і")):
            return "uk"
        if any(word in low for word in ("зроби", "каву", "будь ласка", "дякую", "що ", " це ")):
            return "uk"
        if "ў" in low:
            return "be"
        return "ru"

    for script, lang in _SCRIPT_LANG:
        if counts.get(script, 0) / letters >= 0.3:
            return lang

    padded = f" {raw.casefold()} "
    scores = {
        lang: sum(padded.count(marker) for marker in markers)
        for lang, markers in _LATIN_MARKERS.items()
    }
    best = max(scores, key=scores.get)
    if scores[best] >= 2:
        return best
    if counts.get("LATIN", 0) / letters >= 0.5:
        return "en"
    return None


def resolve_language(text: str, requested: str | None = None) -> str:
    detected = detect_language(text)
    if detected:
        return detected
    hint = str(requested or "").strip().lower()
    if hint:
        return hint[:8]
    return "en"


def language_name(code: str) -> str:
    names = {
        "ru": "Russian",
        "en": "English",
        "uk": "Ukrainian",
        "be": "Belarusian",
        "es": "Spanish",
        "pt": "Portuguese",
        "fr": "French",
        "de": "German",
        "it": "Italian",
        "pl": "Polish",
        "tr": "Turkish",
        "ar": "Arabic",
        "zh": "Chinese",
        "ja": "Japanese",
        "ko": "Korean",
        "hi": "Hindi",
    }
    return names.get((code or "").lower(), code or "English")

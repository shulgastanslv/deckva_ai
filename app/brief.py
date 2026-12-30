"""Read a request: language, format, files, locks, and clarifying questions."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException

import files as files_mod
import llm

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

_LANG_LABELS = {
    "ru": ("ru", "рус", "русск", "russian", "российск"),
    "en": ("en", "eng", "english", "англ"),
    "uk": ("uk", "ua", "укр", "ukrainian", "украин", "україн"),
    "be": ("be", "bel", "belarus", "беларус", "белорус"),
    "es": ("es", "spanish", "español", "испан"),
    "de": ("de", "german", "deutsch", "немец", "німец"),
    "fr": ("fr", "french", "français", "франц"),
    "pl": ("pl", "polish", "polski", "польск"),
    "pt": ("pt", "portuguese", "português", "португ"),
    "it": ("it", "italian", "italiano", "итальян"),
    "tr": ("tr", "turkish", "türk", "турец"),
}

_EXPLICIT_LANG = (
    ("en", ("на английск", "in english", "english language", "англійськ", "англомов")),
    ("ru", ("на русском", "на российск", "in russian", "російськ", "русскоязыч")),
    ("uk", ("на украинск", "українськ", "in ukrainian", "украиноязыч")),
    ("be", ("на белорус", "на беларус", "in belarusian")),
    ("es", ("на испанск", "in spanish")),
    ("de", ("на немецк", "in german")),
    ("fr", ("на француз", "in french")),
)


def code_from_label(value: str) -> str | None:
    low = str(value or "").strip().casefold()
    if not low:
        return None
    if low in _LANG_LABELS:
        return low
    for code, markers in _LANG_LABELS.items():
        if any(marker in low for marker in markers):
            return code
    return None


def from_answers(answers: list[str] | None) -> str | None:
    for raw in reversed(answers or []):
        text = str(raw or "").strip()
        if not text:
            continue
        if text.casefold().startswith("language="):
            return code_from_label(text.split("=", 1)[1])
    return None


def explicit_in_text(text: str) -> str | None:
    low = f" {(text or '').casefold()} "
    for code, markers in _EXPLICIT_LANG:
        if any(marker in low for marker in markers):
            return code
    return None


def resolve_language(text: str, requested: str | None = None) -> str:
    chosen = explicit_in_text(text)
    if chosen:
        return chosen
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

FORMATS = ("carousel", "text", "ad", "reel", "presentation", "image", "video")

_FORMAT_HINTS = (
    ("carousel", ("карусел", "carousel", "слайды для инст", "instagram slides")),
    ("reel", ("рилс", "reels", "reel", "tiktok", "тикток", "shorts", "шортс")),
    ("ad", ("реклам", "креатив", "ad creative", "ads ", "баннер", "таргет")),
    ("presentation", ("презентац", "pitch deck", "питч", "слайды для выступ", "slides for")),
    ("video", ("видео", "video", "ролик")),
    ("image", ("картинк", "изображен", "постер", "обложк", "image of", "generate image")),
    ("text", ("пост ", "подпись", "caption", "текст для", "напиши текст", "copy for")),
)

_SLIDE_SPLIT = re.compile(
    r"(?:^|\n)\s*(?:слайд|slide|кадр|scene)\s*(\d+)\s*[:.\-–)]\s*",
    re.IGNORECASE,
)
_NUMBERED = re.compile(r"(?:^|\n)\s*(\d{1,2})[.)]\s+")


def guess_format(text: str, requested: str | None = None) -> str:
    raw = str(requested or "").strip().lower()
    if raw in FORMATS:
        return raw
    blob = f" {(text or '').casefold()} "
    for fmt, hints in _FORMAT_HINTS:
        if any(hint in blob for hint in hints):
            return fmt
    return "carousel" if raw in {"", "auto"} else "carousel"


def parse_user_copy(text: str) -> list[dict[str, str]]:
    raw = (text or "").strip()
    if not raw:
        return []

    parts = _SLIDE_SPLIT.split(raw)
    slides: list[dict[str, str]] = []
    if len(parts) >= 3:
        # split keeps numbers: [preamble, n, body, n, body...]
        for index in range(1, len(parts) - 1, 2):
            body = parts[index + 1].strip()
            if body:
                slides.append(_slide_from_block(body))
        return slides if len(slides) >= 2 else []

    numbered = list(_NUMBERED.finditer(raw))
    if len(numbered) >= 2:
        for i, match in enumerate(numbered):
            start = match.end()
            end = numbered[i + 1].start() if i + 1 < len(numbered) else len(raw)
            body = raw[start:end].strip()
            if body:
                slides.append(_slide_from_block(body))
        return slides if len(slides) >= 2 else []
    return []


def _slide_from_block(body: str) -> dict[str, str]:
    lines = [line.strip(" -•\t") for line in body.splitlines() if line.strip()]
    heading = lines[0] if lines else body.strip()
    about = " ".join(lines[1:]).strip()
    return {"heading": heading[:180], "about": about[:400]}


_SLIDES = re.compile(
    r"(?:на\s+)?(\d{1,2})\s*(?:слайд(?:а|ов)?|slides?|кадр(?:а|ов)?|страниц)",
    re.IGNORECASE,
)
_BRAND = re.compile(
    r"(?:для бренда|бренд|brand|для)\s+[@«\"]?([A-Za-zА-Яа-яЁё0-9._-]{2,40})",
    re.IGNORECASE,
)
_HANDLE = re.compile(r"@[A-Za-z0-9._]{2,32}")

_COLORS = (
    ("blue", ("син", "голуб", "blue", "navy")),
    ("red", ("красн", "алы", "red", "бордов")),
    ("green", ("зелен", "зелён", "green", "изумруд")),
    ("black", ("черн", "чёрн", "black", "темн", "тёмн")),
    ("white", ("бел", "white", "светл")),
    ("beige", ("беж", "beige", "песоч")),
    ("orange", ("оранж", "orange")),
    ("pink", ("розов", "pink")),
    ("purple", ("фиолет", "purple", "lilac", "сирен")),
    ("yellow", ("желт", "жёлт", "yellow")),
)

_PLATFORMS = (
    ("story", ("сторис", "stories", "tiktok", "тикток", "рилс", "reels")),
    ("square", ("квадрат", "square", "telegram", "телеграм")),
    ("wide", ("linkedin", "широкий", "16:9", "презентац")),
    ("pin", ("instagram", "инстаграм", "карусел", "pin")),
)


def extract(text: str) -> dict[str, Any]:
    raw = text or ""
    low = raw.casefold()
    found: dict[str, Any] = {
        "format": guess_format(raw, "auto"),
        "slides_count": None,
        "color": None,
        "palette": None,
        "brand": None,
        "platform": None,
        "canvas": None,
        "tone": None,
    }
    slides = _SLIDES.search(raw)
    if slides:
        found["slides_count"] = max(1, min(20, int(slides.group(1))))
    for name, markers in _COLORS:
        if any(marker in low for marker in markers):
            found["color"] = name
            break
    handle = _HANDLE.search(raw)
    if handle:
        found["brand"] = handle.group(0)
    else:
        brand = _BRAND.search(raw)
        if brand and brand.group(1).casefold() not in {"бренда", "бренд", "brand"}:
            found["brand"] = brand.group(1)
    for canvas, markers in _PLATFORMS:
        if any(marker in low for marker in markers):
            found["canvas"] = canvas
            found["platform"] = canvas
            break
    if any(word in low for word in ("креатив", "creative", "дерзк", "ярк")):
        found["tone"] = "creative"
    elif any(word in low for word in ("строг", "минимал", "editorial", "редакц")):
        found["tone"] = "editorial"
    return found


def merge(payload: dict[str, Any], extracted: dict[str, Any]) -> dict[str, Any]:
    next_payload = dict(payload)
    text_format = extracted.get("format")
    requested = str(payload.get("format") or "auto").strip().lower()
    if requested in {"", "auto"} and text_format:
        next_payload["format"] = text_format
    if extracted.get("slides_count"):
        next_payload["slides_count"] = extracted["slides_count"]
    if extracted.get("brand") and not str(payload.get("brand") or "").strip():
        next_payload["brand"] = extracted["brand"]
    if extracted.get("color"):
        next_payload["color"] = extracted.get("color")
    if extracted.get("canvas") and not payload.get("canvas_format"):
        next_payload["canvas_format"] = extracted["canvas"]
    if extracted.get("tone"):
        next_payload["tone"] = extracted["tone"]
    answers = list(payload.get("answers") or [])
    if extracted.get("slides_count"):
        answers.append(f"slides_count={extracted['slides_count']}")
    if extracted.get("brand"):
        answers.append(f"brand={extracted['brand']}")
    next_payload["answers"] = answers
    next_payload["extracted"] = extracted
    return next_payload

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
    extracted = extract(raw)
    lines = parse_slide_lines(raw)
    pasted = parse_user_copy(raw)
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


@dataclass(frozen=True)
class Prepared:
    topic: str
    answers: list[str]
    assets: list[str]
    references: list[str]
    language: str
    fmt: str
    payload: dict[str, Any]


def prepare(payload: dict[str, Any]) -> Prepared:
    topic = str(payload.get("prompt") or payload.get("topic") or "").strip()
    if not topic:
        raise HTTPException(status_code=400, detail="Нужен текст запроса.")
    answers = _strings(payload.get("answers"))
    assets = _strings(payload.get("assets"))[:8]
    references = _strings(payload.get("references"))[:8]
    digest = files_mod.read_files(payload.get("files") if isinstance(payload.get("files"), list) else [])
    if digest.get("text"):
        enforce(str(digest["text"])[:2000], language=str(payload.get("language") or "ru"))
    detected = resolve_language(
        " ".join([topic, *answers, str(digest.get("text") or "")[:500]]),
        str(payload.get("language") or "") or None,
    )
    language = (
        from_answers(answers)
        or explicit_in_text(topic)
        or detected
    )
    enforce(topic, language=language)
    merged = merge(payload, extract(" ".join([topic, *answers])))
    merged["sources"] = digest
    merged["suggested_formats"] = files_mod.suggest_formats(digest, topic) if digest.get("files") else []
    fmt = guess_format(topic, str(merged.get("format") or "auto"))
    if fmt == "carousel" and str(payload.get("format") or "auto") in {"", "auto"} and merged["suggested_formats"]:
        named = guess_format(topic, "auto")
        if named == "carousel" and not any(word in topic.casefold() for word in ("карусел", "carousel")):
            fmt = str(merged["suggested_formats"][0]["format"])
    answers = _strings(merged.get("answers") or answers)
    if digest.get("brief"):
        answers.append("File facts:\n" + str(digest["brief"]))
        topic = topic + "\n\nFacts from files:\n" + str(digest["brief"])
    return Prepared(topic, answers, assets, references, language, fmt, merged)


def _strings(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item.strip() for item in value if isinstance(item, str) and item.strip()]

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
    return from_answers(answers) or explicit_in_text(topic) or fallback


def known_slides_count(topic: str, answers: list[str] | None) -> int | None:
    counted = parse_slides_count(answers)
    if counted:
        return counted
    extracted = extract(topic).get("slides_count")
    if extracted:
        return int(extracted)
    locked = lock(topic)
    if locked.get("slides"):
        return int(locked.get("slides_count") or len(locked["slides"]))
    return None


def required_question(topic: str, answers: list[str], fmt: str, ask_language: str) -> dict[str, Any] | None:
    if not from_answers(answers) and not explicit_in_text(topic):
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
        suggestions = ["4", "6", "8", "10"] if fmt == "presentation" else ["4", "6", "8", "10"]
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
    detected = resolve_language(" ".join([topic, *cleaned]), language)
    resolved = chosen_language(topic, cleaned, detected)
    required = required_question(topic, cleaned, fmt, resolved)
    if required:
        required["format"] = fmt
        return required

    pasted = bool(lock(topic).get("slides"))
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
        f"Language: {resolved} ({language_name(resolved)})\n"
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

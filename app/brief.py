"""Простой бриф карусели: фиксированная очередь вопросов → ответы → generate."""
from __future__ import annotations

import re
from typing import Any

# Порядок важен: спрашиваем только то, чего ещё нет.
STEPS: list[dict[str, Any]] = [
    {
        "id": "slides_count",
        "message": {
            "ru": "Сколько слайдов в карусели?",
            "en": "How many slides in the carousel?",
        },
        "suggestions": {
            "ru": ["5", "6", "7", "8"],
            "en": ["5", "6", "7", "8"],
        },
    },
    {
        "id": "brand",
        "message": {
            "ru": "Нужен brand / ник на слайдах?",
            "en": "Show a brand / handle on slides?",
        },
        "suggestions": {
            "ru": ["без brand", "@deckva", "свой ник"],
            "en": ["no brand", "@deckva", "custom handle"],
        },
    },
    {
        "id": "counter",
        "message": {
            "ru": "Показывать счётчик слайдов (01 / 06)?",
            "en": "Show slide counter (01 / 06)?",
        },
        "suggestions": {
            "ru": ["да", "нет"],
            "en": ["yes", "no"],
        },
    },
    {
        "id": "next",
        "message": {
            "ru": "Стрелка / next-текст внизу?",
            "en": "Arrow / next text at the bottom?",
        },
        "suggestions": {
            "ru": ["→", "↗", "далее", "без стрелки"],
            "en": ["→", "↗", "next", "no arrow"],
        },
    },
    {
        "id": "tone",
        "message": {
            "ru": "Какой тон текстов?",
            "en": "What tone for the copy?",
        },
        "suggestions": {
            "ru": ["спокойный", "дерзкий", "экспертный"],
            "en": ["calm", "bold", "expert"],
        },
    },
]

_YES = {"да", "yes", "y", "true", "1", "ок", "ok", "нужен", "нужно", "показывать", "show"}
_NO = {
    "нет",
    "no",
    "n",
    "false",
    "0",
    "без",
    "без brand",
    "без бренда",
    "no brand",
    "скрыть",
    "не показывать",
    "без стрелки",
    "no arrow",
    "none",
}


def _lang(language: str) -> str:
    return "en" if str(language or "ru").lower().startswith("en") else "ru"


def _msg(step: dict[str, Any], language: str) -> str:
    lang = _lang(language)
    block = step.get("message") or {}
    return str(block.get(lang) or block.get("ru") or "")


def _suggestions(step: dict[str, Any], language: str) -> list[str]:
    lang = _lang(language)
    block = step.get("suggestions") or {}
    raw = block.get(lang) or block.get("ru") or []
    return [str(x) for x in raw]


def _truthy(raw: str) -> bool | None:
    s = raw.strip().casefold()
    if s in _YES or s.startswith("да") or s.startswith("yes"):
        return True
    if s in _NO or s.startswith("нет") or s.startswith("no") or "без" in s:
        return False
    return None


def _parse_slides(raw: str) -> int | None:
    m = re.search(r"(\d{1,2})", raw)
    if not m:
        return None
    n = int(m.group(1))
    if 1 <= n <= 20:
        return n
    return None


def _parse_brand(raw: str) -> tuple[bool, str | None]:
    """Return (show_brand, brand_value)."""
    s = raw.strip()
    low = s.casefold()
    if low in _NO or low.startswith("без") or low in {"no brand", "none", "-"}:
        return False, None
    if low in {"свой ник", "custom handle", "свой", "custom"}:
        return True, None  # покажем, ник подставят отдельно / в generate
    if low in {"да", "yes", "нужен", "нужно"}:
        return True, None
    # "да · @studio" / "brand=@x" / "@studio"
    m = re.search(r"(@[\w.\-]+)", s)
    if m:
        return True, m.group(1)
    if s and low not in _YES:
        brand = s if s.startswith("@") else s
        return True, brand
    return True, "@deckva"


def _parse_next(raw: str) -> tuple[bool, str]:
    s = raw.strip()
    low = s.casefold()
    if low in _NO or "без" in low or low in {"no arrow", "none", "-"}:
        return False, ""
    # single glyph or short word
    if len(s) <= 12:
        return True, s
    return True, "→"


_KV_KEYS = frozenset(
    {
        "slides_count",
        "brand",
        "counter",
        "next",
        "arrow",
        "tone",
        "show_brand",
        "show_counter",
        "show_arrow",
    }
)


def _normalize_kv_key(key: str) -> str:
    key = key.lower()
    if key == "arrow":
        return "next"
    if key == "show_brand":
        return "brand"
    return key


def parse_kv(answers: list[str]) -> dict[str, str]:
    """Extract explicit key=value / key: value pairs from answers."""
    out: dict[str, str] = {}
    for a in answers:
        m = re.match(r"^(\w+)\s*[=:]\s*(.+)$", a.strip(), flags=re.IGNORECASE)
        if not m:
            continue
        raw_key = m.group(1).lower()
        if raw_key not in _KV_KEYS:
            continue
        out[_normalize_kv_key(raw_key)] = m.group(2).strip()
    return out


def _is_kv_answer(raw: str) -> bool:
    m = re.match(r"^(\w+)\s*[=:]\s*(.+)$", raw.strip(), flags=re.IGNORECASE)
    return bool(m and m.group(1).lower() in _KV_KEYS)


def build_brief(answers: list[str] | None) -> dict[str, Any]:
    """
    Собирает brief из ответов.
    Ответы либо по порядку STEPS, либо с префиксом id=...
    """
    cleaned = [a.strip() for a in (answers or []) if isinstance(a, str) and a.strip()]
    kv = parse_kv(cleaned)
    positional = [a for a in cleaned if not _is_kv_answer(a)]

    brief: dict[str, Any] = {
        "slides_count": None,
        "show_brand": None,
        "brand": None,
        "show_counter": None,
        "show_arrow": None,
        "arrow": "→",
        "tone": None,
    }

    # apply kv first
    if "slides_count" in kv:
        brief["slides_count"] = _parse_slides(kv["slides_count"])
    if "brand" in kv:
        show, val = _parse_brand(kv["brand"])
        brief["show_brand"] = show
        brief["brand"] = val
    if "counter" in kv:
        t = _truthy(kv["counter"])
        if t is not None:
            brief["show_counter"] = t
    if "next" in kv:
        show, arrow = _parse_next(kv["next"])
        brief["show_arrow"] = show
        brief["arrow"] = arrow
    if "tone" in kv:
        brief["tone"] = kv["tone"].strip()

    pos_i = 0
    for step in STEPS:
        sid = step["id"]
        already = False
        if sid == "slides_count":
            already = brief["slides_count"] is not None
        elif sid == "brand":
            already = brief["show_brand"] is not None
        elif sid == "counter":
            already = brief["show_counter"] is not None
        elif sid == "next":
            already = brief["show_arrow"] is not None
        elif sid == "tone":
            already = brief["tone"] is not None
        if already:
            continue
        if pos_i >= len(positional):
            break
        raw = positional[pos_i]
        pos_i += 1
        if sid == "slides_count":
            brief["slides_count"] = _parse_slides(raw) or 6
        elif sid == "brand":
            show, val = _parse_brand(raw)
            brief["show_brand"] = show
            brief["brand"] = val
        elif sid == "counter":
            t = _truthy(raw)
            brief["show_counter"] = True if t is None else t
        elif sid == "next":
            show, arrow = _parse_next(raw)
            brief["show_arrow"] = show
            brief["arrow"] = arrow
        elif sid == "tone":
            brief["tone"] = raw.strip()

    return brief


def next_question(brief: dict[str, Any], language: str = "ru") -> dict[str, Any] | None:
    for step in STEPS:
        sid = step["id"]
        if sid == "slides_count" and brief.get("slides_count") is None:
            return {
                "field": sid,
                "message": _msg(step, language),
                "suggestions": _suggestions(step, language),
            }
        if sid == "brand" and brief.get("show_brand") is None:
            return {
                "field": sid,
                "message": _msg(step, language),
                "suggestions": _suggestions(step, language),
            }
        if sid == "counter" and brief.get("show_counter") is None:
            return {
                "field": sid,
                "message": _msg(step, language),
                "suggestions": _suggestions(step, language),
            }
        if sid == "next" and brief.get("show_arrow") is None:
            return {
                "field": sid,
                "message": _msg(step, language),
                "suggestions": _suggestions(step, language),
            }
        if sid == "tone" and brief.get("tone") is None:
            return {
                "field": sid,
                "message": _msg(step, language),
                "suggestions": _suggestions(step, language),
            }
    return None


def _unanswered_ids(brief: dict[str, Any]) -> list[str]:
    ids: list[str] = []
    if brief.get("slides_count") is None:
        ids.append("slides_count")
    if brief.get("show_brand") is None:
        ids.append("brand")
    if brief.get("show_counter") is None:
        ids.append("counter")
    if brief.get("show_arrow") is None:
        ids.append("next")
    if brief.get("tone") is None:
        ids.append("tone")
    return ids


def analyze(topic: str, language: str = "ru", answers: list[str] | None = None) -> dict[str, Any]:
    """Детерминированный analyze: один вопрос за раз, пока бриф не полный."""
    _ = topic  # тема нужна клиенту/генерации; на выбор шагов не влияет
    brief = build_brief(answers)
    remaining = _unanswered_ids(brief)
    step = next_question(brief, language)

    if step is None:
        lang = _lang(language)
        done = (
            "Можно генерировать карусель."
            if lang == "ru"
            else "Ready to generate the carousel."
        )
        return {
            "message": done,
            "suggestions": [],
            "questions": [],
            "field": None,
            "brief": finalize_brief(brief),
            "ready_to_generate": True,
        }

    return {
        "message": step["message"],
        "suggestions": step["suggestions"],
        "questions": remaining,
        "field": step["field"],
        "brief": brief,
        "ready_to_generate": False,
    }


def finalize_brief(brief: dict[str, Any]) -> dict[str, Any]:
    """Defaults for anything still empty (если клиент скипнул)."""
    out = dict(brief)
    if out.get("slides_count") is None:
        out["slides_count"] = 6
    if out.get("show_brand") is None:
        out["show_brand"] = True
    if out.get("brand") is None and out["show_brand"]:
        out["brand"] = "@deckva"
    if not out["show_brand"]:
        out["brand"] = None
    if out.get("show_counter") is None:
        out["show_counter"] = True
    if out.get("show_arrow") is None:
        out["show_arrow"] = True
    if out.get("show_arrow") and not out.get("arrow"):
        out["arrow"] = "→"
    if not out.get("show_arrow"):
        out["arrow"] = ""
    if not out.get("tone"):
        out["tone"] = "спокойный"
    return out


def brief_to_questions(brief: dict[str, Any]) -> list[str]:
    """Правила для промпта generate."""
    b = finalize_brief(brief)
    lines = [
        f"slides_count={b['slides_count']}",
        f"tone={b['tone']}",
        f"show_brand={'да' if b['show_brand'] else 'нет'}",
        f"show_counter={'да' if b['show_counter'] else 'нет'}",
        f"show_arrow={'да' if b['show_arrow'] else 'нет'}",
    ]
    if b["show_brand"] and b.get("brand"):
        lines.append(f"brand={b['brand']}")
    if b["show_arrow"] and b.get("arrow"):
        lines.append(f"arrow={b['arrow']}")
    return lines


def apply_brief_to_meta(meta: dict[str, Any], brief: dict[str, Any]) -> dict[str, Any]:
    b = finalize_brief(brief)
    meta = dict(meta)
    meta["showBrand"] = bool(b["show_brand"])
    meta["showCounter"] = bool(b["show_counter"])
    meta["showArrow"] = bool(b["show_arrow"])
    if b["show_brand"] and b.get("brand"):
        meta["brand"] = b["brand"]
    elif not b["show_brand"]:
        meta["brand"] = ""
    if b["show_arrow"]:
        meta["arrow"] = b.get("arrow") or "→"
    else:
        meta["arrow"] = ""
    meta["tone"] = b.get("tone")
    return meta

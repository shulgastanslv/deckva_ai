"""Check slide copy, humanize it, and spread meaning across the deck."""
from __future__ import annotations

import json
import re
from typing import Any

import compose
import config
import llm

_WORD = re.compile(r"[^\W\d_]+", re.U)
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_BULLET = re.compile(r"^(?:[-*•–—]|\d+[.)])\s+")
_AI_VOICE = re.compile(
    r"(?i)\b("
    r"in today's|it's important to|delve|leverage|unlock|elevate|robust|"
    r"game[- ]changer|cutting[- ]edge|tapestry|"
    r"в современном мире|важно отметить|давайте разбер|не секрет что|"
    r"данный|осуществлять|является|в рамках|на сегодняшний день|"
    r"уникальн\w+ возможност|вывести на новый уровень"
    r")\b"
)
_GENERIC_OPEN = re.compile(
    r"(?i)^(введение|intro|introduction|о нас|about|welcome|добро пожаловать|"
    r"слайд\s*\d+|slide\s*\d+|обзор|overview|содержание)$"
)
_GENERIC_CLOSE = re.compile(
    r"(?i)^(итог|вывод|заключение|conclusion|summary|конец|the end|спасибо за внимание)$"
)
_THANKS = re.compile(r"(?i)^(спасибо|thanks|thank you|дякую|вопросы|questions)\b")
_CTA = re.compile(
    r"(?i)(сохрани|напиш|попробу|запиш|приход|заказ|смотр|листа|"
    r"\bsave\b|\bwrite\b|\btry\b|\bbook\b|\bcome\b|\border\b|\bfollow\b|\bshare\b)"
)
_COUNT_WORDS = {
    "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "два": 2, "две": 2, "три": 3, "четыре": 4, "пять": 5, "шесть": 6, "семь": 7, "восемь": 8,
}
_COUNT_PROMISE = re.compile(
    r"(?i)\b(\d+|two|three|four|five|six|seven|eight|два|две|три|четыре|пять|шесть|семь|восемь)\b"
    r".{0,24}\b(days?|steps?|rules?|tips?|points?|дн(?:я|ей|и)|день|шаг(?:а|ов|и)?|правил(?:а|о)?|совет(?:а|ов)?)\b"
)
_LABELED_LINE = re.compile(r"(?i)^(?:[-*•]\s*)?(?:day|день|step|шаг|rule|правил)\s*\d+")

_REWRITE_SYSTEM = """You are a human editor for slide decks.
Return JSON only:
{"slides":[{"heading":"","about":""}]}
Rules:
- Keep the same language, slide count, facts, and order of ideas.
- Write like a person talking. Short sentences. Concrete words from the brief.
- No em dashes, en dashes, or quotation marks.
- No stupid lists: do not turn one thought into bullets, do not dump 5+ generic points.
- Slide 1 is a hook. Middle slides each finish one thought. The last slide closes.
- The last slide closes the deck in the same visual system. Keep a real closing line if it is already there.
- The last slide body must say something concrete about the topic.
- Write only words the audience should read. Never leave slide instructions, placeholders, or lines like concluding slide.
- If a heading promises N days, steps, or rules, the body must list those N readable points.
- Do not invent prices, ratings, reviews, or numbers that are not in the brief.
- If a slide has locked copy, keep that wording.
"""


def run(
    slides: list[dict[str, Any]],
    *,
    fmt: str,
    language: str,
    topic: str,
    locked: dict[str, Any] | None = None,
    rewrite: bool = True,
) -> list[dict[str, Any]]:
    locked_map = _locked_map(locked)
    current = [_humanize_slide(slide, index, fmt, locked_map) for index, slide in enumerate(slides)]
    current = _spread(current, fmt, topic, locked_map)
    current = _arc(current, fmt, language, topic, locked_map)
    issues = check(current, fmt)
    if rewrite and issues:
        rewritten = _rewrite(current, fmt=fmt, language=language, topic=topic, locked_map=locked_map, issues=issues)
        if rewritten:
            current = [_humanize_slide(slide, index, fmt, locked_map) for index, slide in enumerate(rewritten)]
            current = _spread(current, fmt, topic, locked_map)
            current = _arc(current, fmt, language, topic, locked_map)
    return [compose.without_extra_copy(compose.normalize_slide(slide, index, fmt)) for index, slide in enumerate(current)]


def check(slides: list[dict[str, Any]], fmt: str) -> list[str]:
    issues: list[str] = []
    if not slides:
        return ["empty"]
    first = _copy_of(slides[0])
    last = _copy_of(slides[-1])
    if _GENERIC_OPEN.match(first["heading"]) or not first["heading"]:
        issues.append("hook")
    if not last["heading"] or _GENERIC_CLOSE.match(last["heading"]) or is_meta_copy(last["heading"]):
        issues.append("thanks" if fmt == "presentation" else "cta")
    headings = []
    for index, slide in enumerate(slides):
        copy = _copy_of(slide)
        blob = f"{copy['heading']}\n{copy['about']}"
        if "—" in blob or "–" in blob or '"' in blob or "«" in blob:
            issues.append(f"marks:{index}")
        if _AI_VOICE.search(blob):
            issues.append(f"voice:{index}")
        if _stupid_list(copy["about"], copy["heading"]):
            issues.append(f"list:{index}")
        if len(copy["heading"]) > 72:
            issues.append(f"long:{index}")
        if copy["heading"] and copy["heading"].casefold() == copy["about"].casefold():
            issues.append(f"repeat:{index}")
        if is_meta_copy(blob):
            issues.append(f"meta:{index}")
        promised = _promised_count(copy["heading"])
        if promised >= 3 and _plan_items(copy["about"]) < promised:
            issues.append(f"plan:{index}")
        if copy["heading"]:
            headings.append(copy["heading"].casefold())
        if index and not copy["about"] and not copy["heading"]:
            issues.append(f"empty:{index}")
    if fmt == "presentation" and slides:
        last = _copy_of(slides[-1])
        if not last["about"] or _THANKS.match(last["about"]) or is_meta_copy(last["about"]):
            issues.append("close")
    if len(headings) != len(set(headings)):
        issues.append("duplicate")
    return issues


def _humanize_slide(
    slide: dict[str, Any],
    index: int,
    fmt: str,
    locked_map: dict[int, dict[str, str]],
) -> dict[str, Any]:
    heading = compose.clean_copy(str(slide.get("heading") or ""))
    about = compose.clean_copy(str(slide.get("about") or ""))
    groups = []
    for group in slide.get("groups") or []:
        items = []
        for item in group.get("items") or []:
            next_item = dict(item)
            if next_item.get("kind") == "code":
                next_item["text"] = str(next_item.get("text") or "").strip()[:480]
            elif next_item.get("kind") == "chart":
                next_item["series"] = compose.chart_series(next_item.get("series"))
                next_item["chartType"] = compose.chart_type(next_item.get("chartType"))
            elif next_item.get("kind") == "table":
                columns, rows = compose.table_data(next_item.get("columns"), next_item.get("rows"))
                next_item["columns"] = columns
                next_item["rows"] = rows
            elif next_item.get("kind") not in {"image", "illustration"}:
                next_item["text"] = compose.clean_copy(str(next_item.get("text") or ""))
                next_item["about"] = compose.clean_copy(str(next_item.get("about") or ""))
                if is_meta_copy(next_item["text"]):
                    next_item["text"] = ""
                if is_meta_copy(next_item["about"]):
                    next_item["about"] = ""
                if next_item.get("kind") == "list":
                    next_item["text"] = _tame_list(next_item["text"], heading)
                    if not compose.looks_like_list(next_item["text"]):
                        next_item["kind"] = "body"
            items.append(next_item)
        groups.append({**group, "items": items})
    locked = locked_map.get(index)
    if locked:
        heading = compose.clean_copy(locked.get("heading") or heading)
        about = compose.clean_copy(locked.get("about") or about)
    if is_meta_copy(heading):
        heading = ""
    if is_meta_copy(about):
        about = ""
    about = _tame_list(about, heading)
    heading, about = _split_heading(heading, about)
    return {**slide, "heading": heading, "about": about, "groups": groups}


def _spread(
    slides: list[dict[str, Any]],
    fmt: str,
    topic: str,
    locked_map: dict[int, dict[str, str]],
) -> list[dict[str, Any]]:
    out = [dict(slide) for slide in slides]
    unused: list[str] = []
    for index, slide in enumerate(out):
        copy = _copy_of(slide)
        parts = _sentences(copy["about"])
        if index in locked_map or len(parts) < 2:
            continue
        if compose.looks_like_list(copy["about"]) or _labeled_plan(copy["about"]) or _promised_count(copy["heading"]) >= 3:
            continue
        later_empty = any(not _copy_of(item)["about"] for item in out[index + 1 :])
        if not later_empty and len(copy["about"]) < 280:
            continue
        unused.extend(parts[1:])
        out[index] = {**slide, "about": parts[0]}
    for index, slide in enumerate(out):
        if index in locked_map:
            continue
        copy = _copy_of(slide)
        heading = copy["heading"]
        about = copy["about"]
        if not heading:
            heading = _short(about or (unused.pop(0) if unused else topic), 56)
        if not about and unused and not compose.has_visual_payload(slide):
            about = unused.pop(0)
        elif not about and heading and not compose.has_visual_payload(slide):
            about = heading
            heading = _short(heading, 42)
        if heading.casefold() == about.casefold() and about:
            heading = _short(heading, 42)
        out[index] = _write_copy(slide, heading, about, fmt, index)
    return out


def _arc(
    slides: list[dict[str, Any]],
    fmt: str,
    language: str,
    topic: str,
    locked_map: dict[int, dict[str, str]],
) -> list[dict[str, Any]]:
    if not slides:
        return slides
    out = [dict(slide) for slide in slides]
    if 0 not in locked_map:
        first = _copy_of(out[0])
        heading = first["heading"]
        about = first["about"]
        same_topic = heading.casefold() == topic.strip().casefold()
        if not heading or _GENERIC_OPEN.match(heading) or (same_topic and len(_WORD.findall(heading)) > 8):
            heading = _hook(about or topic, language)
        if not about:
            about = _short(topic, 140)
        out[0] = _write_copy(out[0], heading, about, fmt, 0)
    last_index = len(out) - 1
    if last_index not in locked_map:
        last = _copy_of(out[last_index])
        heading = last["heading"]
        about = last["about"]
        if fmt == "presentation":
            if not heading or _GENERIC_CLOSE.match(heading) or is_meta_copy(heading):
                heading = _thanks(language)
            if not about or _GENERIC_CLOSE.match(about) or is_meta_copy(about) or _THANKS.match(about):
                about = _close(topic, language)
        else:
            if not heading or _GENERIC_CLOSE.match(heading) or is_meta_copy(heading):
                heading = _cta_heading(language)
            if not about or _GENERIC_CLOSE.match(about) or is_meta_copy(about):
                about = _cta(topic, language)
        out[last_index] = _write_copy(out[last_index], heading, about, fmt, last_index)
    return out


def _rewrite(
    slides: list[dict[str, Any]],
    *,
    fmt: str,
    language: str,
    topic: str,
    locked_map: dict[int, dict[str, str]],
    issues: list[str],
) -> list[dict[str, Any]] | None:
    payload = {
        "language": language,
        "format": fmt,
        "topic": topic[:2500],
        "issues": issues,
        "locked": [{"index": index + 1, **copy} for index, copy in locked_map.items()],
        "slides": [{"heading": slide.get("heading"), "about": slide.get("about")} for slide in slides],
    }
    try:
        raw = llm.chat_json(
            system=_REWRITE_SYSTEM,
            user=json.dumps(payload, ensure_ascii=False),
            temperature=0.35,
            timeout=70,
            title="orchestrate-copy",
            model=config.for_task("copy"),
        )
    except Exception:
        return None
    written = raw.get("slides") if isinstance(raw.get("slides"), list) else []
    if len(written) != len(slides):
        return None
    out = []
    for index, slide in enumerate(slides):
        fresh = written[index] if isinstance(written[index], dict) else {}
        if index in locked_map:
            out.append(slide)
            continue
        heading = str(fresh.get("heading") or slide.get("heading") or "").strip()
        about = str(fresh.get("about") or slide.get("about") or "").strip()
        if is_meta_copy(heading):
            heading = str(slide.get("heading") or "").strip()
        if is_meta_copy(about):
            about = str(slide.get("about") or "").strip()
        out.append({**slide, "heading": heading, "about": about})
    return out


def _write_copy(
    slide: dict[str, Any],
    heading: str,
    about: str,
    fmt: str,
    index: int,
    *,
    kind: str = "body",
) -> dict[str, Any]:
    heading = compose.clean_copy(heading)
    about = compose.clean_copy(about)
    body_kind = "list" if compose.looks_like_list(about) else kind
    groups = [{**group, "items": [dict(item) for item in group.get("items") or []]} for group in slide.get("groups") or []]
    heading_done = False
    about_done = False
    for group in groups:
        for item in group["items"]:
            if not heading_done and item.get("kind") == "heading":
                item["text"] = heading
                heading_done = True
            elif item.get("kind") in {"code", "mark"}:
                continue
            elif not about_done and item.get("kind") in {"body", "list", "quote", "cta"}:
                item["kind"] = body_kind
                item["text"] = about
                about_done = True
            elif item.get("kind") == "card":
                continue
            elif about_done and item.get("kind") in {"body", "list", "quote", "cta"} and str(item.get("text") or "").strip().casefold() == about.casefold():
                item["text"] = ""
    if heading and not heading_done:
        groups.append({
            "id": "heading",
            "box": {"x": 0.08, "y": 0.12, "w": 0.84, "h": 0.28},
            "items": [{"kind": "heading", "text": heading}],
        })
    if about and not about_done and not compose.has_visual_payload({**slide, "groups": groups}):
        groups.append({
            "id": "cta" if body_kind == "cta" else "paragraph",
            "box": {"x": 0.08, "y": 0.46, "w": 0.84, "h": 0.28},
            "items": [{"kind": body_kind, "text": about}],
        })
    return compose.without_extra_copy(compose.normalize_slide({**slide, "heading": heading, "about": about, "groups": groups}, index, fmt))


def _copy_of(slide: dict[str, Any]) -> dict[str, str]:
    heading = str(slide.get("heading") or "").strip()
    about = str(slide.get("about") or "").strip()
    kind = "body"
    for group in slide.get("groups") or []:
        for item in group.get("items") or []:
            if not heading and item.get("kind") == "heading":
                heading = str(item.get("text") or "").strip()
            if item.get("kind") in {"body", "list", "quote", "cta", "card"}:
                kind = str(item.get("kind") or "body")
                if not about:
                    about = str(item.get("text") or item.get("about") or "").strip()
            if not about and item.get("kind") in {"chart", "table", "metric"}:
                about = str(slide.get("about") or "").strip()
    return {"heading": heading, "about": about, "kind": kind}


def _locked_map(locked: dict[str, Any] | None) -> dict[int, dict[str, str]]:
    out: dict[int, dict[str, str]] = {}
    for item in (locked or {}).get("slides") or []:
        index = int(item.get("index") or 0) - 1
        if index < 0:
            continue
        out[index] = {
            "heading": str(item.get("heading") or "").strip(),
            "about": str(item.get("about") or "").strip(),
        }
    return out


def _tame_list(text: str, heading: str) -> str:
    raw = str(text or "").strip()
    if not raw:
        return ""
    if not compose.looks_like_list(raw):
        return compose.clean_copy(raw)
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    items = [_BULLET.sub("", line).strip() for line in lines]
    if _stupid_list(raw, heading):
        joined = ". ".join(item.rstrip(".") for item in items if item)
        return compose.clean_copy(joined)
    kept = items[:7]
    return "\n".join(f"• {item}" for item in kept if item)


def _stupid_list(text: str, heading: str) -> bool:
    lines = [line.strip() for line in str(text or "").splitlines() if line.strip()]
    if len(lines) < 2:
        return False
    items = [_BULLET.sub("", line).strip() for line in lines]
    if len(items) < 2:
        return True
    if len(items) > 7:
        return True
    folded_heading = heading.casefold()
    if folded_heading and all(item.casefold() in folded_heading or folded_heading in item.casefold() for item in items):
        return True
    if all(len(_WORD.findall(item)) <= 2 for item in items) and len(items) >= 3:
        return _SOURCE_HEADING.search(heading) is None
    return False


_SOURCE_HEADING = re.compile(r"(?i)\b(источник|источники|sources?|ссылк|references?)\b")
_CODE_TOPIC = re.compile(r"(?i)\b(код|code|python|javascript|typescript|rust|sql|api)\b")
_GUIDE_TOPIC = re.compile(r"(?i)\b(гайд|guide|how to|tutorial|инструкц|roadmap)\b")


def shape_for_brief(slides: list[dict[str, Any]], topic: str, fmt: str) -> list[dict[str, Any]]:
    blob = str(topic or "")
    out = []
    for index, slide in enumerate(slides):
        current = compose.normalize_slide(slide, index, fmt)
        groups = []
        for group in current.get("groups") or []:
            items = []
            for item in group.get("items") or []:
                next_item = dict(item)
                text = str(next_item.get("text") or "")
                if _CODE_TOPIC.search(blob) and next_item.get("kind") in {"body", "quote"} and (
                    compose._FENCE.search(text) or compose._CODE_LINE.search(text) or "\n" in text and any(token in text for token in ("{", "}", "=>", "def ", "fn "))
                ):
                    next_item["kind"] = "code"
                    next_item["font"] = "code"
                items.append(next_item)
            groups.append({**group, "items": items})
        about = str(current.get("about") or "")
        heading = str(current.get("heading") or "")
        if _SOURCE_HEADING.search(f"{blob} {heading}") and about and not compose.looks_like_list(about):
            parts = [part.strip(" .;") for part in re.split(r"[\n;]", about) if part.strip(" .;")]
            if len(parts) >= 2:
                about = "\n".join(f"• {part}" for part in parts[:7])
                current["about"] = about
                for group in groups:
                    for item in group.get("items") or []:
                        if item.get("kind") in {"body", "list", "quote"}:
                            item["kind"] = "list"
                            item["text"] = about
        if _GUIDE_TOPIC.search(blob) and compose.looks_like_list(about):
            current["about"] = about
        current["groups"] = groups
        out.append(compose.without_extra_copy(compose.normalize_slide(current, index, fmt)))
    return out


def _split_heading(heading: str, about: str) -> tuple[str, str]:
    text = heading.strip()
    if len(text) <= 56 and len(_WORD.findall(text)) <= 8:
        return text, about
    parts = _sentences(text)
    if len(parts) >= 2:
        rest = " ".join(parts[1:])
        return parts[0], about or rest
    words = text.split()
    cut = " ".join(words[:7]).rstrip(",;:")
    tail = " ".join(words[7:])
    return cut, about or tail


def _sentences(text: str) -> list[str]:
    parts = [part.strip() for part in _SENTENCE.split(str(text or "").strip()) if part.strip()]
    return parts or ([str(text).strip()] if str(text or "").strip() else [])


def _short(text: str, limit: int) -> str:
    value = compose.clean_copy(text)
    if len(value) <= limit:
        return value
    cut = value[:limit].rsplit(" ", 1)[0].strip()
    return cut or value[:limit]


def _hook(text: str, language: str) -> str:
    sentence = _sentences(text)[0] if text else ""
    hook = _short(sentence or text, 48)
    if hook:
        return hook
    return "С чего начать" if str(language).startswith("ru") else "Start here"


def _thanks(language: str) -> str:
    code = str(language or "en").lower()
    if code.startswith("ru"):
        return "Спасибо"
    if code.startswith("uk"):
        return "Дякую"
    return "Thanks"


def _close(topic: str, language: str) -> str:
    short = _short(topic, 90)
    if str(language).startswith("ru"):
        return short or "Можно задать вопросы."
    return short or "Questions are welcome."


def _cta_heading(language: str) -> str:
    if str(language).startswith("ru"):
        return "Дальше просто"
    if str(language).startswith("uk"):
        return "Далі просто"
    return "Your move"


def _cta(topic: str, language: str) -> str:
    short = _short(topic, 80)
    if str(language).startswith("ru"):
        return f"Сохраните, если тема близка: {short}" if short else "Сохраните, чтобы не потерять."
    return f"Save this if it helps: {short}" if short else "Save this for later."


def is_meta_copy(text: object) -> bool:
    return compose.is_meta_copy(text)


def _promised_count(heading: str) -> int:
    match = _COUNT_PROMISE.search(str(heading or ""))
    if not match:
        return 0
    raw = match.group(1).casefold()
    if raw.isdigit():
        return int(raw)
    return int(_COUNT_WORDS.get(raw) or 0)


def _plan_items(about: str) -> int:
    lines = [line.strip() for line in str(about or "").splitlines() if line.strip()]
    if len(lines) >= 2:
        return len(lines)
    labeled = _LABELED_LINE.findall(str(about or ""))
    if labeled:
        return len(labeled)
    return len(_sentences(about)) if about else 0


def _labeled_plan(about: str) -> bool:
    lines = [line.strip() for line in str(about or "").splitlines() if line.strip()]
    if len(lines) >= 3:
        return True
    return len(_LABELED_LINE.findall(str(about or ""))) >= 3

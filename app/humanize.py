"""Humanize generated copy and flag claims that need a person."""
from __future__ import annotations

import json
import re
from typing import Any

import hooks
import llm

_AI_MARKERS = re.compile(
    r"\b("
    r"in today's|it's important to|delve|leverage|unlock|elevate|robust|"
    r"game[- ]changer|cutting[- ]edge|tapestry|landscape of|"
    r"в современном мире|важно отметить|давайте разбер|не секрет что|"
    r"данный|осуществлять|является|в рамках|на сегодняшний день|"
    r"уникальн\w+ возможност|вывести на новый уровень"
    r")\b",
    re.IGNORECASE,
)
_FAKE_PROOF = re.compile(
    r"("
    r"\b\d{2,3}\s?%|\b\d+\s?(?:x|раз)\b|"
    r"отзыв|клиенты говорят|customers say|testimonial|"
    r"кейс\b|case study|garant|гарант"
    r")",
    re.IGNORECASE,
)
_REVIEW = re.compile(
    r"("
    r"юридич|legal|закон|договор|"
    r"лечит|cure|diagnos|медицин|болезн|витамин|похуд|"
    r"инвест|доходн|кредит|финанс|налог|акци|"
    r"лучше чем|№\s?1|number one|конкурент|vs\.|versus"
    r")",
    re.IGNORECASE,
)
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?%?")


def _texts_from_content(content: dict[str, Any]) -> list[str]:
    texts: list[str] = []
    slides = content.get("slides")
    if isinstance(slides, list):
        for slide in slides:
            if not isinstance(slide, dict):
                continue
            for key in ("heading", "about", "question", "answer", "subheading"):
                value = str(slide.get(key) or "").strip()
                if value:
                    texts.append(value)
    for key in ("caption", "headline", "primary", "cta", "script", "hook"):
        value = content.get(key)
        if isinstance(value, str) and value.strip():
            texts.append(value.strip())
    body = content.get("body")
    if isinstance(body, str) and body.strip():
        texts.append(body.strip())
    return texts


def scan_text(text: str, source: str = "") -> dict[str, Any]:
    blob = text or ""
    source_numbers = set(_NUMBER.findall(source or ""))
    found_numbers = [item for item in _NUMBER.findall(blob) if item not in source_numbers]
    flags: list[str] = []
    if _AI_MARKERS.search(blob):
        flags.append("ai_voice")
    if _FAKE_PROOF.search(blob) and found_numbers:
        flags.append("unverified_numbers")
    if re.search(r"отзыв|testimonial|клиент сказал|customer said", blob, re.I):
        flags.append("possible_fake_review")
    review: list[str] = []
    if _REVIEW.search(blob):
        if re.search(r"юридич|legal|закон|договор", blob, re.I):
            review.append("legal")
        if re.search(r"лечит|cure|diagnos|медицин|болезн|витамин|похуд", blob, re.I):
            review.append("medical")
        if re.search(r"инвест|доходн|кредит|финанс|налог|акци", blob, re.I):
            review.append("financial")
        if re.search(r"лучше чем|№\s?1|number one|конкурент|vs\.|versus", blob, re.I):
            review.append("competitor")
    return {
        "flags": flags,
        "human_review": review,
        "unverified_numbers": found_numbers[:12],
    }


def slots_for(fmt: str) -> list[dict[str, str]]:
    base = [
        {"id": "story", "label": "real story or behind-the-scenes moment"},
        {"id": "quote", "label": "quote from a real employee or customer"},
        {"id": "bts_photo", "label": "phone photo from real work"},
    ]
    if fmt in {"ad", "reel"}:
        base.append({"id": "proof", "label": "real result the author can confirm"})
    return base


def apply_imperfect(meta: dict[str, Any]) -> dict[str, Any]:
    next_meta = dict(meta)
    next_meta["imperfect"] = True
    sizes = dict(next_meta.get("sizes") or {})
    if sizes.get("heading"):
        sizes["heading"] = max(48, int(sizes["heading"]) - 2)
    next_meta["sizes"] = sizes
    return next_meta


def plainify(text: str, language: str = "en") -> str:
    value = str(text or "")
    value = value.replace("—", ", ").replace("–", ", ").replace("−", "-")
    for mark in ("«", "»", "“", "”", "„", "‟", '"'):
        value = value.replace(mark, "")
    value = re.sub(r"\s+,", ",", value)
    value = re.sub(r",\s*,+", ",", value)
    value = re.sub(r"\s{2,}", " ", value).strip(" ,")
    if str(language or "").startswith("en"):
        value = _plain_english(value)
    return value


def _plain_english(text: str) -> str:
    replacements = {
        "utilize": "use",
        "utilise": "use",
        "approximately": "about",
        "therefore": "so",
        "however": "but",
        "in order to": "to",
        "individuals": "people",
        "assist": "help",
        "purchase": "buy",
        "commence": "start",
        "demonstrate": "show",
        "additional": "more",
    }
    value = text
    for hard, easy in replacements.items():
        value = re.sub(rf"\b{hard}\b", easy, value, flags=re.IGNORECASE)
    return value


def plainify_content(content: dict[str, Any], language: str) -> dict[str, Any]:
    data = dict(content)
    slides = []
    for slide in data.get("slides") or []:
        if not isinstance(slide, dict):
            continue
        item = dict(slide)
        for key in ("heading", "about", "question", "answer", "subheading"):
            if item.get(key):
                item[key] = plainify(str(item[key]), language)
        slides.append(item)
    if slides:
        data["slides"] = slides
    for key in ("caption", "headline", "primary", "cta", "script", "hook", "body", "title"):
        if isinstance(data.get(key), str) and data.get(key):
            data[key] = plainify(str(data[key]), language)
    return data


def humanize_content(
    content: dict[str, Any],
    *,
    source_text: str,
    language: str,
    lock_copy: bool,
    imperfect: bool = False,
    fmt: str = "carousel",
) -> dict[str, Any]:
    data = dict(content)
    texts = _texts_from_content(data)
    joined = "\n".join(texts)
    report = scan_text(joined, source_text)
    needs_rewrite = (not lock_copy) and bool(texts)

    if needs_rewrite and data.get("slides"):
        rewritten = _rewrite_slides(data, source_text=source_text, language=language)
        if rewritten:
            data = rewritten
    data = hooks.apply_copy(
        data,
        topic=source_text,
        language=language,
        fmt=fmt,
        lock_copy=lock_copy,
    )
    if not lock_copy:
        data = plainify_content(data, language)
        texts = _texts_from_content(data)
        joined = "\n".join(texts)
        report = scan_text(joined, source_text)
        if "—" in joined or "–" in joined or '"' in joined:
            report["flags"] = list(dict.fromkeys([*report["flags"], "literary_marks"]))

    meta = dict(data.get("meta") or {})
    if imperfect:
        meta = apply_imperfect(meta)
        data = _nudge_slides(data)
    meta["humanize"] = {
        "locked_copy": lock_copy,
        "flags": report["flags"],
        "human_review": report["human_review"],
        "slots": slots_for(fmt),
        "imperfect": bool(imperfect),
    }
    data["meta"] = meta
    return data


def _rewrite_slides(content: dict[str, Any], *, source_text: str, language: str) -> dict[str, Any] | None:
    slides = [slide for slide in (content.get("slides") or []) if isinstance(slide, dict)]
    if not slides:
        return None
    payload = {
        "language": language,
        "source": source_text[:2500],
        "slides": [
            {
                "heading": slide.get("heading"),
                "about": slide.get("about"),
                "question": slide.get("question"),
                "answer": slide.get("answer"),
            }
            for slide in slides
        ],
    }
    try:
        result = llm.chat_json(
            system=(
                "You are a human editor. Rewrite slide copy so it sounds like a person talking, not like literature. "
                "Keep the same language and the same number of slides. "
                "Use short sentences and simple words, but keep the meaning and the reason to keep reading. "
                "Do not turn the copy into a dry outline. "
                "If the language is English, write at B1-B2 level. "
                "Do not use em dashes, en dashes, or quotation marks. Do not use complex clauses. "
                "Remove AI cliches, official tone, identical sentence length and fake polish. "
                "Add concrete scenes from the source brief only. "
                "Never invent reviews, case studies, percentages or numbers that are not in the source. "
                "The first heading is a hook: a real situation, one gap, one promise. Return JSON: "
                '{"slides":[{"heading":"...","about":"...","question":"...","answer":"..."}]}'
            ),
            user=json.dumps(payload, ensure_ascii=False),
            temperature=0.4,
            timeout=60,
            title="humanize-copy",
        )
    except Exception:
        return None
    rewritten = result.get("slides")
    if not isinstance(rewritten, list) or len(rewritten) != len(slides):
        return None
    next_slides = []
    for original, fresh in zip(slides, rewritten):
        item = dict(original)
        if not isinstance(fresh, dict):
            next_slides.append(item)
            continue
        for key in ("heading", "about", "question", "answer"):
            value = str(fresh.get(key) or "").strip()
            if value:
                item[key] = value
        next_slides.append(item)
    data = dict(content)
    data["slides"] = next_slides
    return data


def _nudge_slides(content: dict[str, Any]) -> dict[str, Any]:
    slides = content.get("slides")
    if not isinstance(slides, list):
        return content
    next_slides = []
    for index, slide in enumerate(slides):
        if not isinstance(slide, dict):
            continue
        item = dict(slide)
        item["imperfect"] = True
        item["nudge"] = ((index * 7) % 5) - 2
        next_slides.append(item)
    data = dict(content)
    data["slides"] = next_slides
    return data

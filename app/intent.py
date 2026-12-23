"""Read the user's brief: format, pasted slide copy, and whether questions are needed."""
from __future__ import annotations

import re
from typing import Any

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


def user_copy_rules(slides: list[dict[str, str]]) -> list[str]:
    if not slides:
        return []
    lines = [
        "The user pasted exact slide copy. Keep their wording. Do not invent a new narrative.",
        "You may only fix typos and fit length limits. Do not humanize away the author's voice.",
    ]
    for index, slide in enumerate(slides, 1):
        heading = slide.get("heading") or ""
        about = slide.get("about") or ""
        lines.append(f"Slide {index} heading: {heading}")
        if about:
            lines.append(f"Slide {index} about: {about}")
    return lines


def brief_is_complete(text: str, answers: list[str] | None, assets: list[str] | None) -> bool:
    import brief as brief_mod

    locked = brief_mod.lock(text)
    if locked.get("slides"):
        return True
    copy = parse_user_copy(text)
    if copy:
        return True
    blob = " ".join([text or "", *(answers or [])]).strip()
    if len(blob) >= 280:
        return True
    if assets and len(blob) >= 80:
        return True
    return False


def context_blob(
    topic: str,
    *,
    answers: list[str] | None = None,
    assets: list[str] | None = None,
    references: list[str] | None = None,
    fmt: str | None = None,
) -> str:
    bits = [topic.strip()]
    if fmt:
        bits.append(f"format={fmt}")
    if answers:
        bits.extend(answers)
    if assets:
        bits.append(f"user_images={len(assets)}")
    if references:
        bits.append(f"references={len(references)}")
    return "\n".join(bits)

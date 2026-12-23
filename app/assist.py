"""Small helper pack that ships with every agent result."""
from __future__ import annotations

import re
from typing import Any

import humanize

_WORD = re.compile(r"[^\W\d_]{4,}", re.UNICODE)


def pack(content: dict[str, Any], *, language: str, fmt: str) -> dict[str, Any]:
    slides = [slide for slide in (content.get("slides") or []) if isinstance(slide, dict)]
    heading = str((slides[0].get("heading") if slides else content.get("headline") or content.get("hook") or content.get("title") or "")).strip()
    body = str(content.get("body") or content.get("primary") or content.get("caption") or "").strip()
    if not body and slides:
        body = " ".join(str(slide.get("about") or "").strip() for slide in slides if slide.get("about"))
    words = []
    for token in _WORD.findall(f"{heading} {body}"):
        low = token.casefold()
        if low not in words:
            words.append(low)
        if len(words) >= 6:
            break
    hashtags = [f"#{word}" for word in words[:5]]
    caption = humanize.plainify("\n\n".join(part for part in (heading, body[:280]) if part), language)
    alts = []
    for index, slide in enumerate(slides, 1):
        alts.append({
            "slide": index,
            "alt": str(slide.get("about") or slide.get("heading") or heading)[:140],
        })
    cta = str(content.get("cta") or (slides[-1].get("heading") if slides else "")).strip()
    hooks = [heading] if heading else []
    if heading and len(heading) > 18:
        hooks.append(heading[:18].rstrip() + "…")
    return {
        "caption": caption,
        "hashtags": hashtags,
        "alt": alts,
        "cta": cta,
        "hooks": hooks,
        "language": language,
        "format": fmt,
    }

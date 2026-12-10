"""Feed caption / hashtags / CTA pack for a finished carousel."""

from __future__ import annotations

from typing import Any

from app.llm import chat_json
from app.schemas import SlideContent

POST_PACK_SYSTEM = """You write the social post that accompanies a carousel.
Return ONLY valid JSON (no markdown):
{
  "caption": "feed caption, 1-4 short paragraphs, no hashtags here",
  "hashtags": ["tag1", "tag2"],
  "cta": "one clear call to action for the last line / bio"
}

Rules:
- Language = requested language.
- Caption hooks on the first line, then value, then soft CTA.
- No fake stats. Stay faithful to the slide headlines.
- hashtags: 4–8 items, without #, lowercase where natural, no spaces.
- Keep caption under 1800 characters.
- Platform tone: Instagram / Threads friendly, not corporate."""


def _slide_lines(slides: list[SlideContent]) -> str:
    lines: list[str] = []
    for i, slide in enumerate(slides, start=1):
        parts = [f"{i}. {slide.heading}".strip()]
        if slide.body:
            parts.append(slide.body.strip())
        if slide.callout:
            parts.append(f"CTA note: {slide.callout.strip()}")
        lines.append(" — ".join(p for p in parts if p))
    return "\n".join(lines)


def normalize_post_pack(raw: dict[str, Any] | None) -> dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    hashtags: list[str] = []
    tags = data.get("hashtags") if isinstance(data.get("hashtags"), list) else []
    for tag in tags:
        if not isinstance(tag, str):
            continue
        cleaned = tag.strip().lstrip("#").replace(" ", "")
        if cleaned and cleaned not in hashtags:
            hashtags.append(cleaned[:40])
        if len(hashtags) >= 12:
            break
    caption = str(data.get("caption") or "").strip()[:2200]
    cta = str(data.get("cta") or "").strip()[:240]
    return {
        "caption": caption,
        "hashtags": hashtags,
        "cta": cta,
    }


async def generate_post_pack(
    *,
    topic: str,
    language: str,
    handle: str,
    slides: list[SlideContent],
    model_id: str,
    title: str = "",
) -> dict[str, Any]:
    user = (
        f"Language: {language}\n"
        f"Topic: {topic}\n"
        f"Carousel title: {title or topic}\n"
        f"Handle: {handle or '(none)'}\n\n"
        f"Slides:\n{_slide_lines(slides)}"
    )
    try:
        raw = await chat_json(
            system=POST_PACK_SYSTEM,
            user=user,
            model_id=model_id,
            temperature=0.55,
            max_tokens=1200,
        )
    except Exception:
        # Soft fallback — never fail the carousel build for captions.
        headings = [s.heading for s in slides[:3] if s.heading]
        hook = headings[0] if headings else topic
        return normalize_post_pack(
            {
                "caption": f"{hook}\n\n{topic}".strip()[:2200],
                "hashtags": [],
                "cta": slides[-1].callout if slides else "Save this for later",
            }
        )
    return normalize_post_pack(raw)

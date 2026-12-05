"""Short corner lines for aesthetic slides. The layout may show one instead of an arrow."""

from __future__ import annotations

from app.llm import chat_json
from app.schemas import SlideContent

_SYSTEM = """Ты редактор коротких подписей для карусели.
Верни ТОЛЬКО валидный JSON без markdown.

Схема:
{"phrases": ["фраза"]}

Правила:
- В phrases ровно столько строк, сколько слайдов в запросе, в том же порядке.
- Каждая фраза — 2–4 слова на языке слайдов.
- Это тихая ремарка к ЭТОМУ слайду, не заголовок и не призыв «сохрани».
- Без скобок, слэшей, кавычек и точки в конце.
- Не повторяй heading дословно."""


def _plain(value: object) -> str:
    text = " ".join(str(value or "").split())
    return text.strip("[](){}«»\"'/\\—–-·. ")


async def build_corner_phrases(
    *,
    slides: list[SlideContent],
    topic: str,
    language: str,
    model_id: str,
) -> list[str]:
    """One short aside per slide. Empty string when the model skips a line."""
    count = len(slides)
    if count == 0:
        return []
    lang = "русском" if (language or "").lower().startswith("ru") else "английском"
    lines = [f"{i + 1}. {(slide.heading or '').strip()}" for i, slide in enumerate(slides)]
    raw = await chat_json(
        system=_SYSTEM,
        user=(
            f"Тема: {topic}\n"
            f"Язык: {lang}\n"
            f"Слайдов: {count}\n"
            "Заголовки:\n"
            + "\n".join(lines)
        ),
        temperature=0.9,
        max_tokens=500,
        model_id=model_id,
    )
    payload = raw.get("phrases") if isinstance(raw, dict) else None
    if not isinstance(payload, list):
        return []
    out = [_plain(item)[:48] for item in payload[:count]]
    if len(out) < count:
        out.extend([""] * (count - len(out)))
    return out

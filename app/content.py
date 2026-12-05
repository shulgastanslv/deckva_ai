"""Tool `llm.fill_and_layout`: тексты карусели через Model Gateway."""

from __future__ import annotations

from typing import Any

from app import prompts
from app.llm import chat_json
from app.schemas import SlideContent

VALID_LAYOUTS = {"cover", "statement", "orange_quote", "tips", "funnel", "results", "cta"}

_LAYOUT_ALIASES = {
    "quote": "orange_quote",
    "orange": "orange_quote",
    "list": "tips",
    "tip": "tips",
    "tips_list": "tips",
    "howto": "tips",
    "steps": "funnel",
    "step": "funnel",
    "process": "funnel",
    "result": "results",
    "proof": "results",
    "hook": "cover",
    "title": "cover",
    "intro": "cover",
    "text": "statement",
    "body": "statement",
    "story": "statement",
    "end": "cta",
    "close": "cta",
    "closing": "cta",
    "outro": "cta",
}


def require_str(value: Any, field: str) -> str:
    text = str(value).strip() if value is not None else ""
    if not text:
        raise RuntimeError(f"ИИ не вернул обязательное поле: {field}")
    return text


def require_category(value: Any) -> str:
    text = require_str(value, "category")
    word = text.split()[0].strip(".,;:!?«»\"'")
    if not word:
        raise RuntimeError(f"category должна быть одним словом, получено: {text!r}")
    return word


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(x).strip() for x in value if str(x).strip()]
    if isinstance(value, str) and value.strip():
        return [p.strip(" -•→\t") for p in value.replace("|", "\n").split("\n") if p.strip()]
    return []


def _slides_payload(raw: Any) -> Any:
    if isinstance(raw, list):
        return raw
    if not isinstance(raw, dict):
        return None
    slides = raw.get("slides")
    if isinstance(slides, list):
        return slides
    for key in ("carousel", "data", "result"):
        inner = raw.get(key)
        if isinstance(inner, dict) and isinstance(inner.get("slides"), list):
            return inner["slides"]
    return slides


def _coerce_layout(value: Any, *, index: int, total: int) -> str:
    key = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
    key = _LAYOUT_ALIASES.get(key, key)
    if key in VALID_LAYOUTS:
        return key
    if index == 0:
        return "cover"
    if total > 1 and index >= total - 1:
        return "cta"
    return "statement"


def _short_topic(topic: str) -> str:
    text = topic or ""
    if "Brief:" in text:
        text = text.split("Brief:", 1)[-1]
    if "Source copy:" in text:
        text = text.split("Source copy:", 1)[0]
    line = " ".join(text.split())
    if len(line) > 90:
        line = line[:89].rstrip() + "…"
    return line or "тема"


def _pad_slide(topic: str, index: int, total: int, language: str) -> SlideContent:
    """On-topic slide used only when the model returned a short list."""
    subject = _short_topic(topic)
    ru = not language or language.lower().startswith("ru")
    if index == 0:
        return SlideContent(
            layout="cover",
            heading=subject[:72],
            body=(
                f"Дальше — конкретные шаги по теме «{subject[:48]}»."
                if ru
                else f"Next: concrete steps for “{subject[:48]}”."
            ),
            tag=subject[:32],
        )
    if index == total - 1:
        return SlideContent(
            layout="cta",
            heading="Сделай один шаг сегодня" if ru else "Do one step today",
            body=subject[:120],
            callout="Сохрани и вернись к первому шагу" if ru else "Save this and start with the first step",
            tag=subject[:32],
        )
    angles = (
        [
            (f"С чего начать «{subject[:42]}»", f"Первый шаг, который можно сделать сегодня, без подготовки."),
            (f"Где обычно ломается «{subject[:36]}»", "Одна ошибка и чем её заменить."),
            (f"Как упростить «{subject[:42]}»", "Один приём, который убирает лишнее."),
            (f"Как понять, что «{subject[:36]}» уже работает", "Три признака, которые видно без отчёта."),
        ]
        if ru
        else [
            (f"Where to start with {subject[:42]}", "The first step you can take today."),
            (f"Where {subject[:36]} usually breaks", "One mistake and what to do instead."),
            (f"How to simplify {subject[:42]}", "One move that removes the extra work."),
            (f"How to tell {subject[:36]} is working", "Three signs you can see without a report."),
        ]
    )
    heading, body = angles[(index - 1) % len(angles)]
    return SlideContent(layout="statement", heading=heading, body=body, tag=subject[:32])


def parse_slides(slides_raw: Any, slides_count: int) -> list[SlideContent]:
    payload = _slides_payload(slides_raw)
    if payload is None:
        if isinstance(slides_raw, dict):
            payload = _slides_payload(slides_raw)
        if payload is None:
            raise RuntimeError("ИИ не вернул поле slides.")
    if not isinstance(payload, list):
        raise RuntimeError("Поле slides должно быть массивом.")

    out: list[SlideContent] = []
    total = max(1, slides_count)
    for i, item in enumerate(payload):
        if not isinstance(item, dict):
            continue
        items = _as_list(item.get("items"))
        heading = str(
            item.get("heading") or item.get("title") or item.get("headline") or ""
        ).strip()
        body = str(item.get("body") or item.get("text") or "").strip()
        if not heading:
            heading = body.split("\n")[0].strip()[:90]
        if not heading and items:
            heading = items[0][:90]
        if not heading:
            continue
        layout = _coerce_layout(item.get("layout"), index=len(out), total=total)
        out.append(
            SlideContent(
                layout=layout,  # type: ignore[arg-type]
                heading=heading,
                highlight=str(item.get("highlight", "")).strip(),
                body=body if body != heading else "",
                items=items,
                badges=_as_list(item.get("badges")),
                flow=str(item.get("flow", "")).strip(),
                callout=str(item.get("callout") or item.get("cta") or "").strip(),
                tag=str(item.get("tag", "")).strip(),
                image_prompt="",
            )
        )
        if len(out) >= slides_count:
            break
    return out


def plan_briefs_text(plan: dict[str, Any]) -> str:
    lines: list[str] = []
    for slide in plan.get("slides", []):
        idx = slide.get("index", 0)
        role = slide.get("role", "")
        layout = slide.get("layout", "")
        lines.append(f"- slide {idx} role={role} layout={layout}")
        for obj in slide.get("objects", []):
            if obj.get("type") != "text":
                continue
            lines.append(f"  · {obj.get('id')} [{obj.get('role')}]: {obj.get('brief', '')}")
    return "\n".join(lines)


def _design_from_plan(plan: dict[str, Any] | None) -> dict[str, Any]:
    if not plan:
        return {"hasCover": True, "mood": ""}
    design = plan.get("design") or {}
    analysis = plan.get("analysis") or {}
    return {
        "hasCover": bool(design.get("hasCover", analysis.get("hasCover", True))),
        "mood": str(design.get("mood") or analysis.get("mood") or ""),
        "skillBrief": str(design.get("skillBrief") or ""),
        "skillId": str(design.get("skillId") or ""),
    }


async def fill_and_layout(
    *,
    topic: str,
    slides_count: int,
    language: str,
    handle: str,
    model_id: str,
    plan: dict[str, Any] | None = None,
    seed: str = "",
) -> dict[str, Any]:
    """EXECUTE job: возвращает сырой carousel JSON от модели."""
    if not topic.strip():
        raise RuntimeError("Не указан topic.")
    if not language.strip():
        raise RuntimeError("Не указан language.")
    if slides_count < 1:
        raise RuntimeError("slides_count должен быть >= 1.")

    briefs = plan_briefs_text(plan) if plan else ""
    design = _design_from_plan(plan)
    return await chat_json(
        system=prompts.CAROUSEL_SYSTEM,
        user=prompts.carousel_user(
            topic=topic,
            language=language,
            slides_count=slides_count,
            handle=handle,
            plan_briefs=briefs,
            has_cover=design["hasCover"],
            mood=design["mood"],
            skill_brief=str(design.get("skillBrief") or ""),
            seed=seed,
        ),
        temperature=0.45,
        max_tokens=3600,
        model_id=model_id,
    )


async def generate_extra_slides(
    *,
    topic: str,
    count: int,
    language: str,
    handle: str,
    existing_headings: list[str],
    model_id: str,
) -> dict[str, Any]:
    if count < 1:
        raise RuntimeError("count для догенерации должен быть >= 1.")
    return await chat_json(
        system=prompts.CAROUSEL_SYSTEM,
        user=prompts.carousel_extra_user(
            topic=topic,
            language=language,
            count=count,
            handle=handle,
            existing_headings=existing_headings,
        ),
        temperature=0.9,
        max_tokens=1600,
        model_id=model_id,
    )


async def normalize_slides(
    raw: dict[str, Any],
    *,
    topic: str,
    slides_count: int,
    language: str,
    handle: str,
    model_id: str,
    plan: dict[str, Any] | None = None,
) -> list[SlideContent]:
    try:
        out = parse_slides(raw if isinstance(raw, dict) else {}, slides_count)
    except RuntimeError:
        out = []

    if 0 < len(out) < slides_count:
        need = slides_count - len(out)
        try:
            extra_raw = await generate_extra_slides(
                topic=topic,
                count=need,
                language=language,
                handle=handle,
                existing_headings=[s.heading for s in out],
                model_id=model_id,
            )
            extra = parse_slides(extra_raw.get("slides"), need)
            out.extend(extra[:need])
        except Exception:
            # A slow or truncated model should still produce a full carousel.
            pass

    while len(out) < slides_count:
        out.append(_pad_slide(topic, len(out), slides_count, language))

    out = out[:slides_count]
    has_cover = _design_from_plan(plan)["hasCover"]
    if has_cover:
        out[0].layout = "cover"
    elif out[0].layout == "cover":
        out[0].layout = "statement"
        out[0].image_prompt = ""
    out[-1].layout = "cta"
    # Mid slides must not accidentally be cover/cta
    for i in range(1, len(out) - 1):
        if out[i].layout in {"cover", "cta"}:
            out[i].layout = "statement"
    return out

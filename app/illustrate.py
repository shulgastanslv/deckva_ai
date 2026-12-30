"""Plan Pinterest Style filler objects: arrows, doodles, stickers, illustrations."""
from __future__ import annotations

import json
from typing import Any

import compose
import llm
import models

_MAX_PER_SLIDE = 2
_MAX_DECK = 6
_KINDS = {"arrow", "doodle", "sticker", "illustration", "detail"}

_SYSTEM = """You plan Pinterest Style filler objects for slides that need more visual life.
Return JSON only:
{
  "slides": [{
    "index": 0,
    "items": [{"kind":"arrow","prompt":"","box":{"x":0.72,"y":0.12,"w":0.18,"h":0.12},"angle":-8}]
  }]
}
Rules:
- Add fillers only where they help: empty corners, collage slides, cover, close.
- kind is one of: arrow, doodle, sticker, illustration, detail.
- prompt is English, describes one isolated object, and must not ask for letters or captions.
- Boxes are fractions of the canvas. Keep fillers small. Do not cover the heading or the main photo subject.
- At most 2 fillers per slide. Do not fill every slide the same way.
- Neighboring slides should not repeat the same filler kind.
"""


def plan(
    slides: list[dict[str, Any]],
    *,
    topic: str,
    language: str,
    fmt: str,
    motifs: list[str] | None = None,
) -> list[dict[str, Any]]:
    planned = _from_model(slides, topic=topic, language=language, fmt=fmt, motifs=motifs or [])
    return _apply(slides, planned or [], fmt)


def _from_model(
    slides: list[dict[str, Any]],
    *,
    topic: str,
    language: str,
    fmt: str,
    motifs: list[str],
) -> list[dict[str, Any]] | None:
    try:
        raw = llm.chat_json(
            system=_SYSTEM,
            user=(
                f"Format: {fmt}\nLanguage: {language}\nTopic: {topic}\n"
                f"Motifs: {', '.join(motifs) or '-'}\n"
                f"Slides: {json.dumps([{'heading': slide.get('heading'), 'groups': [{'id': group.get('id'), 'box': group.get('box')} for group in slide.get('groups') or []]} for slide in slides], ensure_ascii=False)}"
            ),
            temperature=0.5,
            timeout=60,
            title="illustration-plan",
            model=models.for_task("copy"),
        )
    except Exception:
        return None
    items = raw.get("slides") if isinstance(raw.get("slides"), list) else None
    return items if items is not None else None


def _apply(slides: list[dict[str, Any]], planned: list[dict[str, Any]], fmt: str) -> list[dict[str, Any]]:
    by_index: dict[int, dict[str, Any]] = {}
    for offset, item in enumerate(planned):
        if not isinstance(item, dict):
            continue
        try:
            index = int(item.get("index")) if item.get("index") is not None else offset
        except (TypeError, ValueError):
            index = offset
        by_index[index] = item
    used = 0
    out = []
    for index, slide in enumerate(slides):
        current = compose.normalize_slide(slide, index, fmt)
        extra = by_index.get(index) or {}
        groups = list(current.get("groups") or [])
        for offset, raw in enumerate((extra.get("items") or [])[:_MAX_PER_SLIDE]):
            if used >= _MAX_DECK or not isinstance(raw, dict):
                break
            kind = str(raw.get("kind") or "illustration").strip().lower()
            if kind not in _KINDS:
                kind = "illustration"
            prompt = str(raw.get("prompt") or "").strip()
            if not prompt:
                continue
            box = raw.get("box") if isinstance(raw.get("box"), dict) else {"x": 0.74, "y": 0.08, "w": 0.18, "h": 0.12}
            groups.append({
                "id": f"illustration-{offset + 1}",
                "box": box,
                "items": [{
                    "kind": "illustration",
                    "prompt": prompt[:800],
                    "src": str(raw.get("src") or "").strip(),
                    "angle": raw.get("angle") or 0,
                    "role": kind,
                }],
            })
            used += 1
        current["groups"] = groups
        out.append(compose.normalize_slide(current, index, fmt))
    return out

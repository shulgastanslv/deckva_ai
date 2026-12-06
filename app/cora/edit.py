"""Editor prompt: rewrite copy, colors, and type on a carousel the client already has.

The model returns a partial patch. Geometry, object count, and photos stay put.
"""

from __future__ import annotations

import json
import re
from typing import Any

from app.fonts import FONT_CATALOG
from app.llm import chat_json

_HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_ALIGNS = {"left", "center", "right", "justify"}
_WEIGHTS = {"normal", "bold", "100", "200", "300", "400", "500", "600", "700", "800", "900"}
_PALETTE_KEYS = ("background", "text", "accent", "card")
_FONT_BY_LOWER = {name.lower(): name for name in FONT_CATALOG}
_MAX_DOCUMENT_CHARS = 120_000

_SYSTEM = f"""You edit an existing Deckva carousel. Return one JSON object and nothing else.

Change only what the instruction asks: copy, colors, and typography.
Do not add, delete, or move objects. Do not change left, top, width, height, scale, or angle.
Do not invent image URLs. Objects with empty=true are photo placeholders.

When focusIds is non-empty, change an object only when its id equals a focus id or starts
with that id plus a dot — unless the instruction is about the whole carousel: palette,
every slide, all headlines, or the typeface.

Keep the existing copy language unless the instruction asks to translate.
Write summary in the requested language, one short sentence.

Return only fields you are changing:
{{
  "summary": "what you changed",
  "palette": {{"background": "#RRGGBB", "text": "#RRGGBB", "accent": "#RRGGBB", "card": "#RRGGBB"}},
  "fontFamily": "Inter",
  "slides": [
    {{
      "index": 0,
      "background": "#RRGGBB",
      "objects": [
        {{
          "id": "0:1",
          "text": "new copy",
          "fill": "#RRGGBB",
          "fontFamily": "Inter",
          "fontSize": 40,
          "fontWeight": "600",
          "textAlign": "left",
          "opacity": 1,
          "lineHeight": 1.15,
          "charSpacing": 0
        }}
      ]
    }}
  ]
}}

fontFamily must be one of: {", ".join(FONT_CATALOG)}.
Colors are hex only. Omit palette, fontFamily, slides, or object keys you are not changing.
palette repaints every object that uses that slot. An object fill recolors that one object.
"""


def _scrub(value: Any, *, depth: int = 0) -> Any:
    if depth > 14:
        return None
    if isinstance(value, dict):
        return {
            key: _scrub(item, depth=depth + 1)
            for key, item in value.items()
            if key not in {"src", "dataUrl", "data_url", "backgroundImage"}
        }
    if isinstance(value, list):
        return [_scrub(item, depth=depth + 1) for item in value[:80]]
    if isinstance(value, str):
        return value[:2000]
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return None


def _hex(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    raw = value.strip()
    if not _HEX.match(raw):
        return None
    if len(raw) == 4:
        raw = "#" + "".join(ch * 2 for ch in raw[1:])
    return raw.lower()


def _font(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    return _FONT_BY_LOWER.get(value.strip().lower())


def _number(value: Any, *, low: float, high: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    num = float(value)
    if num != num or num < low or num > high:  # NaN
        return None
    return num


def _clean_object(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    obj_id = raw.get("id")
    if not isinstance(obj_id, str) or not obj_id.strip():
        return None
    out: dict[str, Any] = {"id": obj_id.strip()[:80]}
    if isinstance(raw.get("text"), str):
        text = raw["text"].strip()
        if text:
            out["text"] = text[:2000]
    fill = _hex(raw.get("fill"))
    if fill:
        out["fill"] = fill
    family = _font(raw.get("fontFamily"))
    if family:
        out["fontFamily"] = family
    size = _number(raw.get("fontSize"), low=10, high=160)
    if size is not None:
        out["fontSize"] = int(round(size))
    weight = raw.get("fontWeight")
    if isinstance(weight, (int, float)) and not isinstance(weight, bool):
        weight = str(int(weight))
    if isinstance(weight, str) and weight.strip() in _WEIGHTS:
        out["fontWeight"] = weight.strip()
    align = raw.get("textAlign")
    if isinstance(align, str) and align.strip() in _ALIGNS:
        out["textAlign"] = align.strip()
    opacity = _number(raw.get("opacity"), low=0, high=1)
    if opacity is not None:
        out["opacity"] = round(opacity, 3)
    leading = _number(raw.get("lineHeight"), low=0.8, high=2.4)
    if leading is not None:
        out["lineHeight"] = round(leading, 3)
    spacing = _number(raw.get("charSpacing"), low=-200, high=800)
    if spacing is not None:
        out["charSpacing"] = int(round(spacing))
    if len(out) == 1:
        return None
    return out


def sanitize_edit(raw: dict[str, Any]) -> dict[str, Any]:
    """Drop anything that is not copy, color, or type."""
    out: dict[str, Any] = {}
    summary = raw.get("summary")
    if isinstance(summary, str) and summary.strip():
        out["summary"] = summary.strip()[:280]

    palette_raw = raw.get("palette")
    if isinstance(palette_raw, dict):
        palette: dict[str, str] = {}
        for key in _PALETTE_KEYS:
            color = _hex(palette_raw.get(key))
            if color:
                palette[key] = color
        if palette:
            out["palette"] = palette

    family = _font(raw.get("fontFamily"))
    if family:
        out["fontFamily"] = family

    slides_raw = raw.get("slides")
    slides: list[dict[str, Any]] = []
    if isinstance(slides_raw, list):
        for item in slides_raw[:12]:
            if not isinstance(item, dict):
                continue
            index = item.get("index")
            if isinstance(index, bool) or not isinstance(index, int) or index < 0 or index > 11:
                continue
            slide: dict[str, Any] = {"index": index}
            background = _hex(item.get("background"))
            if background:
                slide["background"] = background
            objects_raw = item.get("objects")
            objects: list[dict[str, Any]] = []
            if isinstance(objects_raw, list):
                for obj in objects_raw[:80]:
                    cleaned = _clean_object(obj)
                    if cleaned:
                        objects.append(cleaned)
            if objects:
                slide["objects"] = objects
            if len(slide) > 1:
                slides.append(slide)
    if slides:
        out["slides"] = slides
    return out


async def edit_carousel(
    *,
    instruction: str,
    language: str,
    document: dict[str, Any],
    model_id: str | None,
) -> dict[str, Any]:
    scrubbed = _scrub(document)
    encoded = json.dumps(scrubbed, ensure_ascii=False)
    if len(encoded) > _MAX_DOCUMENT_CHARS:
        raise RuntimeError("Снимок карусели слишком большой для правки.")

    user = json.dumps(
        {
            "instruction": instruction.strip(),
            "language": language.strip() or "en",
            "carousel": scrubbed,
        },
        ensure_ascii=False,
    )
    raw = await chat_json(
        system=_SYSTEM,
        user=user,
        temperature=0.35,
        top_p=0.9,
        max_tokens=6000,
        model_id=model_id,
    )
    patch = sanitize_edit(raw if isinstance(raw, dict) else {})
    if not any(key in patch for key in ("palette", "fontFamily", "slides")):
        raise RuntimeError(patch.get("summary") or "Модель не предложила правок.")
    return patch

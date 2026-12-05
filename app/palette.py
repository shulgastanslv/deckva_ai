"""Генерация и валидация цветовой палитры."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

from app import prompts
from app.llm import chat_json

_HEX = re.compile(r"^#([0-9A-Fa-f]{6})$")


@dataclass(frozen=True)
class Palette:
    name: str
    bg: str
    text: str
    muted: str
    accent: str
    accent_text: str
    grid: str
    photo: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


DEFAULT_PALETTE = Palette(
    name="frost_focus",
    bg="#F4FAFF",
    text="#163044",
    muted="#4E6578",
    accent="#1C3A52",
    accent_text="#F4FAFF",
    grid="#D3E4F0",
    photo="#D7EFFF",
)


def _hex(value: Any, field: str) -> str:
    text = str(value or "").strip()
    if not _HEX.match(text):
        raise RuntimeError(f"Палитра: поле {field} должно быть hex #RRGGBB, получено {text!r}")
    return text.upper()


def _rel_luminance(hex_color: str) -> float:
    raw = hex_color.lstrip("#")
    r, g, b = (int(raw[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = lin(r), lin(g), lin(b)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast_ratio(a: str, b: str) -> float:
    l1, l2 = _rel_luminance(a), _rel_luminance(b)
    hi, lo = (l1, l2) if l1 >= l2 else (l2, l1)
    return (hi + 0.05) / (lo + 0.05)


def _ensure_readable(fg: str, bg: str, *, prefer_light: bool | None = None) -> str:
    """If contrast is weak, flip toward black/white on bg."""
    if _contrast_ratio(fg, bg) >= 3.0:
        return fg
    if prefer_light is None:
        prefer_light = _rel_luminance(bg) < 0.45
    return "#F5F5F5" if prefer_light else "#141414"


def _normalize_hex(value: Any) -> str | None:
    text = str(value or "").strip()
    if text.startswith("#"):
        text = text[1:]
    if len(text) == 3 and re.fullmatch(r"[0-9A-Fa-f]{3}", text):
        text = "".join(ch * 2 for ch in text)
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", text):
        return None
    return f"#{text.upper()}"


def _mix(a: str, b: str, toward_b: float) -> str:
    def channel(hex_color: str, index: int) -> int:
        return int(hex_color.lstrip("#")[index : index + 2], 16)

    amount = min(1.0, max(0.0, toward_b))
    mixed = []
    for index in (0, 2, 4):
        left = channel(a, index)
        right = channel(b, index)
        mixed.append(round(left * (1 - amount) + right * amount))
    return "#{:02X}{:02X}{:02X}".format(*mixed)


def palette_from_brand(colors: list[str] | None) -> Palette | None:
    """Map studio brand slots [background, text, accent, card] onto a carousel palette."""
    if not colors:
        return None
    hexes = [item for item in (_normalize_hex(color) for color in colors) if item]
    if len(hexes) < 3:
        return None
    bg, text, accent = hexes[0], hexes[1], hexes[2]
    card = hexes[3] if len(hexes) > 3 else _mix(bg, accent, 0.18)
    text = _ensure_readable(text, bg)
    return Palette(
        name="brand_kit",
        bg=bg,
        text=text,
        muted=_mix(text, bg, 0.45),
        accent=accent,
        accent_text=_ensure_readable(text, accent),
        grid=_mix(text, bg, 0.72),
        photo=card,
    )


def parse_palette(raw: dict[str, Any]) -> Palette:
    name = str(raw.get("name") or "").strip()
    if not name:
        raise RuntimeError("ИИ не вернул name палитры.")
    bg = _hex(raw.get("bg"), "bg")
    text = _ensure_readable(_hex(raw.get("text"), "text"), bg)
    accent = _hex(raw.get("accent"), "accent")
    accent_text = _ensure_readable(_hex(raw.get("accent_text"), "accent_text"), accent)
    return Palette(
        name=name[:48],
        bg=bg,
        text=text,
        muted=_hex(raw.get("muted"), "muted"),
        accent=accent,
        accent_text=accent_text,
        grid=_hex(raw.get("grid"), "grid"),
        photo=_hex(raw.get("photo"), "photo"),
    )


async def generate_palette(
    *,
    topic: str,
    language: str,
    model_id: str | None = None,
    mood: str = "",
) -> Palette:
    if not topic.strip():
        raise RuntimeError("Не указан topic для палитры.")
    if not language.strip():
        raise RuntimeError("Не указан language для палитры.")

    from app.pinterest_palettes import palette_by_name, palette_catalog_text, palette_for_topic

    try:
        raw = await chat_json(
            system=prompts.PALETTE_SYSTEM,
            user=prompts.palette_user(
                topic=topic,
                language=language,
                mood=mood,
                catalog=palette_catalog_text(),
            ),
            temperature=0.3,
            max_tokens=80,
            model_id=model_id,
        )
    except Exception:
        return palette_for_topic(topic)
    chosen = palette_by_name(str(raw.get("name") or "")) if isinstance(raw, dict) else None
    return chosen if chosen is not None else palette_for_topic(topic)

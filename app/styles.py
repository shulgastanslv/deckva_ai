"""Visual styles for carousels and presentations. The model picks one id."""
from __future__ import annotations

import random
import re
from typing import Any, TypedDict


class Style(TypedDict):
    id: str
    label: str
    description: str
    fonts: dict[str, str]
    palette_family: str | None
    align: str
    heading_scale: float
    kicker: str
    pack: str
    layouts: tuple[str, ...]
    rules: str
    formats: tuple[str, ...]


_BOTH = ("carousel", "presentation")

STYLES: tuple[Style, ...] = (
    {"id": "collage", "label": "Коллаж", "description": "Несколько фото внахлёст, разный кроп, живой ритм.", "fonts": {"display": "Playfair Display", "body": "Manrope"}, "palette_family": "yellow", "align": "left", "heading_scale": 1.05, "kicker": "upper", "pack": "collage", "layouts": ("fullbleed", "split", "cover"), "rules": "Use two or three photos on a slide, overlapping crops, short captions.", "formats": _BOTH},
    {"id": "aesthetic", "label": "Эстетик", "description": "Крупный кадр, спокойный serif, короткая подпись.", "fonts": {"display": "Playfair Display", "body": "Manrope"}, "palette_family": "blue", "align": "left", "heading_scale": 1.0, "kicker": "normal", "pack": "bleed", "layouts": ("fullbleed", "cover"), "rules": "One large photograph, short poetic headline, quiet caption.", "formats": _BOTH},
    {"id": "brutalism", "label": "Брутализм", "description": "Огромный гротеск, жёсткий левый край, один кадр.", "fonts": {"display": "Unbounded", "body": "Inter"}, "palette_family": "black", "align": "left", "heading_scale": 1.28, "kicker": "upper", "pack": "poster", "layouts": ("cover", "fullbleed", "stack"), "rules": "Giant left-aligned headlines, hard edges, one photo, almost no decoration.", "formats": _BOTH},
    {"id": "minimalism", "label": "Минимализм", "description": "Мало слов, крупный кегль, одно фото.", "fonts": {"display": "Manrope", "body": "Manrope"}, "palette_family": "white", "align": "left", "heading_scale": 1.18, "kicker": "upper", "pack": "poster", "layouts": ("cover", "split", "close"), "rules": "Very few words, one image, large type filling the canvas.", "formats": _BOTH},
    {"id": "editorial", "label": "Редакционный", "description": "Журнальная колонка, serif-заголовок, плотный текст.", "fonts": {"display": "Literata", "body": "Manrope"}, "palette_family": "blue", "align": "left", "heading_scale": 1.0, "kicker": "upper", "pack": "grid", "layouts": ("split", "columns", "cover"), "rules": "Magazine columns, serif headline, dense but readable body.", "formats": _BOTH},
    {"id": "swiss", "label": "Швейцарский", "description": "Строгая сетка, нумерация, ровный гротеск.", "fonts": {"display": "Inter", "body": "Inter"}, "palette_family": "white", "align": "left", "heading_scale": 1.08, "kicker": "upper", "pack": "grid", "layouts": ("columns", "split", "metrics"), "rules": "Strict grid, numbered kickers, even columns, no ornament.", "formats": _BOTH},
    {"id": "luxury", "label": "Люкс", "description": "Тонкий serif, много воздуха внутри крупного кегля.", "fonts": {"display": "Cormorant Garamond", "body": "Manrope"}, "palette_family": "black", "align": "center", "heading_scale": 1.12, "kicker": "upper", "pack": "bleed", "layouts": ("cover", "fullbleed", "quote"), "rules": "Refined serif, centered or quiet left type, one hero image.", "formats": _BOTH},
    {"id": "magazine", "label": "Журнал", "description": "Обложка истории: крупный заголовок и фото.", "fonts": {"display": "Playfair Display", "body": "Literata"}, "palette_family": "orange", "align": "left", "heading_scale": 1.15, "kicker": "upper", "pack": "bleed", "layouts": ("cover", "fullbleed", "split"), "rules": "Cover-story composition: big title over or beside one photo.", "formats": _BOTH},
    {"id": "poster", "label": "Постер", "description": "Заголовок занимает почти весь кадр.", "fonts": {"display": "Unbounded", "body": "Manrope"}, "palette_family": "orange", "align": "left", "heading_scale": 1.35, "kicker": "upper", "pack": "poster", "layouts": ("cover", "stack", "close"), "rules": "Headline is the image. Keep copy to one or two lines.", "formats": _BOTH},
    {"id": "lookbook", "label": "Лукбук", "description": "Фото на первом плане, подпись как в каталоге.", "fonts": {"display": "Playfair Display", "body": "Manrope"}, "palette_family": "white", "align": "left", "heading_scale": 0.95, "kicker": "upper", "pack": "bleed", "layouts": ("fullbleed", "split"), "rules": "Photo dominates. Caption is short and catalog-like.", "formats": _BOTH},
    {"id": "zine", "label": "Зин", "description": "Самодельный журнал: коллаж, грубый ритм, короткие фразы.", "fonts": {"display": "Rubik", "body": "Inter"}, "palette_family": "yellow", "align": "left", "heading_scale": 1.1, "kicker": "upper", "pack": "collage", "layouts": ("split", "fullbleed", "stack"), "rules": "DIY zine: overlapping photos, punchy short lines, uneven rhythm.", "formats": _BOTH},
    {"id": "gallery", "label": "Галерея", "description": "Кадр как экспонат, маленькая музейная подпись.", "fonts": {"display": "Cormorant Garamond", "body": "Manrope"}, "palette_family": "white", "align": "left", "heading_scale": 0.92, "kicker": "upper", "pack": "bleed", "layouts": ("fullbleed", "cover"), "rules": "Treat the photo as an exhibit. Caption stays small.", "formats": _BOTH},
    {"id": "manifesto", "label": "Манифест", "description": "Цитата или тезис на весь слайд.", "fonts": {"display": "Unbounded", "body": "Manrope"}, "palette_family": "black", "align": "left", "heading_scale": 1.22, "kicker": "upper", "pack": "poster", "layouts": ("quote", "cover", "close"), "rules": "One thesis per slide, quote-scale type, little supporting text.", "formats": _BOTH},
    {"id": "dashboard", "label": "Дашборд", "description": "Цифры и короткие выводы в сетке.", "fonts": {"display": "Onest", "body": "Inter"}, "palette_family": "blue", "align": "left", "heading_scale": 0.95, "kicker": "upper", "pack": "grid", "layouts": ("metrics", "cards", "columns"), "rules": "Use metrics or cards. Numbers first, explanation second.", "formats": ("presentation",)},
    {"id": "scrapbook", "label": "Скрапбук", "description": "Тёплый коллаж, рукописный ритм, несколько кадров.", "fonts": {"display": "Nunito", "body": "Literata"}, "palette_family": "pink", "align": "left", "heading_scale": 1.0, "kicker": "normal", "pack": "collage", "layouts": ("split", "cover", "fullbleed"), "rules": "Warm scrapbook: two photos, friendly type, short notes.", "formats": _BOTH},
    {"id": "fashion", "label": "Фэшн", "description": "Модный кроп, высокий serif, мало текста.", "fonts": {"display": "Playfair Display", "body": "Manrope"}, "palette_family": "black", "align": "left", "heading_scale": 1.08, "kicker": "upper", "pack": "bleed", "layouts": ("fullbleed", "split"), "rules": "Fashion crop, tall photo, very short headline.", "formats": _BOTH},
    {"id": "tech", "label": "Техно", "description": "Острый гротеск, сетка, чёткие блоки.", "fonts": {"display": "Unbounded", "body": "Manrope"}, "palette_family": "blue", "align": "left", "heading_scale": 1.1, "kicker": "upper", "pack": "grid", "layouts": ("split", "columns", "metrics"), "rules": "Sharp grotesque, clear modules, product or interface subject.", "formats": _BOTH},
    {"id": "craft", "label": "Крафт", "description": "Тёплая редакционка, ручной характер.", "fonts": {"display": "Literata", "body": "Nunito"}, "palette_family": "green", "align": "left", "heading_scale": 1.05, "kicker": "normal", "pack": "grid", "layouts": ("split", "cards", "cover"), "rules": "Warm craft editorial, tactile subject, friendly body text.", "formats": _BOTH},
    {"id": "cinematic", "label": "Кино", "description": "Кадр как стоп-кадр, титр внизу.", "fonts": {"display": "Cormorant Garamond", "body": "Inter"}, "palette_family": "black", "align": "left", "heading_scale": 1.05, "kicker": "upper", "pack": "bleed", "layouts": ("fullbleed", "cover"), "rules": "Film still full bleed, title as a lower caption.", "formats": _BOTH},
    {"id": "newspaper", "label": "Газета", "description": "Плотные колонки, деловой serif.", "fonts": {"display": "Literata", "body": "Inter"}, "palette_family": "white", "align": "left", "heading_scale": 1.0, "kicker": "upper", "pack": "grid", "layouts": ("columns", "split", "cards"), "rules": "Dense newspaper columns, factual headlines, short decks.", "formats": _BOTH},
    {"id": "bauhaus", "label": "Баухаус", "description": "Геометрия, акцентная плашка, крупный гротеск.", "fonts": {"display": "Unbounded", "body": "Inter"}, "palette_family": "red", "align": "left", "heading_scale": 1.16, "kicker": "upper", "pack": "poster", "layouts": ("split", "cover", "columns"), "rules": "Geometric composition, one accent bar, primary shapes of type and photo.", "formats": _BOTH},
    {"id": "y2k", "label": "Y2K", "description": "Игривый гротеск, яркий ритм, поп-композиция.", "fonts": {"display": "Rubik", "body": "Manrope"}, "palette_family": "pink", "align": "center", "heading_scale": 1.12, "kicker": "upper", "pack": "poster", "layouts": ("cover", "cards", "fullbleed"), "rules": "Playful Y2K pop: rounded type, centered punch lines, bright energy.", "formats": _BOTH},
    {"id": "scandi", "label": "Сканди", "description": "Спокойный гротеск, светлая сетка, ясный кадр.", "fonts": {"display": "Onest", "body": "Manrope"}, "palette_family": "blue", "align": "left", "heading_scale": 1.02, "kicker": "upper", "pack": "grid", "layouts": ("split", "cover", "stack"), "rules": "Calm Scandinavian grid, clear photo, short useful copy.", "formats": _BOTH},
    {"id": "street", "label": "Стрит", "description": "Громкий уличный плакат, жирный кегль.", "fonts": {"display": "Unbounded", "body": "Rubik"}, "palette_family": "orange", "align": "left", "heading_scale": 1.3, "kicker": "upper", "pack": "poster", "layouts": ("cover", "fullbleed", "stack"), "rules": "Street poster energy, loud type, one strong photo.", "formats": _BOTH},
    {"id": "botanical", "label": "Ботаника", "description": "Природный serif, мягкий кадр, спокойная подпись.", "fonts": {"display": "Cormorant Garamond", "body": "Literata"}, "palette_family": "green", "align": "left", "heading_scale": 1.04, "kicker": "normal", "pack": "bleed", "layouts": ("fullbleed", "split", "cover"), "rules": "Botanical editorial, nature photo, soft serif caption.", "formats": _BOTH},
    {"id": "archive", "label": "Архив", "description": "Каталожные подписи, индекс, спокойная сетка.", "fonts": {"display": "Literata", "body": "Inter"}, "palette_family": "green", "align": "left", "heading_scale": 0.96, "kicker": "upper", "pack": "grid", "layouts": ("split", "columns", "cards"), "rules": "Archive catalog: index labels, specimen photo, precise captions.", "formats": _BOTH},
    {"id": "memphis", "label": "Мемфис", "description": "Постмодерн: крупные формы, акцент и игровой ритм.", "fonts": {"display": "Nunito", "body": "Rubik"}, "palette_family": "yellow", "align": "left", "heading_scale": 1.14, "kicker": "upper", "pack": "poster", "layouts": ("cards", "cover", "split"), "rules": "Memphis postmodern: bold shapes, accent bars, playful hierarchy.", "formats": _BOTH},
    {"id": "kinetic", "label": "Кинетика", "description": "Слова стопкой, огромный кегль, почти без фото.", "fonts": {"display": "Unbounded", "body": "Inter"}, "palette_family": "black", "align": "left", "heading_scale": 1.32, "kicker": "upper", "pack": "poster", "layouts": ("stack", "cover", "quote"), "rules": "Stacked kinetic type, huge words, photo only if it punches.", "formats": _BOTH},
)

_BY_ID = {item["id"]: item for item in STYLES}
_ALIASES = {
    "minimal": "minimalism",
    "минимализм": "minimalism",
    "брутализм": "brutalism",
    "коллаж": "collage",
    "эстетик": "aesthetic",
    "s_aesthetic": "aesthetic",
    "s_mood": "aesthetic",
    "s_vibe": "aesthetic",
    "s_base": "editorial",
    "p_minimal": "minimalism",
    "p_pitch": "swiss",
    "p_manifesto": "manifesto",
    "p_quote": "manifesto",
}


def for_format(fmt: str) -> tuple[Style, ...]:
    return tuple(item for item in STYLES if fmt in item["formats"])


def get(style_id: str | None) -> Style | None:
    if not style_id:
        return None
    return _BY_ID.get(style_id)


def resolve(value: object, fmt: str) -> Style | None:
    raw = str(value or "").strip().casefold().replace(" ", "_").replace("-", "_")
    if not raw:
        return None
    mapped = _ALIASES.get(raw, raw)
    if mapped.startswith(("s_", "p_", "c_")):
        mapped = _ALIASES.get(mapped, mapped[2:])
    style = _BY_ID.get(mapped)
    if style and fmt in style["formats"]:
        return style
    return None


def pick(fmt: str) -> Style:
    pool = for_format(fmt) or STYLES
    return random.choice(pool)


_STYLE_ASK = re.compile(
    r"(?:в стиле|стиль|style(?:\s+of)?|in(?:\s+a|\s+the)?\s+style)\s+([^\n,.!?]{2,48})",
    re.I,
)


def requested(topic: str, style_name: str | None, answers: list[str] | None, fmt: str) -> str:
    hinted = str(style_name or "").strip()
    if hinted:
        found = resolve(hinted, fmt)
        return found["id"] if found else hinted[:48]
    blob = " ".join([topic or "", *(answers or [])])
    low = blob.casefold()
    for style in for_format(fmt):
        label = str(style["label"]).casefold()
        if style["id"] in low or (label and label in low):
            return style["id"]
    match = _STYLE_ASK.search(blob)
    if not match:
        return ""
    phrase = match.group(1).strip(" .,!")
    found = resolve(phrase, fmt)
    return found["id"] if found else phrase[:48]


def choose(model_value: object, fmt: str, hint: str | None = None) -> Style:
    chosen = resolve(model_value, fmt)
    if chosen:
        return chosen
    hinted = resolve(hint, fmt)
    if hinted and hint and not str(hint).startswith(("s_", "p_", "c_")):
        return hinted
    return pick(fmt)


def catalog_prompt(fmt: str) -> str:
    items = list(for_format(fmt))
    random.shuffle(items)
    return "\n".join(f"- {item['id']}: {item['rules']}" for item in items)


def dress_slide(slide: dict[str, Any], style: Style) -> dict[str, Any]:
    groups = []
    for group in slide.get("groups") or []:
        items = []
        for item in group.get("items") or []:
            next_item = dict(item)
            kind = str(next_item.get("kind") or "")
            if kind in {"heading", "quote", "metric", "kicker", "cta"}:
                next_item["align"] = style["align"]
            if kind in {"heading", "quote", "metric"}:
                size = int(next_item.get("size") or 28)
                next_item["size"] = int(max(18, min(180, round(size * style["heading_scale"]))))
            if kind == "kicker" and style["kicker"] == "upper":
                next_item["text"] = str(next_item.get("text") or "").upper()
            items.append(next_item)
        groups.append({**group, "items": items})
    return {**slide, "groups": groups}

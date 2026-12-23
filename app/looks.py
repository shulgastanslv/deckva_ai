"""Fifteen presentation looks and fifteen creative looks, stored like post styles."""
from __future__ import annotations

import json
from typing import Any

import config

PRESENTATIONS: tuple[dict[str, Any], ...] = (
    {"id": "p_pitch", "label": "Pitch", "layout": "split", "canvas": "wide", "palette": {"bg": "#F4F7FB", "text": "#102033", "secondary": "#5B6E82", "accent": "#1F6FEB", "surface": "#E3EAF2"}, "fonts": {"display": "Manrope", "body": "Manrope"}, "rule": "Питч: проблема, решение, доказательство, следующий шаг. Одна мысль на слайд."},
    {"id": "p_keynote", "label": "Keynote", "layout": "full_bleed", "canvas": "wide", "palette": {"bg": "#101418", "text": "#F4F7F8", "secondary": "#9AA6B2", "accent": "#F0A35E", "surface": "#1B232C"}, "fonts": {"display": "Unbounded", "body": "Manrope"}, "rule": "Крупная фраза и один кадр. Мало текста, сильный контраст."},
    {"id": "p_lecture", "label": "Lecture", "layout": "photo_top", "canvas": "wide", "palette": {"bg": "#F7F5F0", "text": "#171717", "secondary": "#605D57", "accent": "#0F7B6C", "surface": "#EAE6DE"}, "fonts": {"display": "Literata", "body": "Manrope"}, "rule": "Учебный слайд: тезис в заголовке, короткое пояснение, без стены текста."},
    {"id": "p_report", "label": "Report", "layout": "split", "canvas": "wide", "palette": {"bg": "#F3F6F8", "text": "#121417", "secondary": "#5C6570", "accent": "#1F6FEB", "surface": "#E4E9EE"}, "fonts": {"display": "Inter", "body": "Inter"}, "rule": "Отчёт: вывод в заголовке, одна цифра только если она есть в брифе."},
    {"id": "p_workshop", "label": "Workshop", "layout": "card", "canvas": "wide", "palette": {"bg": "#F6F1E7", "text": "#1C1915", "secondary": "#6D6458", "accent": "#C4531A", "surface": "#E7DFD0"}, "fonts": {"display": "Nunito", "body": "Nunito"}, "rule": "Воркшоп: шаг, задание, критерий готовности."},
    {"id": "p_case", "label": "Case", "layout": "split", "canvas": "wide", "palette": {"bg": "#F3EEE6", "text": "#241C14", "secondary": "#746455", "accent": "#0F7B6C", "surface": "#E4D9C8"}, "fonts": {"display": "Manrope", "body": "Manrope"}, "rule": "Кейс только из фактов брифа: ситуация, действие, результат. Без выдуманных отзывов."},
    {"id": "p_timeline", "label": "Timeline", "layout": "text", "canvas": "wide", "palette": {"bg": "#EEF3F0", "text": "#14201A", "secondary": "#5B6B62", "accent": "#C2413A", "surface": "#DCE6E0"}, "fonts": {"display": "Onest", "body": "Onest"}, "rule": "Хронология: один этап на слайд, дата только если она дана."},
    {"id": "p_compare", "label": "Compare", "layout": "split", "canvas": "wide", "palette": {"bg": "#F8F4F8", "text": "#241828", "secondary": "#746478", "accent": "#BE185D", "surface": "#EBE1EA"}, "fonts": {"display": "Manrope", "body": "Manrope"}, "rule": "Сравнение двух сторон. Не называй конкурента без запроса пользователя."},
    {"id": "p_quote", "label": "Quote", "layout": "text", "canvas": "wide", "palette": {"bg": "#1A1224", "text": "#F6F0FA", "secondary": "#B5A8C4", "accent": "#D4A5FF", "surface": "#271C34"}, "fonts": {"display": "Literata", "body": "Manrope"}, "rule": "Цитата только если пользователь её дал. Иначе оставь слот и не сочиняй автора."},
    {"id": "p_product", "label": "Product", "layout": "split", "canvas": "wide", "palette": {"bg": "#0E1A24", "text": "#EAF4FA", "secondary": "#8EABC0", "accent": "#4CC9F0", "surface": "#173040"}, "fonts": {"display": "Manrope", "body": "Manrope"}, "rule": "Продукт: что это, для кого, один сценарий использования."},
    {"id": "p_agenda", "label": "Agenda", "layout": "text", "canvas": "wide", "palette": {"bg": "#F7F5F0", "text": "#171717", "secondary": "#605D57", "accent": "#D95D39", "surface": "#EAE6DE"}, "fonts": {"display": "Inter", "body": "Inter"}, "rule": "Повестка: 3-5 пунктов, дальше секции с тем же визуальным ритмом."},
    {"id": "p_team", "label": "Team", "layout": "photo_top", "canvas": "wide", "palette": {"bg": "#F2F7F4", "text": "#102018", "secondary": "#4F6B5C", "accent": "#1B7A4E", "surface": "#DCE8E1"}, "fonts": {"display": "Manrope", "body": "Manrope"}, "rule": "Команда: роль и зона ответственности. Не выдумывай биографии."},
    {"id": "p_manifesto", "label": "Manifesto", "layout": "full_bleed", "canvas": "wide", "palette": {"bg": "#141414", "text": "#F7F5F0", "secondary": "#C8C2B8", "accent": "#E8FF47", "surface": "#222222"}, "fonts": {"display": "Unbounded", "body": "Manrope"}, "rule": "Манифест: короткие утверждения, много воздуха, один акцент."},
    {"id": "p_minimal", "label": "Minimal", "layout": "text", "canvas": "wide", "palette": {"bg": "#FFFFFF", "text": "#111111", "secondary": "#666666", "accent": "#111111", "surface": "#F3F3F3"}, "fonts": {"display": "Inter", "body": "Inter"}, "rule": "Минимум: заголовок-предложение и одна строка поддержки."},
    {"id": "p_stage", "label": "Stage", "layout": "full_bleed", "canvas": "wide", "palette": {"bg": "#0B0D10", "text": "#F5F1E8", "secondary": "#A39B8E", "accent": "#E8B86D", "surface": "#171B20"}, "fonts": {"display": "Playfair Display", "body": "Manrope"}, "rule": "Сцена: тёмный фон, светлый текст, одна сильная фраза."},
)

CREATIVES: tuple[dict[str, Any], ...] = (
    {"id": "c_offer", "label": "Offer", "layout": "card", "canvas": "square", "palette": {"bg": "#F7F5F0", "text": "#171717", "secondary": "#605D57", "accent": "#D95D39", "surface": "#EAE6DE"}, "fonts": {"display": "Manrope", "body": "Manrope"}, "rule": "Оффер в заголовке, условие в одной строке, один CTA."},
    {"id": "c_ugc", "label": "UGC", "layout": "full_bleed", "canvas": "pin", "palette": {"bg": "#F3EEE6", "text": "#241C14", "secondary": "#746455", "accent": "#C4531A", "surface": "#E4D9C8"}, "fonts": {"display": "Nunito", "body": "Nunito"}, "rule": "Как снято на телефон. Не выдавай постановку за отзыв клиента."},
    {"id": "c_before_after", "label": "Before after", "layout": "split", "canvas": "square", "palette": {"bg": "#F4F6F8", "text": "#121417", "secondary": "#5C6570", "accent": "#1B7A4E", "surface": "#E4E9EE"}, "fonts": {"display": "Manrope", "body": "Manrope"}, "rule": "До и после только если оба состояния описаны в брифе."},
    {"id": "c_bold", "label": "Bold type", "layout": "text", "canvas": "square", "palette": {"bg": "#111111", "text": "#F7F5F0", "secondary": "#C8C2B8", "accent": "#E8FF47", "surface": "#1C1C1C"}, "fonts": {"display": "Unbounded", "body": "Manrope"}, "rule": "Крупный набор, короткий заголовок, без мелкого текста на фото."},
    {"id": "c_hero", "label": "Product hero", "layout": "photo_top", "canvas": "square", "palette": {"bg": "#F7F5F0", "text": "#171717", "secondary": "#605D57", "accent": "#1F6FEB", "surface": "#EAE6DE"}, "fonts": {"display": "Manrope", "body": "Manrope"}, "rule": "Продукт в центре кадра. Текст не перекрывает товар."},
    {"id": "c_proof", "label": "Proof slot", "layout": "card", "canvas": "pin", "palette": {"bg": "#F3F6FB", "text": "#102033", "secondary": "#5B6E82", "accent": "#1F6FEB", "surface": "#E3EAF2"}, "fonts": {"display": "Manrope", "body": "Manrope"}, "rule": "Слот под реальное доказательство. Не сочиняй отзыв, цифру или кейс."},
    {"id": "c_countdown", "label": "Countdown", "layout": "text", "canvas": "story", "palette": {"bg": "#1C140E", "text": "#F7F0E6", "secondary": "#C0B09A", "accent": "#E8B86D", "surface": "#2A2018"}, "fonts": {"display": "Unbounded", "body": "Manrope"}, "rule": "Срок только если он есть в брифе. Держи текст вне нижней safe zone сторис."},
    {"id": "c_problem", "label": "Problem solution", "layout": "split", "canvas": "pin", "palette": {"bg": "#FBF4F3", "text": "#2A1414", "secondary": "#7A5555", "accent": "#C2413A", "surface": "#F0DEDC"}, "fonts": {"display": "Manrope", "body": "Manrope"}, "rule": "Сначала узнаваемая проблема, затем конкретное действие."},
    {"id": "c_feed", "label": "Feed", "layout": "photo_top", "canvas": "pin", "palette": {"bg": "#FFFFFF", "text": "#111111", "secondary": "#555555", "accent": "#111111", "surface": "#F2F2F2"}, "fonts": {"display": "Inter", "body": "Inter"}, "rule": "Лента: кадр читается за секунду, заголовок короткий."},
    {"id": "c_luxury", "label": "Luxury", "layout": "full_bleed", "canvas": "pin", "palette": {"bg": "#161310", "text": "#F6F0E6", "secondary": "#C4B6A4", "accent": "#C6A15B", "surface": "#241F1A"}, "fonts": {"display": "Playfair Display", "body": "Manrope"}, "rule": "Сдержанный люкс: мало слов, спокойный кадр, без кричащей скидки."},
    {"id": "c_sale", "label": "Sale", "layout": "card", "canvas": "square", "palette": {"bg": "#FFF4E8", "text": "#2A1408", "secondary": "#7A4A28", "accent": "#E24B1A", "surface": "#F6D7BE"}, "fonts": {"display": "Unbounded", "body": "Manrope"}, "rule": "Скидка и срок только из брифа. Один акцент, один CTA."},
    {"id": "c_install", "label": "Install", "layout": "split", "canvas": "story", "palette": {"bg": "#0E1A24", "text": "#EAF4FA", "secondary": "#8EABC0", "accent": "#4CC9F0", "surface": "#173040"}, "fonts": {"display": "Manrope", "body": "Manrope"}, "rule": "Установка приложения: польза в первой строке. Не рисуй фальшивую кнопку Download на фото."},
    {"id": "c_lead", "label": "Lead", "layout": "card", "canvas": "square", "palette": {"bg": "#F3F8F4", "text": "#122018", "secondary": "#587064", "accent": "#0F7B6C", "surface": "#DCE8E1"}, "fonts": {"display": "Manrope", "body": "Manrope"}, "rule": "Лид: обещание пользы и понятный следующий шаг."},
    {"id": "c_versus", "label": "Versus", "layout": "split", "canvas": "square", "palette": {"bg": "#F8F4F8", "text": "#241828", "secondary": "#746478", "accent": "#7C3AED", "surface": "#EBE1EA"}, "fonts": {"display": "Manrope", "body": "Manrope"}, "rule": "Сравнение категорий, не атака на чужой бренд."},
    {"id": "c_story", "label": "Story ad", "layout": "full_bleed", "canvas": "story", "palette": {"bg": "#101418", "text": "#F4F7F8", "secondary": "#9AA6B2", "accent": "#F0A35E", "surface": "#1B232C"}, "fonts": {"display": "Manrope", "body": "Manrope"}, "rule": "Сторис 9:16. Текст в центральной зоне, края свободны."},
)


def all_looks() -> list[dict[str, Any]]:
    return [*PRESENTATIONS, *CREATIVES]


def by_id(style_id: str) -> dict[str, Any] | None:
    for item in all_looks():
        if item["id"] == style_id:
            return item
    return None


def ids(kind: str) -> list[str]:
    source = PRESENTATIONS if kind == "presentation" else CREATIVES if kind == "creative" else ()
    return [item["id"] for item in source]


def choose(kind: str, topic: str, requested: str | None = None) -> dict[str, Any]:
    pool = PRESENTATIONS if kind == "presentation" else CREATIVES
    if requested:
        found = by_id(requested)
        if found and found["id"] in {item["id"] for item in pool}:
            return found
    low = (topic or "").casefold()
    hints = {
        "p_pitch": ("питч", "pitch", "инвест"),
        "p_lecture": ("лекц", "урок", "обуч"),
        "p_report": ("отчёт", "отчет", "report", "метрик"),
        "p_case": ("кейс", "case"),
        "p_timeline": ("таймлайн", "истори", "этап"),
        "p_compare": ("сравн", "versus", "против"),
        "p_product": ("продукт", "демо", "product"),
        "p_team": ("команд", "team"),
        "p_minimal": ("минимал", "minimal"),
        "c_sale": ("скидк", "sale", "распродаж"),
        "c_luxury": ("люкс", "премиум", "luxury"),
        "c_story": ("сторис", "stories", "рилс"),
        "c_ugc": ("ugc", "отзыв", "телефон"),
        "c_problem": ("проблем", "боль"),
        "c_install": ("приложен", "install", "скача"),
        "c_lead": ("лид", "заявк", "demo"),
        "c_offer": ("оффер", "offer", "реклам"),
    }
    for item in pool:
        for hint in hints.get(item["id"], ()):
            if hint in low:
                return item
    return pool[0]


def _stem(style_id: str) -> str:
    return style_id.split("_", 1)[1]


def _write_style(item: dict[str, Any]) -> None:
    style_id = item["id"]
    stem = _stem(style_id)
    folder = config.STYLES_DIR / style_id
    folder.mkdir(parents=True, exist_ok=True)
    palette = item["palette"]
    fonts = item["fonts"]
    (folder / f"{stem}.css").write_text(
        "\n".join([
            ":root {",
            f"  --bg: {palette['bg']};",
            f"  --text: {palette['text']};",
            f"  --secondary: {palette['secondary']};",
            f"  --accent: {palette['accent']};",
            f"  --surface: {palette['surface']};",
            f"  --font-display: \"{fonts['display']}\", Arial, sans-serif;",
            f"  --font-body: \"{fonts['body']}\", Arial, sans-serif;",
            "  --size-heading: 68px;",
            "  --size-about: 32px;",
            "  --size-meta: 24px;",
            "  --size-arrow: 36px;",
            "}",
            ".spread { display: flex; flex-direction: column; gap: 28px; min-height: 0; }",
            ".photo { flex: 1 0 42%; border-radius: 18px; }",
            ".mode-b .photo { display: none; }",
            ".theme { color: var(--secondary); }",
            "",
        ]),
        encoding="utf-8",
    )
    font = fonts["display"].replace(" ", "+")
    (folder / f"{stem}.html").write_text(
        f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family={font}:wght@400;600;700&display=swap&subset=cyrillic,latin">
<link rel="stylesheet" href="../slide.css">
<link rel="stylesheet" href="{stem}.css">
</head>
<body>
<div class="slide" id="slide">
  <header><span class="brand"></span><span class="counter"></span></header>
  <main class="spread"><div class="photo"></div><div class="slot"><div class="copy"><h1 class="heading"></h1><p class="about"></p></div></div></main>
  <footer><span class="theme"></span><span class="arrow">→</span></footer>
</div>
<script src="../slide.js"></script>
<script src="{stem}.js"></script>
</body>
</html>
""",
        encoding="utf-8",
    )
    (folder / f"{stem}.js").write_text(
        """window.renderSlide = function (meta = {}, slide = {}, index = 0, total = 1) {
  deck.setup(meta, slide, index, total);
  deck.heading(slide.heading);
  deck.text(".about", slide.about);
  deck.text(".theme", meta.theme);
  deck.fit();
};
""",
        encoding="utf-8",
    )
    (folder / f"{stem}.md").write_text(
        "\n".join([stem, item["rule"], "Поля: mode, heading, about, imagePrompt, photoKind, arenaQueries.", "Один слайд — одна мысль."]),
        encoding="utf-8",
    )
    sample = {
        "meta": {"title": item["label"], "theme": item["label"], "arrow": "→", "canvas": {"format": item["canvas"]}},
        "slides": [
            {"mode": "A", "heading": item["label"], "about": item["rule"][:110]},
            {"mode": "B", "heading": "Следующий шаг", "about": "Один конкретный вывод."},
        ],
    }
    (folder / f"{stem}.sample.json").write_text(json.dumps(sample, ensure_ascii=False, indent=2), encoding="utf-8")


def ensure() -> None:
    for item in all_looks():
        stem = _stem(item["id"])
        folder = config.STYLES_DIR / item["id"]
        needed = [folder / f"{stem}.{ext}" for ext in ("html", "css", "js", "md", "sample.json")]
        if not all(path.exists() for path in needed):
            _write_style(item)

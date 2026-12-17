"""Generate <stem>.sample.json next to each style from its yaml + overrides."""
from __future__ import annotations

import json
from pathlib import Path

import yaml

STYLES_DIR = Path(__file__).resolve().parent.parent / "styles"
PLACEHOLDER = "https://picsum.photos/seed/deckva/920/520"


def _font_family(value: object) -> str:
    if isinstance(value, dict):
        return str(value.get("family") or "Inter")
    if isinstance(value, str) and value:
        return value
    return "Inter"


def _base_meta(style_name: str, y: dict) -> dict:
    fonts = y.get("fonts") or {}
    sizes = y.get("sizes") or {}
    palette = y.get("palette") or {}
    font_urls = y.get("fontUrls") or {}
    return {
        "title": f"Preview · {style_name}",
        "category": (y.get("name") or style_name).upper(),
        "brand": "@deckva",
        "theme": str(y.get("name") or style_name).replace("_", " ").upper(),
        "arrow": y.get("arrow") or "→",
        "palette": {
            "bg": palette.get("bg", "#F7F5F0"),
            "text": palette.get("text", "#171717"),
            "secondary": palette.get("secondary", "#77736D"),
            "accent": palette.get("accent", "#D95D39"),
            "surface": palette.get("surface", "#EAE6DE"),
            **{
                k: v
                for k, v in palette.items()
                if k not in {"bg", "text", "secondary", "accent", "surface"}
            },
        },
        "fonts": {
            "display": _font_family(fonts.get("display")),
            "body": _font_family(fonts.get("body")),
        },
        "sizes": {
            "heading": int(sizes.get("heading", 64)),
            "about": int(sizes.get("about", 30)),
            "meta": int(sizes.get("meta", 22)),
            "arrow": int(sizes.get("arrow", 32)),
        },
        "fontUrls": {
            k: v for k, v in font_urls.items() if isinstance(v, str) and v.strip()
        },
    }


def default_slides() -> list[dict]:
    return [
        {
            "mode": "A",
            "heading": "Обложка карусели",
            "about": "Тестовый слайд с изображением",
            "imageUrl": PLACEHOLDER,
        },
        {
            "mode": "B",
            "heading": "Главная мысль",
            "about": "Короткое пояснение без фото",
        },
        {
            "mode": "B",
            "heading": "Ещё один тезис",
            "about": "Проверка типографики и отступов",
        },
        {
            "mode": "A",
            "heading": "Кадр с фото",
            "about": "Mode A + imageUrl",
            "imageUrl": PLACEHOLDER,
        },
        {
            "mode": "B",
            "heading": "Сохрани и подпишись",
            "about": "CTA · тестовые данные",
        },
    ]


OVERRIDES: dict[str, list[dict]] = {
    "s_quiz": [
        {
            "mode": "A",
            "slideKind": "cover",
            "heading": "Квиз: угадаешь?",
            "about": "5 вопросов · без спойлеров",
            "imageUrl": PLACEHOLDER,
        },
        {
            "mode": "B",
            "slideKind": "question",
            "heading": "Что важнее в первом экране?",
            "about": "Вопрос 1",
            "hint": "Думай как новый пользователь",
            "options": ["Крупный заголовок", "Мелкий текст", "Скрытое меню", "Всё сразу"],
        },
        {
            "mode": "B",
            "slideKind": "question",
            "heading": "Сколько CTA на обложке?",
            "about": "Вопрос 2",
            "options": ["Один", "Два", "Три", "Сколько влезет"],
        },
        {
            "mode": "B",
            "slideKind": "answers",
            "heading": "Ключ",
            "answers": ["1 → Крупный заголовок", "2 → Один"],
        },
    ],
    "s_pain_bingo": [
        {
            "mode": "B",
            "heading": "Бинго болей",
            "about": "Отметь всё знакомое",
            "cells": [
                "Дедлайн «вчера»",
                "Клиент на 5 правок",
                "Пустой бриф",
                "★ BINGO",
                "Нет оплаты",
                "Созвон в 7 утра",
                "Всё срочно",
                "Нет ТЗ",
                "Выгорание",
            ],
            "marked": [0, 2, 4],
        },
        {
            "mode": "A",
            "heading": "Ещё раунд",
            "about": "С фото сверху",
            "imageUrl": PLACEHOLDER,
            "cells": [
                "Скоуп растёт",
                "Нет фидбека",
                "«Сделай красиво»",
                "★ FREE",
                "Переносы",
                "Чат в 23:00",
                "Референс: «как у них»",
                "Правки правками",
                "Оплата потом",
            ],
        },
        {
            "mode": "B",
            "heading": "Узнал себя?",
            "about": "Сохрани, чтобы не повторить",
            "cells": [
                "Дедлайн «вчера»",
                "Клиент на 5 правок",
                "Пустой бриф",
                "★ BINGO",
                "Нет оплаты",
                "Созвон в 7 утра",
                "Всё срочно",
                "Нет ТЗ",
                "Выгорание",
            ],
            "marked": [1, 3, 5, 7],
        },
    ],
    "s_product_vs": [
        {
            "mode": "B",
            "heading": "Мы vs рынок",
            "about": "Честное сравнение без воды",
        },
        {
            "mode": "B",
            "heading": "Сравнение",
            "about": "",
            "rows": [
                {"usual": "Долго и дорого", "us": "Быстро и прозрачно"},
                {"usual": "Шаблон из коробки", "us": "Под вашу задачу"},
                {"usual": "Поддержка «сами»", "us": "Живой чат"},
                {"usual": "Скрытые платежи", "us": "Цена как в смете"},
            ],
        },
        {
            "mode": "B",
            "heading": "Выбирайте нас",
            "about": "Напишите — соберём пилот за неделю",
        },
    ],
    "s_delivery_faq": [
        {
            "mode": "B",
            "heading": "Доставка и оплата",
            "about": "Коротко по делу",
        },
        {
            "mode": "B",
            "heading": "Частые вопросы",
            "items": [
                {
                    "icon": "truck",
                    "question": "Срок доставки?",
                    "answer": "1–3 дня по городу, 3–7 по стране",
                },
                {
                    "icon": "card",
                    "question": "Как оплатить?",
                    "answer": "Карта, СБП, счёт для юрлиц",
                },
                {
                    "icon": "box",
                    "question": "Можно самовывоз?",
                    "answer": "Да, со склада в будни 10–19",
                },
            ],
        },
        {
            "mode": "B",
            "heading": "Готовы заказать?",
            "about": "Оставьте заявку — подтвердим наличие",
        },
    ],
    "s_riddles": [
        {
            "mode": "B",
            "slideKind": "riddle",
            "heading": "Что растёт вниз головой?",
            "about": "Загадка 1",
            "hint": "Зима любит это",
        },
        {
            "mode": "B",
            "slideKind": "answer",
            "heading": "Сосулька",
            "about": "Ответ",
        },
        {
            "mode": "A",
            "slideKind": "riddle",
            "heading": "Без окон, без дверей — полна горница людей",
            "about": "Загадка 2",
            "imageUrl": PLACEHOLDER,
        },
        {
            "mode": "B",
            "slideKind": "answer",
            "heading": "Огурец",
            "about": "Классика",
        },
    ],
    "s_easter_hunt": [
        {
            "mode": "B",
            "slideKind": "hunt",
            "heading": "Найди пасхалку на экране",
            "about": "Подсказка спрятана в деталях",
        },
        {
            "mode": "B",
            "slideKind": "answer",
            "heading": "Открыто",
            "about": "Вот она",
            "secret": "Стрелка в углу ведёт дальше",
        },
        {
            "mode": "A",
            "slideKind": "hunt",
            "heading": "Ещё один уровень",
            "about": "Ищи контраст",
            "imageUrl": PLACEHOLDER,
        },
        {
            "mode": "B",
            "heading": "Охота окончена",
            "about": "Сохрани карусель",
        },
    ],
    "s_spot_diff": [
        {
            "mode": "A",
            "heading": "Найди 3 отличия",
            "about": "Смотри внимательно",
            "hint": "Цвет, деталь, композиция",
            "imageUrl": PLACEHOLDER,
        },
        {
            "mode": "B",
            "heading": "Отличия",
            "about": "1) Акцент 2) Тень 3) Текст",
            "hint": "Сверься с первым кадром",
        },
        {
            "mode": "B",
            "heading": "Получилось?",
            "about": "Кинь в комментарии счёт",
        },
    ],
}


def build_sample(style_name: str, y: dict) -> dict:
    slides = OVERRIDES.get(style_name)
    if slides is None:
        slides = default_slides()
        # лёгкие variant-подсказки для стилей, которые их читают
        if style_name in {"s_faq", "s_mistakes", "s_cheatsheet", "s_popular_faq", "s_newbie_mistakes", "s_rare_facts", "s_core_values"}:
            for i, slide in enumerate(slides):
                slide = dict(slide)
                slide.setdefault("variant", ["milk", "dark", "red", "photo", "cream", "coal"][i % 6])
                slides[i] = slide
    return {"meta": _base_meta(style_name, y), "slides": slides}


def main() -> None:
    written = 0
    for entry in sorted(STYLES_DIR.iterdir()):
        if not entry.is_dir() or not entry.name.startswith("s_"):
            continue
        stem = entry.name.removeprefix("s_")
        yaml_path = entry / f"{stem}.yaml"
        html_path = entry / f"{stem}.html"
        if not yaml_path.exists() or not html_path.exists():
            print(f"skip {entry.name}: missing yaml/html")
            continue
        y = yaml.safe_load(yaml_path.read_text(encoding="utf-8")) or {}
        sample = build_sample(entry.name, y)
        out = entry / f"{stem}.sample.json"
        out.write_text(
            json.dumps(sample, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        written += 1
    print(f"wrote {written} sample files")


if __name__ == "__main__":
    main()

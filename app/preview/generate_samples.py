"""Generate <stem>.sample.json next to each style from its yaml + overrides."""
from __future__ import annotations

import json
from pathlib import Path

import yaml

STYLES_DIR = Path(__file__).resolve().parent.parent / "styles"
PLACEHOLDER = "https://picsum.photos/seed/deckva/920/520"


_FONT_BAN = {
    "Outfit": "Onest",
    "Archivo Black": "Unbounded",
    "Orbitron": "Unbounded",
    "Syne": "Unbounded",
    "Italiana": "Literata",
    "Teko": "Unbounded",
    "Figtree": "Manrope",
    "Epilogue": "Manrope",
    "Libre Baskerville": "Literata",
    "Hind": "Manrope",
    "Tenor Sans": "Manrope",
    "Bodoni Moda": "Playfair Display",
}
_SIZE_FLOOR = {"heading": 56, "about": 32, "meta": 24, "arrow": 36}


def _font_family(value: object) -> str:
    if isinstance(value, dict):
        name = str(value.get("family") or "Inter")
    elif isinstance(value, str) and value:
        name = value
    else:
        name = "Inter"
    return _FONT_BAN.get(name, name)


def _google_url(family: str) -> str:
    name = family.replace(" ", "+")
    if family in {"Cormorant Garamond", "Playfair Display", "Literata", "Fraunces"}:
        q = f"family={name}:ital,wght@0,400;0,600;0,700;1,400;1,600;1,700"
    elif family == "Unbounded":
        q = f"family={name}:wght@500;600;700;800"
    else:
        q = f"family={name}:wght@400;500;600;700;800"
    return (
        f"https://fonts.googleapis.com/css2?{q}"
        f"&display=swap&subset=cyrillic,cyrillic-ext,latin,latin-ext"
    )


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
            key: max(_SIZE_FLOOR[key], int(sizes.get(key, _SIZE_FLOOR[key])))
            for key in _SIZE_FLOOR
        },
        "fontUrls": {
            "display": _google_url(_font_family(fonts.get("display"))),
            "body": _google_url(_font_family(fonts.get("body"))),
            **{
                k: v
                for k, v in font_urls.items()
                if isinstance(v, str) and v.strip() and k not in {"display", "body"}
            },
        },
        "footer_left": "идеи для Pinterest и Threads · 2026",
    }


def default_slides() -> list[dict]:
    return [
        {
            "mode": "A",
            "heading": "Карусели в 2026 сохраняют, если первый кадр уже полезен.",
            "about": "На Pinterest побеждает ясный хук и читаемый текст на кадре. "
            "На Threads заходит спокойный тон без маркетингового пафоса. "
            "Один слайд — одна мысль, без декоративного шума.",
            "imageUrl": PLACEHOLDER,
        },
        {
            "mode": "B",
            "heading": "Пишите так, будто отвечаете другу в комментариях.",
            "about": "Короткие предложения читаются с телефона быстрее длинных абзацев. "
            "Уберите общие фразы и оставьте конкретный совет. "
            "Так пост легче сохранить и переслать.",
        },
        {
            "mode": "B",
            "heading": "Формат важнее эффекта «вау» на один просмотр.",
            "about": "Idea Pin и тред-карусель живут дольше одиночного мема. "
            "Люди возвращаются к чеклистам, разборам и сравнениям. "
            "Соберите серию, к которой есть повод открыть снова.",
        },
        {
            "mode": "A",
            "heading": "Живое фото держит внимание лучше идеального стока.",
            "about": "Достаточно дневного света и понятной сцены. "
            "Текстура, руки, рабочий стол — всё это усиливает доверие. "
            "Подпись пусть объясняет кадр, а не повторяет заголовок.",
            "imageUrl": PLACEHOLDER,
        },
        {
            "mode": "B",
            "heading": "Сохрани себе и отправь тому, кто как раз собирает контент-план.",
            "about": "Если формат зашёл — напиши в комментариях, какой слайд оставить в серии. "
            "Можно переложить под свою нишу без смены структуры. "
            "Пусть карусель работает как шпаргалка, а не как разовый охват.",
        },
    ]


OVERRIDES: dict[str, list[dict]] = {
    "s_quiz": [
        {
            "mode": "A",
            "slideKind": "cover",
            "heading": "Мини-квиз: угадаешь, что реально работает в ленте 2026?",
            "about": "Два вопроса про обложку и CTA. Ответы — на последнем слайде, без длинных лекций.",
            "imageUrl": PLACEHOLDER,
        },
        {
            "mode": "B",
            "slideKind": "question",
            "heading": "Что сильнее цепляет на первом кадре Idea Pin?",
            "about": "Вопрос 1",
            "hint": "Думай как человек, который листает ленту за завтраком",
            "options": [
                "Одна фраза крупно",
                "Абзац мелким шрифтом",
                "Пять кнопок сразу",
                "Логотип на весь кадр",
            ],
        },
        {
            "mode": "A",
            "slideKind": "question",
            "heading": "Сколько призывов к действию на финальном слайде?",
            "about": "Вопрос 2",
            "options": ["Один мягкий", "Два разных", "Три и больше", "Без CTA"],
            "imageUrl": PLACEHOLDER,
        },
        {
            "mode": "B",
            "slideKind": "answers",
            "heading": "Ключ",
            "answers": [
                "1 → Одна фраза крупно",
                "2 → Один мягкий",
            ],
        },
    ],
    "s_product_vs": [
        {
            "mode": "B",
            "heading": "Собирать карусели вручную или в системе — честное сравнение.",
            "about": "Без названий конкурентов: только то, что чувствуешь, когда дедлайн завтра. Полезно для Pinterest и Threads, где важны скорость и узнаваемый стиль.",
        },
        {
            "mode": "A",
            "heading": "Что меняется в рутине",
            "rows": [
                {"usual": "Час на один слайд", "us": "Пакет из готовых стилей"},
                {"usual": "Каждый раз новая сетка", "us": "Одинаковые отступы и шрифты"},
                {"usual": "Правки «с нуля»", "us": "Меняешь текст — кадр живой"},
                {"usual": "Сохраняют редко", "us": "Читаемый хук на обложке"},
            ],
            "imageUrl": PLACEHOLDER,
        },
        {
            "mode": "B",
            "heading": "Попробуй на следующем посте.",
            "about": "Сохрани карусель в закладки и напиши в комментариях, какой пункт откликнулся сильнее всего.",
        },
    ],
    "s_delivery_faq": [
        {
            "mode": "B",
            "heading": "Доставка и оплата без мелкого шрифта.",
            "about": "Три ответа, которые чаще всего спрашивают перед заказом. Сохраните, если собираете витрину или прогрев в Threads.",
        },
        {
            "mode": "B",
            "heading": "Частые вопросы перед оплатой.",
            "items": [
                {
                    "icon": "truck",
                    "question": "Срок доставки?",
                    "answer": "1–3 дня по городу, 3–7 по стране. Статус трека приходит в день отправки.",
                },
                {
                    "icon": "card",
                    "question": "Как оплатить?",
                    "answer": "Карта, СБП или счёт для юрлиц. Чек и закрывающие документы — в тот же день.",
                },
                {
                    "icon": "box",
                    "question": "Можно самовывоз?",
                    "answer": "Да, со склада в будни 10–19. Бронь позиции держим до вечера следующего дня.",
                },
            ],
        },
        {
            "mode": "B",
            "heading": "Готовы заказать — оставьте заявку, подтвердим наличие.",
            "about": "Ответим в рабочее время и пришлём точную дату. Если вопрос не из списка — напишите в комментариях, добавим в эту карусель.",
        },
    ],
    "s_easter_hunt": [
        {
            "mode": "B",
            "slideKind": "hunt",
            "heading": "Найди скрытое слово на кадре.",
            "about": "Подсказка спрятана в деталях композиции. Не листайте сразу — дайте глазу пройтись по углам и контрастам.",
        },
        {
            "mode": "B",
            "slideKind": "answer",
            "heading": "Слово открыто.",
            "about": "Если нашли раньше ответа — вы уже читаете визуал как дизайнер. Это навык, который помогает и в каруселях, и в сторис.",
            "secret": "Стрелка в углу ведёт к следующему уровню",
        },
        {
            "mode": "A",
            "slideKind": "hunt",
            "heading": "Второй уровень: ищите контраст, не центр кадра.",
            "about": "Самое заметное место часто пустое. Смысл сидит там, где взгляд спотыкается о линию или пятно света.",
            "imageUrl": PLACEHOLDER,
        },
        {
            "mode": "B",
            "heading": "Охота окончена — сохраните карусель для разминки команды.",
            "about": "Можно повторить формат со своими фото. Напишите в комментариях, с какого слайда начали читать. И отправьте другу, кто любит визуальные задачки.",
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

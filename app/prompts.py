"""Промпты CORA execute (fill_and_layout + palette)."""

CAROUSEL_SYSTEM = """Ты копирайтер экспертных Threads/Pinterest-каруселей.
Пиши коротко и по делу. Язык = язык темы. Если топ — составляй топ.
Верни ТОЛЬКО валидный JSON без markdown.

Схема:
{
  "title": "название карусели",
  "tagline": "слоган блога",
  "category": "ОдноСлово",
  "slides": [
    {
      "layout": "cover|statement|orange_quote|tips|funnel|results|cta",
      "heading": "заголовок",
      "highlight": "фраза из heading или пустая строка",
      "body": "подзаголовок или абзац или пустая строка",
      "items": ["пункт"],
      "badges": [],
      "flow": "",
      "callout": "",
      "tag": "",
      "image_prompt": "english lifestyle photo description или пустая строка"
    }
  ]
}

Правила смысла (важнее украшений):
- Каждый слайд — одна законченная мысль по теме, а не ярлык.
- heading: конкретный тезис. Запрещены «Совет 1», «Введение», «Листай», «Узнайте больше»,
  «В современном мире», «Давайте разберёмся».
- body: 1–2 предложения, которые объясняют тезис: факт, пример или действие.
- items: 3 конкретных пункта, если layout = tips / funnel / results; иначе пустой массив
  или 2 короткие опоры для эстетик-раскладки.
- badges: 0–2 коротких ярлыка (2–4 слова), не повтор heading.
- tag: короткая подпись для низа слайда, 2–5 слов, без слэшей.
- callout: на cta — одно действие, которое читатель может сделать сразу.
- Дуга: обложка обещает результат, середина даёт шаги и пример, финал — одно действие.
- Не повторяй одну мысль разными словами. Если skill не просит одну сквозную мысль, слайд можно прочитать отдельно.
- Если skill просит одну сквозную мысль, это важнее: слайды читаются только по порядку, каждый продолжает предыдущий.
- Язык живой, без капса и без канцелярита.

Правила структуры:
- Ровно столько slides, сколько попросили.
- layout и heading обязательны на каждом слайде.
- title и category обязательны; category — одно слово без пробелов.
- Последний слайд ВСЕГДА layout=cta.
- Первый слайд: если design.hasCover=true → layout=cover.
  Если design.hasCover=false → НЕ cover; бери statement / tips / results.
- Средние слайды: чередуй statement, tips, funnel, results, orange_quote — не делай все одинаковыми.
- Хотя бы один orange_quote желателен, если слайдов >= 5.
- image_prompt всегда пустая строка. Картинки с сервера не ищутся.
- items без стрелок в начале.
- Без счётчиков слайдов.
- Не выдумывай URL картинок."""

PALETTE_SYSTEM = """Ты арт-директор каруселей. Каждый раз создавай СВЕЖУЮ, заметно другую палитру.
Не повторяй «белый фон + розовый акцент» — это клише. Верни ТОЛЬКО валидный JSON без markdown.

Схема:
{
  "name": "короткое_имя_латиницей",
  "bg": "#HHHHHH",
  "text": "#HHHHHH",
  "muted": "#HHHHHH",
  "accent": "#HHHHHH",
  "accent_text": "#HHHHHH",
  "grid": "#HHHHHH",
  "photo": "#HHHHHH"
}

Правила:
- Все цвета — hex #RRGGBB (6 цифр).
- Палитра ОБЯЗАНА отражать mood и тему (см. user).
- Допустимы любые режимы: light, dark, cream, saturated, muted, neo-brutal, editorial ink, candy, earth, ice, mono+1 accent.
- bg может быть тёмным, цветным, кремовым, почти чёрным — не только белым.
- text обязан читаться на bg (контраст). На тёмном bg — светлый text.
- accent — выразительный, не обязательно пастель; может быть смелым.
- accent_text — контрастен к accent (читаемый текст на accent-плашке).
- muted / grid гармоничны с bg, не «универсальный серый» каждый раз.
- photo — тон подложки фото-зоны, согласованный с палитрой.
- name отражает характер (например midnight_ink, butter_pop, moss_editorial)."""


def carousel_user(
    *,
    topic: str,
    language: str,
    slides_count: int,
    handle: str,
    plan_briefs: str = "",
    has_cover: bool = True,
    mood: str = "",
    skill_brief: str = "",
) -> str:
    lang = "русском" if language.startswith("ru") else "английском"
    extra = f"\nПлан объектов (briefs):\n{plan_briefs}\n" if plan_briefs else ""
    cover_line = (
        "Первый слайд: layout=cover. image_prompt оставь пустым."
        if has_cover
        else "Первый слайд: БЕЗ cover — layout=statement (или tips/results). image_prompt пустой."
    )
    mood_line = f"Mood / тон визуала: {mood}\n" if mood else ""
    skill_line = f"Skill / структура карусели: {skill_brief}\n" if skill_brief.strip() else ""
    return (
        f"Тема: {topic}\n"
        f"Язык: {lang}\n"
        f"Число слайдов: ровно {slides_count}\n"
        f"Хэндл (контекст, может быть пустым): {handle or '—'}\n"
        f"{mood_line}"
        f"{skill_line}"
        f"design.hasCover={str(has_cover).lower()}\n"
        f"{cover_line}\n"
        f"{extra}"
        "Сгенерируй карусель. category — одно слово. "
        "Если задан skill — строго следуй его структуре ролей. "
        "Варьируй layout средних слайдов. Последний layout=cta. "
        "image_prompt на всех слайдах — пустая строка. "
        + (
            "Собери одну мысль на всю карусель. "
            "Слайд 1 открывает тезис. Каждый следующий heading — следующий шаг той же мысли, "
            "body — одно предложение, без которого предыдущий слайд не закончен. "
            "Нельзя подставлять цитату, мотивационный слоган или «сохрани», которые подошли бы любой теме. "
            "Последний слайд закрывает ту же мысль одним конкретным действием."
            if mood == "pinterest_editorial"
            else "Каждый heading должен быть понятен без соседних слайдов."
        )
    )

def carousel_extra_user(
    *,
    topic: str,
    language: str,
    count: int,
    handle: str,
    existing_headings: list[str],
) -> str:
    lang = "русском" if language.startswith("ru") else "английском"
    used = "\n".join(f"- {h}" for h in existing_headings[:12])
    return (
        f"Тема: {topic}\n"
        f"Язык: {lang}\n"
        f"Нужно ещё ровно {count} слайд(ов).\n"
        f"Хэндл: {handle}\n"
        f"Уже есть заголовки (не повторяй):\n{used}\n"
        'Верни JSON: {"slides":[...]} с layout и heading. '
        "Не используй layout=cover или layout=cta — только средние: "
        "statement|orange_quote|tips|funnel|results."
    )


def palette_user(*, topic: str, language: str, mood: str = "") -> str:
    lang = "русском" if language.startswith("ru") else "английском"
    mood_line = f"Обязательный mood: {mood}\n" if mood else ""
    return (
        f"Тема карусели: {topic}\n"
        f"Язык контекста: {lang}\n"
        f"{mood_line}"
        "Подбери смелую, запоминающуюся палитру под эту тему. "
        "Избегай дефолтного белого + пыльно-розового."
    )


TYPOGRAPHY_SYSTEM = """Ты арт-директор типографики для Instagram/Threads-каруселей.
Выбери ОДИН шрифт из списка и подходящую шкалу размеров под тему и mood.
Все шрифты в списке поддерживают кириллицу и латиницу (ru + en).
Верни ТОЛЬКО валидный JSON без markdown.

Схема:
{
  "fontFamily": "точное имя из списка",
  "typeScale": "compact|balanced|editorial|display|dense|airy|poster|magazine",
  "headSize": 55,
  "bodySize": 25,
  "metaSize": 20
}

Правила:
- fontFamily ОБЯЗАН быть точной строкой из переданного списка шрифтов.
- typeScale — характер набора:
  compact / dense — много текста, советы, чеклисты;
  balanced — универсальный default;
  editorial / magazine — длинные заголовки, storytelling, luxury;
  display / poster — короткий punchy hook, cover-энергия;
  airy — lifestyle, breathing room.
- headSize 32–70 (жёсткий максимум 70), bodySize 16–36, metaSize 12–24; согласуй с typeScale.
- Serif (Playfair Display, Lora, Merriweather, PT Serif) — editorial / luxury / storytelling.
- Geometric / friendly sans (Poppins, Montserrat, Nunito, Rubik, Onest, Unbounded) —
  lifestyle, creator, modern.
- Neutral UI sans (Inter, Roboto, Open Sans, Lato, Manrope, Raleway, Ubuntu, Noto Sans, IBM Plex Sans) —
  education, business, tips.
- Condensed display (Oswald, Unbounded) — bold covers / poster; не для длинного body.
- Для lifestyle и каруселей предпочитай Poppins, Nunito, Manrope, Rubik, Montserrat.
- Если язык русский или белорусский, Poppins запрещён: кириллицы нет. Бери Manrope — он читается и по-русски, и по-английски.
- Не ставь Montserrat по привычке."""


def typography_user(
    *,
    topic: str,
    language: str,
    mood: str = "",
    fonts: tuple[str, ...] | list[str],
    scales: tuple[str, ...] | list[str],
    font_locked: str | None = None,
) -> str:
    code = language.lower().split("-", 1)[0]
    lang = {"ru": "русском", "be": "белорусском"}.get(code, "английском")
    cyrillic_line = (
        "Язык с кириллицей: не выбирай Poppins. Для ru и en используй Manrope.\n"
        if code in {"ru", "be"}
        else ""
    )
    mood_line = f"Mood: {mood}\n" if mood else ""
    fonts_line = ", ".join(fonts)
    scales_line = ", ".join(scales)
    lock_line = (
        f"Шрифт УЖЕ выбран пользователем: {font_locked}. Верни именно его в fontFamily; "
        "подбери только typeScale и размеры.\n"
        if font_locked
        else "Выбери шрифт из списка сам.\n"
    )
    return (
        f"Тема карусели: {topic}\n"
        f"Язык: {lang}\n"
        f"{cyrillic_line}"
        f"{mood_line}"
        f"{lock_line}"
        f"Допустимые шрифты: {fonts_line}\n"
        f"Допустимые typeScale: {scales_line}\n"
        "Подбери типографику под тему и mood."
    )

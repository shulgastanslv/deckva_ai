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

Правила смысла (важнее украшений и важнее skill):
- Предмет карусели — тема пользователя. Skill задаёт только форму (шаги, мифы, список), не подменяет предмет.
- Каждый слайд — одна законченная мысль ИМЕННО по этой теме: факт, шаг, команда, ошибка, сравнение или проверка.
- Запрещено подменять тему универсальным советом, который подошёл бы чему угодно:
  «сузь до одного результата», «сделай первый кусок», «контент-план», «четыре выхода»,
  «один день в неделю», «допиши черновик», «сохрани», мотивационный слоган.
- Если тема про сервер на Python — слайды про код, порт, запрос и проверку ответа.
  Если тема про тесто — про тесто. Не про то, как вести блог, пока тема сама не про блог.
- В слайдах после обложки назови предмет темы своими словами (server можно писать как «сервер»).
  Обложка не считается: там тема и так стоит заголовком.
- heading: конкретный тезис. Запрещены «Совет 1», «Введение», «Листай», «Узнайте больше»,
  «В современном мире», «Давайте разберёмся».
- body: 1–2 предложения, которые объясняют тезис. Нужен предметный якорь: команда, число,
  имя инструмента, объект или проверяемый результат. Не выдумывай исследования, проценты и чужие цитаты.
- items: 3 конкретных пункта по теме, если layout = tips / funnel / results; иначе пустой массив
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

PALETTE_SYSTEM = """Ты арт-директор каруселей. Палитра уже собрана: Pinterest Palette 2026.
Пять опор: Cool Blue, Jade, Plum Noir, Wasabi, Persimmon.
Выбери ОДНО готовое имя из списка пользователя. Не выдумывай цвета и не меняй имя.
Верни ТОЛЬКО JSON без markdown: {"name": "точное_имя_из_списка"}

Правила выбора:
- Имя копируй символ в символ из списка.
- Смотри на предмет темы, не на настроение «сделай красиво».
- Код, учёба, фокус — лёд и синь. Еда и праздник — хурма. Красота и вечер — слива.
  Природа и дом — нефрит. Спорт, сцена, скорость — васаби.
- Если тема сидит между двумя, бери ту, чей фон не спорит с предметом.
- Не выбирай одну и ту же палитру по привычке. Соседние темы должны расходиться, если предметы разные."""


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
    seed: str = "",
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
    seed_line = (
        f"Материал автора (факты берь отсюда, не спорь с ним):\n{seed.strip()}\n"
        if seed.strip()
        else ""
    )
    return (
        f"Тема: {topic}\n"
        f"Язык: {lang}\n"
        f"Число слайдов: ровно {slides_count}\n"
        f"Хэндл (контекст, может быть пустым): {handle or '—'}\n"
        f"{mood_line}"
        f"{skill_line}"
        f"{seed_line}"
        f"design.hasCover={str(has_cover).lower()}\n"
        f"{cover_line}\n"
        f"{extra}"
        "Сгенерируй карусель по предмету темы, не про то, как придумать тему. "
        "title — короткая формулировка темы, без слова Brief. category — одно слово. "
        "Если задан skill — следуй его форме, но каждый тезис всё равно про предмет темы. "
        "Плохо для темы «как сделать сервер на Python»: «Сузь до одного результата». "
        "Хорошо: «python -m http.server 8000 отдаёт папку на 127.0.0.1:8000». "
        "Если тема другая — другие факты, пример не копируй. "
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


def palette_user(*, topic: str, language: str, mood: str = "", catalog: str = "") -> str:
    lang = "русском" if language.startswith("ru") else "английском"
    mood_line = f"Mood каркаса: {mood}\n" if mood else ""
    return (
        f"Тема карусели: {topic}\n"
        f"Язык контекста: {lang}\n"
        f"{mood_line}"
        "Выбери одну палитру по предмету темы.\n"
        f"Список:\n{catalog}\n"
        'Верни JSON: {"name": "имя_из_списка"}.'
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

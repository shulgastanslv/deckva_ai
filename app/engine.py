import os
import json
from pathlib import Path
from datetime import datetime
import requests
import yaml
from search import search_arena_for_images
from fabric import build_fabric_doc
from dotenv import load_dotenv, find_dotenv
from errors import AppError, bad_request, from_http_error, internal, not_found, upstream
import journal

ROOT = Path(__file__).parent.parent
env_path = find_dotenv(usecwd=False)   # usecwd=False — искать от __file__, не от cwd
load_dotenv(env_path)

def _require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise AppError(
            "ENV_MISSING",
            f"Переменная окружения {name!r} не задана.",
            stage="boot.env",
            status_code=500,
            hint=f"Добавьте {name} в {ROOT / '.env'} или экспортируйте в окружение.",
            details={"env": name},
        )
    return value

OPENROUTER_URL = os.getenv(
    "OPENROUTER_URL", "https://openrouter.ai/api/v1/chat/completions"
)


API_KEY = _require_env("OPENROUTER_API_KEY")
MODEL = os.getenv("OPENROUTER_MODEL", "google/gemini-2.5-flash-lite")
ROOT = Path(__file__).parent
STYLES_DIR = ROOT / "styles"
CONTENT_PATH = ROOT / "content.json"
OUT_DIR = ROOT / "out"
ARENA_TOKEN = _require_env("ARENA_TOKEN")
PROMPT = """Ты — арт-директор Pinterest-каруселей. Верни только JSON.

Схема:
{
  "meta": {
    "title": string,
    "category": string,
    "brand": string,
    "theme": string,
    "palette": { "bg": "#RRGGBB", "text": "#RRGGBB", "secondary": "#RRGGBB", "accent": "#RRGGBB", "surface": "#RRGGBB" },
    "fonts": { "display": string, "body": string },
    "sizes": { "heading": number, "about": number, "meta": number, "arrow": number },
    "fontUrls": { "display": string, "body": string },
    "arrow": string
  },
  "slides": [
    {
      "mode": "A" | "B",
      "heading": string,
      "about": string,
      "imagePrompt"?: string,
      "arenaQueries"?: string[]
    }
  ]
}

ЖЁСТКИЕ ПРАВИЛА ПО imagePrompt:
- Если mode == "A" — поле imagePrompt ОБЯЗАТЕЛЬНО и непустое.
- Если mode == "B" — поле imagePrompt ЗАПРЕЩЕНО. Ключа imagePrompt в объекте быть не должно.
- Чередуй A и B.

Остальные правила:
- brand из пользовательского запроса ОБЯЗАТЕЛЕН: используй его как meta.brand
  и в подписях (например, @username или название).
- Язык текстов: пиши heading, about, theme, title, category на указанном языке.
- imagePrompt и arenaQueries — ВСЕГДА на английском, независимо от языка.
- arrow — один символ из набора: "→", "↗", "»", "⟶", "➜".
- fonts.display и fonts.body — названия шрифтов. Если шрифт не Inter,
  верни в fontUrls ссылку на Google Fonts.
- Палитра соответствует теме; акцент — точечно.
- heading — 2–3 строки, about — 1–2 строки.
- Последний слайд — CTA.
- brand, theme, palette, fonts, sizes — одинаковы для всей карусели.
- Без градиентов, теней, свечений, буллетов, декоративных рамок.
- imagePrompt описывает конкретную сцену.
- arenaQueries: 2–3 коротких английских запроса для Are.na.
"""

REQUIRED_META = {"title", "category", "brand", "theme", "palette", "fonts", "sizes", "arrow"}
REQUIRED_PALETTE = {"bg", "text", "secondary", "accent", "surface"}
REQUIRED_FONTS = {"display", "body"}
REQUIRED_SIZES = {"heading", "about", "meta", "arrow"}
REQUIRED_SLIDE = {"mode", "heading", "about"}


def discover_styles() -> dict[str, dict[str, Path]]:
    """
    Ожидает:
        styles/s_<name>/<name>.yaml
        styles/s_<name>/<name>.html
    Имя стиля в API = имя папки (например "s_base").
    """
    styles: dict[str, dict[str, Path]] = {}
    if not STYLES_DIR.exists():
        return styles

    for entry in STYLES_DIR.iterdir():
        if not entry.is_dir():
            continue

        style_name = entry.name              # "s_base"
        file_stem = style_name.removeprefix("s_")  # "base"

        yaml_path = entry / f"{file_stem}.yaml"
        html_path = entry / f"{file_stem}.html"

        if yaml_path.exists() and html_path.exists():
            styles[style_name] = {"yaml": yaml_path, "html": html_path}
        else:
            missing = [p.name for p in (yaml_path, html_path) if not p.exists()]
            journal.warning(
                "style_skipped",
                style=style_name,
                missing=",".join(missing),
                stage="styles.discover",
            )

    return styles

def resolve_style(style_name: str) -> dict[str, Path]:
    styles = discover_styles()
    if style_name not in styles:
        raise not_found(
            "STYLE_NOT_FOUND",
            f"Стиль '{style_name}' не найден.",
            stage="styles.resolve",
            hint="Вызовите GET /styles и передайте существующее имя, либо не указывайте style_name.",
            style=style_name,
            available=sorted(styles)[:40],
            available_count=len(styles),
        )
    return styles[style_name]


def normalize(data: dict) -> dict:
    for slide in data.get("slides", []):
        mode = slide.get("mode")
        if mode == "B":
            slide.pop("imagePrompt", None)
        elif mode == "A":
            if not slide.get("imagePrompt"):
                slide["imagePrompt"] = "editorial photo, neutral composition"
    return data


def validate(data: dict) -> list[str]:
    errors = []

    meta = data.get("meta")
    if not isinstance(meta, dict):
        return ["meta отсутствует или не объект"]

    missing = REQUIRED_META - meta.keys()
    if missing:
        errors.append(f"meta: нет полей {sorted(missing)}")

    if not REQUIRED_PALETTE.issubset(meta.get("palette", {}).keys()):
        errors.append(f"meta.palette: нужны {sorted(REQUIRED_PALETTE)}")
    if not REQUIRED_FONTS.issubset(meta.get("fonts", {}).keys()):
        errors.append(f"meta.fonts: нужны {sorted(REQUIRED_FONTS)}")
    if not REQUIRED_SIZES.issubset(meta.get("sizes", {}).keys()):
        errors.append(f"meta.sizes: нужны {sorted(REQUIRED_SIZES)}")

    slides = data.get("slides")
    if not isinstance(slides, list) or not slides:
        errors.append("slides: пустой или не список")
        return errors

    for i, slide in enumerate(slides):
        missing = REQUIRED_SLIDE - slide.keys()
        if missing:
            errors.append(f"slides[{i}]: нет полей {sorted(missing)}")
            continue
        if slide["mode"] not in ("A", "B"):
            errors.append(f"slides[{i}]: mode должен быть A или B")
            continue
        if slide["mode"] == "B":
            slide.pop("imagePrompt", None)
        if slide["mode"] == "A" and not slide.get("imagePrompt"):
            errors.append(f"slides[{i}]: mode A требует imagePrompt")

    return errors

STYLE_PICK_PROMPT = """Ты выбираешь визуальный стиль для Pinterest-карусели.
Верни ТОЛЬКО JSON: {{"style": "<имя стиля>", "reason": "<кратко>"}}.

Доступные стили:
{styles}

Тема: {topic}
Бренд: {brand}
Язык: {language}
Количество слайдов: {slides_count}

Выбери наиболее подходящий стиль из списка. Используй только имена из списка."""

def pick_style(
    topic: str,
    styles: dict[str, dict[str, Path]],
    brand: str | None = None,
    language: str = "ru",
    slides_count: int = 6,
) -> str:
    if not styles:
        raise not_found(
            "STYLES_EMPTY",
            "Нет доступных стилей для авто-выбора.",
            stage="styles.pick",
            hint="Проверьте папку app/styles: нужны пары *.yaml + *.html.",
        )

    # Собираем краткие описания
    catalog = {}
    for name, paths in styles.items():
        y = load_style_yaml(paths["yaml"])
        catalog[name] = {
            "description": y.get("description", ""),
            "when": y.get("when", {}),
        }

    try:
        response = requests.post(
            OPENROUTER_URL,
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://localhost",
                "X-Title": "style-picker",
            },
            json={
                "model": MODEL,
                "messages": [
                    {
                        "role": "system",
                        "content": STYLE_PICK_PROMPT.format(
                            styles=json.dumps(catalog, ensure_ascii=False, indent=2),
                            topic=topic,
                            brand=brand or "-",
                            language=language,
                            slides_count=slides_count,
                        ),
                    },
                    {"role": "user", "content": topic},
                ],
                "temperature": 0.2,
                "response_format": {"type": "json_object"},
            },
            timeout=60,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        picked = json.loads(content).get("style")
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise from_http_error(exc, stage="styles.pick.openrouter", service="openrouter") from exc

    if picked not in styles:
        fallback = next(iter(styles))
        journal.warning(
            "style_pick_fallback",
            stage="styles.pick",
            picked=picked,
            fallback=fallback,
        )
        return fallback
    return picked

def load_style_yaml(yaml_path: Path) -> dict:
    try:
        with open(yaml_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except Exception as exc:  # noqa: BLE001
        raise internal(
            "STYLE_YAML_READ",
            f"Не удалось прочитать yaml стиля: {yaml_path.name}",
            stage="styles.yaml",
            hint="Проверьте кодировку UTF-8 и синтаксис YAML.",
            cause=exc,
            path=str(yaml_path),
        ) from exc
    if not isinstance(data, dict):
        raise bad_request(
            "STYLE_YAML_INVALID",
            f"Yaml стиля пустой или не объект: {yaml_path.name}",
            stage="styles.yaml",
            path=str(yaml_path),
        )
    return data


def _format_questions(questions: list[str] | None) -> str:
    cleaned = [q.strip() for q in (questions or []) if isinstance(q, str) and q.strip()]
    if not cleaned:
        return ""
    lines = "\n".join(f"- {q}" for q in cleaned)
    return (
        "Правила / ответы на уточняющие вопросы (обязательно соблюдай):\n"
        f"{lines}\n\n"
    )


def generate(
    topic: str,
    style: dict,
    slides_count: int = 6,
    brand: str | None = None,
    language: str = "ru",
    questions: list[str] | None = None,
) -> dict:
    brand_line = f"Бренд/ник: {brand}\n" if brand else ""
    lang_line = f"Язык текстов: {language}\n"
    rules_block = _format_questions(questions)

    user_message = (
        f"Тема карусели: {topic}\n"
        f"{brand_line}"
        f"{lang_line}"
        f"Количество слайдов: {slides_count}\n\n"
        f"{rules_block}"
        f"Ориентиры по стилю:\n"
        f"{json.dumps(style, ensure_ascii=False, indent=2)}"
    )

    try:
        response = requests.post(
            OPENROUTER_URL,
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://localhost",
                "X-Title": "editorial-carousel",
            },
            json={
                "model": MODEL,
                "messages": [
                    {"role": "system", "content": PROMPT},
                    {"role": "user", "content": user_message},
                ],
                "temperature": 0.8,
                "response_format": {"type": "json_object"},
            },
            timeout=120,
        )
        response.raise_for_status()
        payload = response.json()
        content = payload["choices"][0]["message"]["content"]
        return json.loads(content)
    except AppError:
        raise
    except (KeyError, IndexError, TypeError) as exc:
        raise upstream_llm_shape(exc) from exc
    except Exception as exc:  # noqa: BLE001
        if isinstance(exc, json.JSONDecodeError):
            raise from_http_error(exc, stage="generate.llm.parse", service="openrouter") from exc
        raise from_http_error(exc, stage="generate.llm", service="openrouter") from exc


def upstream_llm_shape(exc: BaseException) -> AppError:
    return upstream(
        "OPENROUTER_BAD_SHAPE",
        "OpenRouter вернул ответ без ожидаемого content/choices.",
        stage="generate.llm.parse",
        hint="Проверьте модель OPENROUTER_MODEL и ключ API.",
        cause=exc,
        service="openrouter",
    )



def attach_images(data: dict) -> dict:
    for slide in data.get("slides", []):
        if slide.get("mode") != "A":
            continue

        urls = search_arena_for_images(
            topic=slide.get("imagePrompt", ""),
            count=1,
            bearer_token=ARENA_TOKEN,
            queries=(slide.get("arenaQueries") or [])[:1] or None,
        )
        if urls:
            slide["imageUrl"] = urls[0]
        else:
            journal.warning(
                "image_not_found",
                stage="generate.images",
                prompt=slide.get("imagePrompt"),
                heading=slide.get("heading"),
            )

    return data


def make_run_dir(style_name: str, out_root: Path | None = None) -> Path:
    base = (out_root or OUT_DIR)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    safe_style = "".join(c if c.isalnum() or c in "-_" else "_" for c in style_name)
    run_dir = base / f"{safe_style}_{stamp}"
    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir


ANALYZE_PROMPT = """Ты помогаешь уточнить бриф карусели. Верни только JSON:

{
  "message": string,              // один короткий вопрос ИЛИ фраза «можно генерировать»
  "suggestions": string[],        // ровно 3 коротких чипа-ответа (2–5 слов), либо []
  "questions": string[],          // всегда []
  "ready_to_generate": boolean
}

Правила (строго):
- Максимум один уточняющий вопрос за раз.
- Если в answers уже есть 2+ ответа — всегда ready_to_generate=true и suggestions=[].
- Не повторяй варианты, которые уже есть в answers.
- Если темы достаточно — ready_to_generate=true, suggestions=[].
- Язык = language.
"""


def analyze_topic(
    topic: str,
    language: str = "ru",
    answers: list[str] | None = None,
) -> dict:
    answers_block = ""
    cleaned = [a.strip() for a in (answers or []) if isinstance(a, str) and a.strip()]
    if cleaned:
        answers_block = "Уже известные ответы:\n" + "\n".join(f"- {a}" for a in cleaned) + "\n\n"

    user_message = (
        f"Тема: {topic}\n"
        f"Язык: {language}\n\n"
        f"{answers_block}"
        "Сформулируй следующий шаг для карусели."
    )

    try:
        response = requests.post(
            OPENROUTER_URL,
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://localhost",
                "X-Title": "editorial-analyze",
            },
            json={
                "model": MODEL,
                "messages": [
                    {"role": "system", "content": ANALYZE_PROMPT},
                    {"role": "user", "content": user_message},
                ],
                "temperature": 0.5,
                "response_format": {"type": "json_object"},
            },
            timeout=60,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        data = json.loads(content)
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise from_http_error(exc, stage="analyze.llm", service="openrouter") from exc
    taken = {a.casefold() for a in cleaned}
    suggestions = [
        str(s).strip()
        for s in (data.get("suggestions") or [])
        if str(s).strip() and str(s).strip().casefold() not in taken
    ][:3]
    ready = bool(data.get("ready_to_generate")) or len(cleaned) >= 2 or not suggestions
    return {
        "message": str(data.get("message") or "").strip()
        or (
            "Можно собирать карусель."
            if ready
            else "Уточните пару деталей — и соберу карусель."
        ),
        "suggestions": [] if ready else suggestions,
        "questions": [],
        "ready_to_generate": ready,
    }


def run(
    topic: str,
    style_name: str | None = None,
    slides_count: int = 6,
    brand: str | None = None,
    language: str = "ru",
    questions: list[str] | None = None,
    out_root: Path | None = None,
) -> dict:
    if not topic or not topic.strip():
        raise bad_request(
            "TOPIC_EMPTY",
            "topic не задан.",
            stage="generate.validate",
            hint="Передайте непустой topic в теле запроса.",
        )

    styles = discover_styles()
    if not styles:
        raise not_found(
            "STYLES_EMPTY",
            "Нет доступных стилей в styles/.",
            stage="generate.styles",
            hint="В каждой папке s_<name> должны быть <name>.yaml и <name>.html.",
        )

    if style_name is None:
        style_name = pick_style(topic, styles, brand, language, slides_count)
        journal.info("style_auto_picked", stage="generate.styles", style=style_name)

    style_paths = resolve_style(style_name)
    style = load_style_yaml(style_paths["yaml"])

    journal.info(
        "generate_start",
        stage="generate.llm",
        style=style_name,
        slides=slides_count,
        language=language,
        brand=brand or "-",
    )

    data = generate(
        topic.strip(),
        style,
        slides_count=slides_count,
        brand=brand,
        language=language,
        questions=questions,
    )
    data = normalize(data)

    # Если brand задан — жёстко фиксируем в meta
    if brand:
        data.setdefault("meta", {})
        if isinstance(data["meta"], dict):
            data["meta"]["brand"] = brand

    errors = validate(data)
    if errors:
        raise bad_request(
            "CONTENT_VALIDATION",
            "Модель вернула карусель, которая не проходит схему.",
            stage="generate.validate",
            hint="Повторите генерацию или упростыте topic/questions.",
            issues=errors,
        )

    data = attach_images(data)
    data["meta"]["style"] = style_name
    data["meta"]["language"] = language

    try:
        run_dir = make_run_dir(style_name, out_root)
        fabric_doc = build_fabric_doc(data)
        fabric_path = run_dir / "fabric.json"
        fabric_path.write_text(
            json.dumps(fabric_doc, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception as exc:  # noqa: BLE001
        raise internal(
            "FABRIC_WRITE",
            "Не удалось сохранить fabric.json.",
            stage="generate.persist",
            hint="Проверьте права на запись в app/out.",
            cause=exc,
        ) from exc

    journal.info(
        "generate_ok",
        stage="generate.done",
        style=style_name,
        out_dir=str(run_dir),
        slides=len(data.get("slides") or []),
    )

    return {
        "style": style_name,
        "brand": data["meta"].get("brand"),
        "language": language,
        "content": data,
        "out_dir": str(run_dir),
        "fabric": fabric_doc,
        "fabric_path": str(fabric_path),
    }


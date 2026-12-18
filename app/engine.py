"""Генерация каруселей: стили, LLM, нормализация, persist."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

import brief as brief_mod
import config
import journal
import llm
from errors import AppError, bad_request, from_http_error, internal, not_found
from fabric import build_fabric_doc
from search import search_arena_for_images

STYLES_DIR = config.STYLES_DIR
OUT_DIR = config.OUT_DIR

PROMPT = f"""Ты — арт-директор Pinterest/Threads-каруселей. Верни только JSON.

Схема:
{{
  "meta": {{
    "title": string,
    "category": string,
    "brand": string,
    "theme": string,
    "palette": {{ "bg": "#RRGGBB", "text": "#RRGGBB", "secondary": "#RRGGBB", "accent": "#RRGGBB", "surface": "#RRGGBB" }},
    "fonts": {{ "display": string, "body": string }},
    "sizes": {{ "heading": number, "about": number, "meta": number, "arrow": number }},
    "fontUrls": {{ "display": string, "body": string }},
    "arrow": string
  }},
  "slides": [
    {{
      "mode": "A" | "B",
      "heading": string,
      "about": string,
      "imagePrompt"?: string,
      "arenaQueries"?: string[]
    }}
  ]
}}

ЖЁСТКИЕ ПРАВИЛА ПО imagePrompt:
- mode A — imagePrompt обязателен и непустой.
- mode B — ключа imagePrompt быть не должно.
- Чередуй A и B.

Остальные правила:
- Язык текстов: heading, about, theme, title, category на указанном языке.
- imagePrompt и arenaQueries — всегда на английском.
- arrow — один из: "→", "↗", "»", "⟶", "➜", либо "" если show_arrow=нет.
- fonts.display/body — только с кириллицей и латиницей: {", ".join(config.SAFE_FONTS)}.
- fontUrls: Google Fonts с subset=cyrillic,latin (если не Inter — ссылка обязательна).
- КАЖДЫЙ раз заново выбирай palette и fonts ПОД ТЕМУ. Не копируй дефолты стиля.
- sizes: heading ≥ {config.SIZE_FLOOR["heading"]}, about ≥ {config.SIZE_FLOOR["about"]},
  meta ≥ {config.SIZE_FLOOR["meta"]}, arrow ≥ {config.SIZE_FLOOR["arrow"]}.
- heading — 1–2 предложения; about — 2–3 предложения; без AI-слопа.
- Последний слайд — CTA.
- Если show_brand=нет — meta.brand = "".
- Если show_brand=да — используй переданный brand как короткий ник/имя (не пиши colors/fonts в тексты).
- Никогда не вставляй в heading/about/brand строки вида "colors bg #… fonts display …".
- Без градиентов, теней, буллетов, квадратиков, звёзд и декоративного шума в текстах.
- arenaQueries: 2–3 коротких английских запроса для Are.na.
"""

STYLE_PICK_PROMPT = """Ты выбираешь визуальный стиль для Pinterest-карусели.
Верни ТОЛЬКО JSON: {{"style": "<имя стиля>", "reason": "<кратко>"}}.

Доступные стили:
{styles}

Тема: {topic}
Бренд: {brand}
Язык: {language}
Количество слайдов: {slides_count}

Выбери наиболее подходящий стиль из списка. Используй только имена из списка."""

REQUIRED_META = {"title", "category", "brand", "theme", "palette", "fonts", "sizes", "arrow"}
REQUIRED_PALETTE = {"bg", "text", "secondary", "accent", "surface"}
REQUIRED_FONTS = {"display", "body"}
REQUIRED_SIZES = {"heading", "about", "meta", "arrow"}
REQUIRED_SLIDE = {"mode", "heading", "about"}

_ACRONYMS = frozenset({"ai", "cta", "faq", "qa", "roi", "ui", "ux"})


def style_label(name: str) -> str:
    """s_absurd_qa → Absurd QA."""
    raw = str(name or "").removeprefix("s_").replace("_", " ").strip()
    if not raw:
        return str(name or "")
    parts: list[str] = []
    for word in raw.split():
        lower = word.lower()
        if lower in _ACRONYMS:
            parts.append(lower.upper())
        else:
            parts.append(lower[:1].upper() + lower[1:] if lower else word)
    return " ".join(parts)


def discover_styles() -> dict[str, dict[str, Path]]:
    styles: dict[str, dict[str, Path]] = {}
    if not STYLES_DIR.exists():
        return styles

    for entry in STYLES_DIR.iterdir():
        if not entry.is_dir() or not entry.name.startswith("s_"):
            continue
        stem = entry.name.removeprefix("s_")
        yaml_path = entry / f"{stem}.yaml"
        html_path = entry / f"{stem}.html"
        if yaml_path.exists() and html_path.exists():
            styles[entry.name] = {"yaml": yaml_path, "html": html_path}
        else:
            missing = [p.name for p in (yaml_path, html_path) if not p.exists()]
            journal.warning(
                "style_skipped",
                style=entry.name,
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
            hint="Вызовите GET /styles или не указывайте style_name.",
            style=style_name,
            available=sorted(styles)[:40],
            available_count=len(styles),
        )
    return styles[style_name]


def load_style_yaml(yaml_path: Path) -> dict:
    try:
        data = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise internal(
            "STYLE_YAML_READ",
            f"Не удалось прочитать yaml стиля: {yaml_path.name}",
            stage="styles.yaml",
            hint="Проверьте UTF-8 и синтаксис YAML.",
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


def normalize(data: dict) -> dict:
    meta = data.get("meta")
    if isinstance(meta, dict):
        sizes = meta.get("sizes")
        if isinstance(sizes, dict):
            for key, floor in config.SIZE_FLOOR.items():
                try:
                    sizes[key] = max(floor, int(sizes.get(key, floor)))
                except (TypeError, ValueError):
                    sizes[key] = floor

        fonts_in = meta.get("fonts") if isinstance(meta.get("fonts"), dict) else {}
        cleaned_fonts: dict[str, str] = {}
        for role, value in fonts_in.items():
            cleaned_fonts[str(role)] = config.font_family_name(value)
        if "display" in cleaned_fonts and "body" in cleaned_fonts:
            meta["fonts"] = cleaned_fonts
            meta["fontUrls"] = {
                "display": config.google_font_url(cleaned_fonts["display"]),
                "body": config.google_font_url(cleaned_fonts["body"]),
            }

        meta.setdefault("brand", "")
        meta.setdefault("arrow", "→")

    for slide in data.get("slides") or []:
        if not isinstance(slide, dict):
            continue
        mode = str(slide.get("mode") or "").upper()
        slide["mode"] = mode if mode in {"A", "B"} else "B"
        if slide["mode"] == "B":
            slide.pop("imagePrompt", None)
        elif not slide.get("imagePrompt"):
            slide["imagePrompt"] = "editorial photo, neutral composition"
    return data


def validate(data: dict) -> list[str]:
    errors: list[str] = []
    meta = data.get("meta")
    if not isinstance(meta, dict):
        return ["meta отсутствует или не объект"]

    missing = REQUIRED_META - meta.keys()
    if missing:
        errors.append(f"meta: нет полей {sorted(missing)}")

    if not REQUIRED_PALETTE.issubset((meta.get("palette") or {}).keys()):
        errors.append(f"meta.palette: нужны {sorted(REQUIRED_PALETTE)}")
    if not REQUIRED_FONTS.issubset((meta.get("fonts") or {}).keys()):
        errors.append(f"meta.fonts: нужны {sorted(REQUIRED_FONTS)}")
    if not REQUIRED_SIZES.issubset((meta.get("sizes") or {}).keys()):
        errors.append(f"meta.sizes: нужны {sorted(REQUIRED_SIZES)}")

    slides = data.get("slides")
    if not isinstance(slides, list) or not slides:
        errors.append("slides: пустой или не список")
        return errors

    for i, slide in enumerate(slides):
        if not isinstance(slide, dict):
            errors.append(f"slides[{i}]: не объект")
            continue
        miss = REQUIRED_SLIDE - slide.keys()
        if miss:
            errors.append(f"slides[{i}]: нет полей {sorted(miss)}")
            continue
        if slide["mode"] not in ("A", "B"):
            errors.append(f"slides[{i}]: mode должен быть A или B")
            continue
        if slide["mode"] == "B":
            slide.pop("imagePrompt", None)
        elif not slide.get("imagePrompt"):
            errors.append(f"slides[{i}]: mode A требует imagePrompt")
    return errors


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
            hint="Проверьте app/styles: пары *.yaml + *.html.",
        )

    catalog = {}
    for name, paths in styles.items():
        y = load_style_yaml(paths["yaml"])
        catalog[name] = {
            "description": y.get("description", ""),
            "when": y.get("when", {}),
        }

    try:
        data = llm.chat_json(
            system=STYLE_PICK_PROMPT.format(
                styles=json.dumps(catalog, ensure_ascii=False, indent=2),
                topic=topic,
                brand=brand or "-",
                language=language,
                slides_count=slides_count,
            ),
            user=topic,
            temperature=0.2,
            timeout=60,
            title="style-picker",
        )
        picked = data.get("style")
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
    return str(picked)


def _format_questions(questions: list[str] | None) -> str:
    cleaned = [q.strip() for q in (questions or []) if isinstance(q, str) and q.strip()]
    if not cleaned:
        return ""
    lines = "\n".join(f"- {q}" for q in cleaned)
    return f"Правила брифа (обязательно соблюдай):\n{lines}\n\n"


def _style_for_prompt(style: dict) -> dict:
    out = {
        k: v
        for k, v in (style or {}).items()
        if k not in {"palette", "fonts", "fontUrls", "sizes"}
    }
    out["note"] = (
        "palette, fonts, fontUrls и sizes НЕ копируй из yaml — придумай под тему."
    )
    return out


def _uniq(lines: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for line in lines:
        if line and line not in seen:
            seen.add(line)
            out.append(line)
    return out


def generate(
    topic: str,
    style: dict,
    slides_count: int = 6,
    brand: str | None = None,
    language: str = "ru",
    questions: list[str] | None = None,
) -> dict:
    brand_line = f"Бренд/ник: {brand}\n" if brand else "Бренд: не показывать (brand=\"\").\n"
    user_message = (
        f"Тема карусели: {topic}\n"
        f"{brand_line}"
        f"Язык текстов: {language}\n"
        f"Количество слайдов: {slides_count}\n\n"
        f"{_format_questions(questions)}"
        f"Ориентиры по стилю (композиция/роли):\n"
        f"{json.dumps(_style_for_prompt(style), ensure_ascii=False, indent=2)}"
    )
    return llm.chat_json(
        system=PROMPT,
        user=user_message,
        temperature=0.8,
        timeout=120,
        title="editorial-carousel",
    )


def attach_images(data: dict, assets: list[str] | None = None) -> dict:
    """Сначала пользовательские assets, затем Are.na для оставшихся mode A."""
    pending = [
        a.strip()
        for a in (assets or [])
        if isinstance(a, str) and a.strip()
    ][:8]
    asset_i = 0
    need_arena = False

    for slide in data.get("slides") or []:
        if slide.get("mode") != "A":
            continue
        if asset_i < len(pending):
            slide["imageUrl"] = pending[asset_i]
            asset_i += 1
            continue
        need_arena = True

    if not need_arena:
        return data

    token = config.require_env("ARENA_TOKEN")
    for slide in data.get("slides") or []:
        if slide.get("mode") != "A":
            continue
        if slide.get("imageUrl"):
            continue
        urls = search_arena_for_images(
            topic=slide.get("imagePrompt", ""),
            count=1,
            bearer_token=token,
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
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in style_name)
    run_dir = (out_root or OUT_DIR) / f"{safe}_{stamp}"
    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir


def analyze_topic(
    topic: str,
    language: str = "ru",
    answers: list[str] | None = None,
) -> dict:
    if not topic or not str(topic).strip():
        raise bad_request(
            "TOPIC_EMPTY",
            "topic не задан.",
            stage="analyze.validate",
            hint="Передайте непустой topic.",
        )
    return brief_mod.analyze(topic.strip(), language=language, answers=answers)


def _resolve_brief(
    *,
    slides_count: int,
    brand: str | None,
    answers: list[str] | None,
) -> tuple[dict[str, Any], int, str | None]:
    raw = brief_mod.build_brief(answers)
    if brand:
        raw["show_brand"] = True
        raw["brand"] = brand
    if answers:
        brief = brief_mod.finalize_brief(raw)
        slides = int(brief["slides_count"])
    else:
        raw["slides_count"] = slides_count
        brief = brief_mod.finalize_brief(raw)
        slides = slides_count

    brand_final = brief.get("brand") if brief.get("show_brand") else None
    if brand:
        brand_final = brand
    return brief, slides, brand_final


def _clean_brand_handle(brand: str | None) -> str | None:
    """Отсекает dump brand kit (colors/fonts) — оставляем короткий handle."""
    if not brand or not str(brand).strip():
        return None
    raw = str(brand).strip()
    low = raw.casefold()
    if "colors " in low or "fonts " in low or " — " in raw:
        # Берём только имя до первого длинного разделителя.
        head = raw.split(" — ")[0].strip()
        if head and "colors" not in head.casefold():
            return head[:80]
        return None
    return raw[:80]


def run(
    topic: str,
    style_name: str | None = None,
    slides_count: int = 6,
    brand: str | None = None,
    language: str = "ru",
    questions: list[str] | None = None,
    answers: list[str] | None = None,
    assets: list[str] | None = None,
    out_root: Path | None = None,
) -> dict:
    if not topic or not topic.strip():
        raise bad_request(
            "TOPIC_EMPTY",
            "topic не задан.",
            stage="generate.validate",
            hint="Передайте непустой topic в теле запроса.",
        )

    brand_clean = _clean_brand_handle(brand)
    brief, slides_count, brand_final = _resolve_brief(
        slides_count=slides_count,
        brand=brand_clean,
        answers=answers,
    )
    brand_final = _clean_brand_handle(brand_final)
    merged_q = _uniq(list(questions or []) + brief_mod.brief_to_questions(brief))

    styles = discover_styles()
    if not styles:
        raise not_found(
            "STYLES_EMPTY",
            "Нет доступных стилей в styles/.",
            stage="generate.styles",
            hint="В каждой папке s_<name> должны быть <name>.yaml и <name>.html.",
        )

    if style_name is None:
        style_name = pick_style(topic, styles, brand_final, language, slides_count)
        journal.info("style_auto_picked", stage="generate.styles", style=style_name)

    style = load_style_yaml(resolve_style(style_name)["yaml"])

    journal.info(
        "generate_start",
        stage="generate.llm",
        style=style_name,
        slides=slides_count,
        language=language,
        brand=brand_final or "-",
        assets=len(assets or []),
    )

    data = generate(
        topic.strip(),
        style,
        slides_count=slides_count,
        brand=brand_final,
        language=language,
        questions=merged_q,
    )
    data = normalize(data)
    data.setdefault("meta", {})
    if isinstance(data["meta"], dict):
        data["meta"] = brief_mod.apply_brief_to_meta(data["meta"], brief)
        if brand_final:
            data["meta"]["brand"] = brand_final
        # повторная нормализация шрифтов после brief
        data = normalize(data)

    errors = validate(data)
    if errors:
        raise bad_request(
            "CONTENT_VALIDATION",
            "Модель вернула карусель, которая не проходит схему.",
            stage="generate.validate",
            hint="Повторите генерацию или упростыте topic/questions.",
            issues=errors,
        )

    data = attach_images(data, assets=assets)
    data["meta"]["style"] = style_name
    data["meta"]["language"] = language
    data["meta"]["brief"] = brief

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
        "brand": data["meta"].get("brand") or None,
        "language": language,
        "content": data,
        "out_dir": str(run_dir),
        "fabric": fabric_doc,
        "fabric_path": str(fabric_path),
        "brief": brief,
    }

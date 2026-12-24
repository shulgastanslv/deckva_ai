"""Генерация каруселей по шаблону стиля."""
from __future__ import annotations

import colorsys
import json
import logging
import random
import re
import socket
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import requests
from fastapi import HTTPException

import analyze as analyze_mod
import brief as brief_mod
import config
import formats as formats_mod
import guard
import humanize
import intent
import language as language_mod
import llm
import logos
import mockups
import params as params_mod
import template as template_mod
import vision
from fabric import build_fabric_doc
from orchestrator import orchestrate
from search import build_arena_queries, normalize_photo_kind, search_arena_for_images

STYLES_DIR = config.STYLES_DIR
PROMPTS_DIR = config.PROMPTS_DIR
OUT_DIR = config.OUT_DIR
_LOG = logging.getLogger(__name__)

_CSS_VAR = re.compile(r"--([a-z0-9-]+)\s*:\s*([^;}{]+)", re.I)
_FONT_NAME = re.compile(r'"([^"]+)"|\'([^\']+)\'')
_SIZE_NUM = re.compile(r"(\d+)")
_FAKE_HOSTS = {
    "example.com", "example.org", "example.net", "localhost", "127.0.0.1",
    "domain.com", "yoursite.com", "site.com", "website.com", "placeholder.com",
}
LINK_STYLES = frozenset({"s_resources", "s_dev_tools"})
_MOCKUP_PALETTES = (
    {"bg": "#F6F1E7", "text": "#1C1915", "secondary": "#6D6458", "accent": "#C4531A", "surface": "#E7DFD0"},
    {"bg": "#10141A", "text": "#F3F6F8", "secondary": "#9AA6B2", "accent": "#B6F25C", "surface": "#1B232C"},
    {"bg": "#F4F6F8", "text": "#121417", "secondary": "#5C6570", "accent": "#1F6FEB", "surface": "#E4E9EE"},
    {"bg": "#F3EEE6", "text": "#241C14", "secondary": "#746455", "accent": "#0F7B6C", "surface": "#E4D9C8"},
    {"bg": "#141820", "text": "#F4F1EA", "secondary": "#A39B8E", "accent": "#F0A35E", "surface": "#1E2530"},
    {"bg": "#EEF3F0", "text": "#14201A", "secondary": "#5B6B62", "accent": "#C2413A", "surface": "#DCE6E0"},
    {"bg": "#1A1224", "text": "#F6F0FA", "secondary": "#B5A8C4", "accent": "#D4A5FF", "surface": "#271C34"},
    {"bg": "#F8F1F3", "text": "#2A141C", "secondary": "#7A5A64", "accent": "#C2185B", "surface": "#EBDDE2"},
    {"bg": "#0E1A24", "text": "#EAF4FA", "secondary": "#8EABC0", "accent": "#4CC9F0", "surface": "#173040"},
    {"bg": "#F3F0E8", "text": "#1B2430", "secondary": "#667085", "accent": "#3D5AFE", "surface": "#E4E0D4"},
    {"bg": "#1C140E", "text": "#F7F0E6", "secondary": "#C0B09A", "accent": "#E8B86D", "surface": "#2A2018"},
    {"bg": "#F2F7F4", "text": "#102018", "secondary": "#4F6B5C", "accent": "#1B7A4E", "surface": "#DCE8E1"},
)
_DEV_TOOLS_PALETTES = (
    {"bg": "#071018", "text": "#E7F6FF", "secondary": "#7FA0B5", "accent": "#3EE0C5", "surface": "#10202C"},
    {"bg": "#F4F7FB", "text": "#102033", "secondary": "#5B6E82", "accent": "#0B6E4F", "surface": "#E3EAF2"},
    {"bg": "#140E1C", "text": "#F6EEFF", "secondary": "#B39BC8", "accent": "#FF7A59", "surface": "#22182C"},
    {"bg": "#F7F3EA", "text": "#1C1812", "secondary": "#6F6558", "accent": "#C2410C", "surface": "#EBE3D4"},
    {"bg": "#0C1424", "text": "#EAF0FF", "secondary": "#8EA0C4", "accent": "#7C9CFF", "surface": "#162033"},
    {"bg": "#F3F8F4", "text": "#122018", "secondary": "#587064", "accent": "#1D4ED8", "surface": "#E1EBE4"},
    {"bg": "#1A120C", "text": "#FFF4E8", "secondary": "#C4A88A", "accent": "#F5C451", "surface": "#2A1E14"},
    {"bg": "#F8F4F8", "text": "#241828", "secondary": "#746478", "accent": "#BE185D", "surface": "#EBE1EA"},
    {"bg": "#101418", "text": "#F2F5F7", "secondary": "#93A0AA", "accent": "#F97316", "surface": "#1B2228"},
    {"bg": "#EEF6F8", "text": "#102226", "secondary": "#547078", "accent": "#0F766E", "surface": "#DCE8EB"},
)


def _read(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8").strip()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Не удалось прочитать {path.name}.") from exc
    if not text:
        raise HTTPException(status_code=400, detail=f"Пустой файл: {path.name}")
    return text


def _fill(template: str, **values: object) -> str:
    text = template
    for key, value in values.items():
        text = text.replace("{" + key + "}", str(value))
    return text


def style_label(name: str) -> str:
    raw = str(name or "")
    for prefix in ("s_", "g_"):
        if raw.startswith(prefix):
            raw = raw.removeprefix(prefix)
            break
    return raw.replace("_", " ").strip().title()


def discover_styles() -> dict[str, dict[str, Any]]:
    styles: dict[str, dict[str, Any]] = {}
    catalog_path = STYLES_DIR / "catalog.json"
    if catalog_path.exists():
        try:
            catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail="Не удалось прочитать catalog.json.") from exc
        if isinstance(catalog, dict):
            for name, item in catalog.items():
                if str(name).startswith("s_") and isinstance(item, dict) and item.get("md") and item.get("css") and item.get("sample"):
                    styles[str(name)] = item
    generated = template_mod.ensure_dir()
    for entry in generated.iterdir():
        if not entry.is_dir() or not entry.name.startswith("g_"):
            continue
        paths = template_mod.style_paths(entry.name)
        if paths:
            styles[entry.name] = {
                "html": paths["html"].read_text(encoding="utf-8"),
                "css": paths["css"].read_text(encoding="utf-8"),
                "js": paths["js"].read_text(encoding="utf-8"),
                "md": _read(paths["md"]),
                "sample": load_style_sample(paths["sample"]),
            }
    return styles


def resolve_style(style_name: str) -> dict[str, Any]:
    styles = discover_styles()
    if style_name not in styles:
        raise HTTPException(status_code=404, detail=f"Стиль '{style_name}' не найден.")
    return styles[style_name]


def load_style_rules(md_path: Path | str) -> str:
    if isinstance(md_path, Path):
        return _read(md_path)
    text = str(md_path or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Пустые правила стиля.")
    return text


def style_description(rules: str) -> str:
    lines = [line.strip() for line in rules.splitlines() if line.strip()]
    for line in lines[1:]:
        if not line.endswith(":"):
            return line
    return lines[0] if lines else ""


def _css_color(value: str) -> str:
    raw = value.strip()
    if raw.startswith("#") and len(raw) == 4:
        return ("#" + "".join(ch * 2 for ch in raw[1:])).upper()
    if raw.startswith("#") and len(raw) == 7:
        return raw.upper()
    return raw


def _css_font(value: str, fallback: str = "Inter") -> str:
    match = _FONT_NAME.search(value or "")
    name = next((part for part in match.groups() if part), fallback) if match else fallback
    return config.font_family_name(name)


def _css_size(value: str, fallback: int) -> int:
    match = _SIZE_NUM.search(value or "")
    return int(match.group(1)) if match else fallback


def load_style_visual(css_path: Path | str) -> dict[str, Any]:
    css = _read(css_path) if isinstance(css_path, Path) else str(css_path or "").strip()
    if not css:
        raise HTTPException(status_code=400, detail="Пустой CSS стиля.")
    # A story-only size override must not become the default for every Fabric canvas.
    defaults = "\n".join(re.findall(r":root\s*\{([^{}]*)\}", css))
    variables = {name.lower(): value.strip() for name, value in _CSS_VAR.findall(defaults or css)}
    display = _css_font(variables.get("font-display", "Inter"))
    body = _css_font(variables.get("font-body", display), display)
    return {
        "palette": {
            "bg": _css_color(variables.get("bg", "#F7F5F0")),
            "text": _css_color(variables.get("text", "#171717")),
            "secondary": _css_color(variables.get("secondary", "#77736D")),
            "accent": _css_color(variables.get("accent", "#D95D39")),
            "surface": _css_color(variables.get("surface", "#EAE6DE")),
        },
        "fonts": {"display": display, "body": body},
        "sizes": {
            "heading": _css_size(variables.get("size-heading", ""), config.SIZE_FLOOR["heading"]),
            "about": _css_size(variables.get("size-about", ""), config.SIZE_FLOOR["about"]),
            "meta": _css_size(variables.get("size-meta", ""), config.SIZE_FLOOR["meta"]),
            "arrow": _css_size(variables.get("size-arrow", ""), config.SIZE_FLOOR["arrow"]),
        },
        "fontUrls": {
            "display": config.google_font_url(display),
            "body": config.google_font_url(body),
        },
    }


def load_style_sample(path: Path | dict[str, Any]) -> dict[str, Any]:
    if isinstance(path, dict):
        data = path
    else:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=f"Не удалось прочитать {path.name}.") from exc
    if not isinstance(data, dict) or not isinstance(data.get("slides"), list) or not data["slides"]:
        name = path.name if isinstance(path, Path) else "sample"
        raise HTTPException(status_code=400, detail=f"Пустой шаблон слайдов: {name}")
    return data


def sample_for_prompt(sample: dict[str, Any]) -> str:
    slides = []
    for raw in sample.get("slides") or []:
        if isinstance(raw, dict):
            slides.append({key: value for key, value in raw.items() if key not in {"imageUrl", "imageUrls"}})
    return json.dumps(slides, ensure_ascii=False, indent=2)


def _as_list(value: object) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        return [line.strip() for line in value.splitlines() if line.strip()]
    return []


def _use_text_slide(slide: dict) -> None:
    slide["mode"] = "B"
    for key in ("imagePrompt", "photoKind", "arenaQueries", "imageUrl", "imageUrls", "assetBg"):
        slide.pop(key, None)


def clean_url(value: object) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    if re.match(r"^https?://", raw, re.I) is None:
        raw = "https://" + raw.lstrip("/")
    parsed = urlsplit(raw)
    host = (parsed.hostname or "").strip(".").lower()
    if parsed.scheme not in {"http", "https"} or not host or "." not in host:
        return ""
    if host in _FAKE_HOSTS or host.endswith(".example") or host.endswith(".invalid"):
        return ""
    path = parsed.path or ""
    query = f"?{parsed.query}" if parsed.query else ""
    return f"https://{host}{path}{query}".rstrip("/")


def url_host(value: object) -> str:
    cleaned = clean_url(value)
    if not cleaned:
        return ""
    host = urlsplit(cleaned).hostname or ""
    return host.removeprefix("www.")


def url_reachable(url: str) -> bool:
    host = urlsplit(url).hostname or ""
    if not host:
        return False
    try:
        socket.getaddrinfo(host, 443)
    except OSError:
        return False
    try:
        response = requests.get(
            url,
            timeout=(3, 6),
            allow_redirects=True,
            stream=True,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
                )
            },
        )
        code = response.status_code
        response.close()
    except requests.RequestException:
        return False
    return code < 400 or code in {401, 403, 405, 429}


def shuffle_mockup_palette(visual: dict[str, Any], style_name: str, *, locked: bool) -> dict[str, Any]:
    if locked or style_name not in mockups.CARD_STYLES:
        return visual
    palettes = _DEV_TOOLS_PALETTES if style_name == "s_dev_tools" else _MOCKUP_PALETTES
    return {**visual, "palette": dict(random.choice(palettes))}


def _slide_link(slide: dict) -> str:
    for key in ("url", "link", "href", "website"):
        cleaned = clean_url(slide.get(key))
        if cleaned:
            return cleaned
    return ""


def _host_queries(url: str) -> list[str]:
    host = url_host(url)
    if not host:
        return []
    return [f"{host} website", f"{host} interface"]


def _ensure_screenshot_slide(slide: dict) -> None:
    slide["mode"] = "A"
    heading = str(slide.get("heading") or "resource").strip() or "resource"
    host = url_host(slide.get("url") or "")
    prompt = str(slide.get("imagePrompt") or "").strip()
    if not prompt:
        subject = host or heading
        slide["imagePrompt"] = f"{subject} website interface screenshot on a clean screen"
    slide["photoKind"] = "it"
    slide["arenaQueries"] = build_arena_queries(
        heading,
        photo_kind="it",
        image_prompt=str(slide.get("imagePrompt") or ""),
        queries=[*_host_queries(slide.get("url") or ""), *_as_list(slide.get("arenaQueries"))],
    )


def _ensure_logo_slide(slide: dict) -> None:
    slide["mode"] = "A"
    heading = str(slide.get("heading") or "tool").strip() or "tool"
    host = url_host(slide.get("url") or "")
    prompt = str(slide.get("imagePrompt") or "").strip()
    if not prompt:
        subject = host or heading
        slide["imagePrompt"] = f"{subject} official product logo"
    slide["photoKind"] = "it"
    slide["arenaQueries"] = build_arena_queries(
        heading,
        photo_kind="it",
        image_prompt=str(slide.get("imagePrompt") or ""),
        queries=[f"{heading} logo", f"{host} logo" if host else "", *_as_list(slide.get("arenaQueries"))],
    )


def _product_url(slides: list[dict]) -> str:
    for slide in slides:
        link = _slide_link(slide)
        if link:
            return link
    return ""


def _assign_phone_or_laptop(style: str, slide: dict, index: int) -> None:
    slide["device"] = mockups.phone_or_laptop(style, slide.get("device"), index)


def normalize(
    data: dict,
    *,
    visual: dict[str, Any],
    sample: dict[str, Any],
    brand: str | None,
    language: str,
    show_arrow: bool,
    style_name: str | None = None,
) -> dict:
    meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
    data["meta"] = meta
    sample_meta = sample.get("meta") if isinstance(sample.get("meta"), dict) else {}
    style = style_name or str(meta.get("style") or "")

    meta.update(visual)
    meta["language"] = language
    meta.setdefault("title", sample_meta.get("title") or "")
    meta.setdefault("category", sample_meta.get("category") or "")
    meta.setdefault("theme", sample_meta.get("theme") or "")
    meta["brand"] = brand or ""
    meta["showBrand"] = bool(brand)
    arrow = str(sample_meta.get("arrow") or "")
    meta["showArrow"] = bool(show_arrow and arrow)
    meta["arrow"] = arrow if meta["showArrow"] else ""

    slides = [slide for slide in (data.get("slides") or []) if isinstance(slide, dict)]
    data["slides"] = slides
    for slide in slides:
        # Generated suggestions cannot bypass photo selection. User assets are attached separately.
        for key in ("imageUrl", "imageUrls", "assetBg"):
            slide.pop(key, None)
        mode = str(slide.get("mode") or "").upper()
        slide["mode"] = mode if mode in {"A", "B"} else "B"
        slide["heading"] = str(slide.get("heading") or "").strip()
        slide["about"] = str(slide.get("about") or "").strip()
        device = str(slide.get("device") or "").strip().lower()
        if device in {"phone", "laptop", "tablet", "desktop"}:
            slide["device"] = device
        else:
            slide.pop("device", None)
        link = _slide_link(slide)
        for key in ("link", "href", "website"):
            slide.pop(key, None)
        if link:
            slide["url"] = link
        else:
            slide.pop("url", None)
        if slide["mode"] == "B" or not str(slide.get("imagePrompt") or "").strip():
            _use_text_slide(slide)
            continue
        kind = normalize_photo_kind(slide.get("photoKind"))
        slide["photoKind"] = kind
        slide["arenaQueries"] = build_arena_queries(
            slide["heading"],
            photo_kind=kind,
            image_prompt=str(slide.get("imagePrompt") or ""),
            queries=[*_host_queries(slide.get("url") or ""), *_as_list(slide.get("arenaQueries"))],
        )
    if style == "s_screenshots" and slides:
        product = _product_url(slides)
        last = len(slides) - 1
        for index, slide in enumerate(slides):
            if product and not slide.get("url"):
                slide["url"] = product
            _ensure_screenshot_slide(slide)
            _assign_phone_or_laptop(style, slide, index)
            if index in {0, last}:
                slide.pop("url", None)
    elif style in mockups.CARD_STYLES and slides:
        first = slides[0]
        first.pop("url", None)
        _use_text_slide(first)
        if len(slides) > 1:
            last = slides[-1]
            last.pop("url", None)
            _use_text_slide(last)
        for index, slide in enumerate(slides[1:-1], 1):
            if style in mockups.LOGO_STYLES:
                _ensure_logo_slide(slide)
            else:
                _ensure_screenshot_slide(slide)
                _assign_phone_or_laptop(style, slide, index)
    return data


def validate(data: dict, slides_count: int, style_name: str | None = None) -> list[str]:
    errors: list[str] = []
    slides = data.get("slides")
    if not isinstance(slides, list) or not slides:
        return ["slides: пустой или не список"]
    if len(slides) != slides_count:
        errors.append(f"slides: нужно {slides_count}, модель вернула {len(slides)}")
    style = style_name or str((data.get("meta") or {}).get("style") or "")
    last = len(slides) - 1
    for i, slide in enumerate(slides):
        if not isinstance(slide, dict):
            errors.append(f"slides[{i}]: не объект")
            continue
        if not str(slide.get("heading") or "").strip():
            errors.append(f"slides[{i}]: пустой heading")
        if slide.get("mode") == "A" and not str(slide.get("imagePrompt") or "").strip():
            errors.append(f"slides[{i}]: mode A требует imagePrompt")
        if style == "s_screenshots" and slide.get("mode") != "A":
            errors.append(f"slides[{i}]: слайд скриншота должен быть mode A с мокапом")
        if style in {"s_resources", "s_dev_tools"} and 0 < i < last and slide.get("mode") != "A":
            kind = "логотипом" if style == "s_dev_tools" else "скрином"
            errors.append(f"slides[{i}]: слайд ресурса должен быть mode A с {kind}")
        url = str(slide.get("url") or "").strip()
        if style in mockups.CARD_STYLES and i in {0, last} and url:
            errors.append(f"slides[{i}]: на первом и последнем слайде не должно быть url")
        if style in LINK_STYLES and 0 < i < last and not clean_url(url):
            errors.append(f"slides[{i}]: нужен реальный https:// адрес существующего сайта")
        elif url and not clean_url(url):
            errors.append(f"slides[{i}]: некорректный url")
    return errors


def unreachable_urls(data: dict) -> list[str]:
    slides = [slide for slide in (data.get("slides") or []) if isinstance(slide, dict)]
    urls = list(dict.fromkeys(str(slide.get("url") or "").strip() for slide in slides if slide.get("url")))
    if not urls:
        return []
    with ThreadPoolExecutor(max_workers=min(6, len(urls))) as pool:
        reachable = list(pool.map(url_reachable, urls))
    bad = [url for url, ok in zip(urls, reachable) if not ok]
    return [f"url не открывается: {url}" for url in bad]


def pick_style(
    topic: str,
    styles: dict[str, dict[str, Path]],
    brand: str | None = None,
    language: str = "ru",
    slides_count: int = 6,
) -> str:
    if not styles:
        raise HTTPException(status_code=404, detail="Нет доступных стилей для авто-выбора.")

    cards = [f"{name}\n{load_style_rules(paths['md'])}" for name, paths in sorted(styles.items())]
    system = _fill(
        _read(PROMPTS_DIR / "pick_style.txt"),
        styles="\n\n".join(cards),
        topic=topic,
        brand=brand or "-",
        language=language,
        slides_count=slides_count,
    )
    for _ in range(2):
        picked = llm.chat_json(
            system=system,
            user=topic,
            temperature=0.2,
            timeout=60,
            title="style-picker",
        ).get("style")
        if picked in styles:
            return str(picked)
    raise HTTPException(status_code=502, detail="Модель выбрала неизвестный стиль.")


def _format_questions(questions: list[str] | None) -> str:
    cleaned = [q.strip() for q in (questions or []) if isinstance(q, str) and q.strip()]
    if not cleaned:
        return ""
    return "Уточнения пользователя:\n" + "\n".join(f"- {q}" for q in cleaned) + "\n\n"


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
    *,
    style_name: str,
    rules: str,
    sample: dict[str, Any],
    slides_count: int,
    brand: str | None,
    language: str,
    questions: list[str] | None,
    show_arrow: bool,
    retry_errors: list[str] | None = None,
    freeform: bool = False,
) -> dict:
    user = _fill(
        _read(PROMPTS_DIR / "generate_user.txt"),
        topic=topic,
        brand=brand or "не показывать",
        show_brand="да" if brand else "нет",
        show_arrow="да" if show_arrow else "нет",
        language=language,
        slides_count=slides_count,
        questions=_format_questions(questions),
        style_name=style_name,
        rules=rules,
        sample=sample_for_prompt(sample),
    )
    if retry_errors:
        user += "\n\nПредыдущий ответ не прошёл проверку:\n- " + "\n- ".join(retry_errors)
        if any("url не открывается" in err or "реальный https://" in err for err in retry_errors):
            user += (
                "\nЗамени каждый ресурс с битым или выдуманным адресом на другой существующий сайт "
                "с рабочим https:// доменом. Не повторяй мёртвые url и не сочиняй новые домены."
            )
        if any("mode A" in err for err in retry_errors):
            user += (
                "\nСлайды с мокапом или логотипом должны быть mode A: imagePrompt, photoKind и arenaQueries обязательны."
            )
    system_name = "carousel.txt" if freeform else "generate.txt"
    return llm.chat_json(
        system=_read(PROMPTS_DIR / system_name),
        user=user,
        temperature=0.45,
        timeout=120,
        title="editorial-carousel",
    )


def attach_images(
    data: dict,
    assets: list[str] | None = None,
    *,
    analysis: dict | None = None,
) -> dict:
    pending = [a.strip() for a in (assets or []) if isinstance(a, str) and a.strip()][:8]
    slides = [slide for slide in (data.get("slides") or []) if isinstance(slide, dict)]
    vision = analysis if isinstance(analysis, dict) else {}
    if pending:
        meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
        targets = slides
        if meta.get("style") in {"s_resources", "s_dev_tools"} and len(slides) > 2:
            targets = slides[1:-1]
        for index, slide in enumerate(targets):
            if index >= len(pending):
                break
            slide["mode"] = "A"
            slide["imageUrl"] = pending[index]
            slide["assetBg"] = True
        leftover = [slide for slide in targets if not slide.get("imageUrl")]
        for slide in leftover:
            slide["mode"] = "A"
        if leftover:
            _fill_similar(data, leftover, vision)
        return data

    missing = [(i, s) for i, s in enumerate(slides, 1) if s.get("mode") == "A" and not s.get("imageUrl")]
    if not missing:
        return data

    meta = data.get("meta") or {}
    if meta.get("style") in mockups.LOGO_STYLES:
        for index, slide in missing:
            ink = str((meta.get("palette") or {}).get("text") or "")
            logo = logos.fetch_logo(str(slide.get("url") or ""), color=ink)
            if logo:
                slide["imageUrl"] = logo
                continue
            _LOG.warning("Слайд %d без логотипа: %s.", index, slide.get("url") or "нет url")
            _use_text_slide(slide)
        return data

    token = config.optional_env("ARENA_TOKEN")
    if not token:
        _LOG.warning("ARENA_TOKEN не задан: слайдов без фото — %d.", len(missing))
        for _, slide in missing:
            _use_text_slide(slide)
        return data

    grid = meta.get("style") == "s_checklist"
    allow_ui = meta.get("style") in {"s_screenshots", "s_resources"}
    used = {s["imageUrl"] for s in slides if s.get("imageUrl")}
    extra_queries = [q for q in (vision.get("photo_queries") or []) if isinstance(q, str)]
    vision_kind = vision.get("photo_kind")
    reference_images = [img for img in (vision.get("encoded") or []) if isinstance(img, str)]
    for index, slide in missing:
        queries = list(slide.get("arenaQueries") or [])
        queries.extend(extra_queries)
        try:
            urls = search_arena_for_images(
                topic=str(meta.get("title") or slide.get("heading") or ""),
                count=4 if grid else 1,
                bearer_token=token,
                queries=queries,
                photo_kind=slide.get("photoKind") or vision_kind,
                heading=str(slide.get("heading") or ""),
                image_prompt=str(slide.get("imagePrompt") or ""),
                exclude_urls=used,
                allow_ui=allow_ui,
                reference_images=reference_images or None,
            )
        except Exception as exc:
            # Photo selection is optional; text generation and export errors still propagate.
            _LOG.warning("Слайд %d без фото: ошибка подбора (%s, статус %s).",
                         index, type(exc).__name__, getattr(exc, "status_code", "—"))
            urls = []
        if not urls:
            _use_text_slide(slide)
            continue
        slide["imageUrl"] = urls[0]
        if grid:
            slide["imageUrls"] = urls[1:]
        used.update(urls)
    if meta.get("style") == "s_screenshots":
        found = [str(slide.get("imageUrl")) for slide in slides if slide.get("imageUrl")]
        if found:
            for slide in slides:
                if slide.get("mode") == "A" and not slide.get("imageUrl"):
                    slide["mode"] = "A"
                    slide["imageUrl"] = found[0]
    return data


def _fill_similar(data: dict, slides: list[dict], analysis: dict) -> None:
    token = config.optional_env("ARENA_TOKEN")
    if not token:
        for slide in slides:
            _use_text_slide(slide)
        return
    meta = data.get("meta") or {}
    used = {s["imageUrl"] for s in (data.get("slides") or []) if isinstance(s, dict) and s.get("imageUrl")}
    extra_queries = [q for q in (analysis.get("photo_queries") or []) if isinstance(q, str)]
    reference_images = [img for img in (analysis.get("encoded") or []) if isinstance(img, str)]
    for slide in slides:
        queries = list(slide.get("arenaQueries") or [])
        queries.extend(extra_queries)
        try:
            urls = search_arena_for_images(
                topic=str(meta.get("title") or slide.get("heading") or ""),
                count=1,
                bearer_token=token,
                queries=queries,
                photo_kind=slide.get("photoKind") or analysis.get("photo_kind"),
                heading=str(slide.get("heading") or ""),
                image_prompt=str(slide.get("imagePrompt") or ""),
                exclude_urls=used,
                reference_images=reference_images or None,
            )
        except Exception as exc:
            _LOG.warning("Похожее фото не найдено: %s", type(exc).__name__)
            urls = []
        if not urls:
            _use_text_slide(slide)
            continue
        slide["mode"] = "A"
        slide["imageUrl"] = urls[0]
        used.update(urls)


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
    style_name: str | None = None,
) -> dict:
    if not topic or not str(topic).strip():
        raise HTTPException(status_code=400, detail="topic не задан.")
    style_rules = load_style_rules(resolve_style(style_name)["md"]) if style_name else None
    resolved = language_mod.resolve_language(
        " ".join([topic.strip(), *(answers or [])]),
        language,
    )
    return analyze_mod.analyze(
        topic.strip(),
        language=resolved,
        answers=answers,
        style_rules=style_rules,
    )


def _clean_brand_handle(brand: str | None) -> str | None:
    if not brand or not str(brand).strip():
        return None
    raw = str(brand).strip()
    low = raw.casefold()
    if "colors " in low or "fonts " in low or " — " in raw:
        head = raw.split(" — ")[0].strip()
        if head and "colors" not in head.casefold():
            return head[:80]
        return None
    return raw[:80]


_NAMED_COLORS = {
    "red": "#C2413A",
    "красн": "#C2413A",
    "blue": "#2457C5",
    "син": "#2457C5",
    "green": "#1F7A4D",
    "зелен": "#1F7A4D",
    "black": "#141414",
    "черн": "#141414",
    "white": "#F7F5F0",
    "бел": "#F7F5F0",
    "beige": "#E7D7C1",
    "беж": "#E7D7C1",
    "orange": "#D9652B",
    "оранж": "#D9652B",
}


def _hex_rgb(value: str) -> tuple[int, int, int]:
    raw = value.strip().lstrip("#")
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    return int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)


def _rgb_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def _shift_color(value: str, *, hue: float = 0, light: float = 0) -> str:
    try:
        r, g, b = _hex_rgb(value)
    except (ValueError, IndexError):
        return value
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    h = (h + hue) % 1
    l = min(0.94, max(0.06, l + light))
    nr, ng, nb = colorsys.hls_to_rgb(h, l, s)
    return _rgb_hex((round(nr * 255), round(ng * 255), round(nb * 255)))


def _clean_questions(questions: list[str] | None) -> list[str]:
    cleaned: list[str] = []
    for raw in questions or []:
        line = raw.strip() if isinstance(raw, str) else ""
        if not line or line.lower().startswith("selected_object"):
            continue
        cleaned.append(line)
    return cleaned


def selection_rules(selection: str | None) -> list[str]:
    text = (selection or "").strip()
    if not text:
        return []
    return [
        text[:2000],
        "Change only what the selection lists. Keep every other object, slide, and unselected copy unchanged.",
    ]


def selection_skips_photos(selection: str | None, answers: list[str] | None = None) -> bool:
    """Object copy edits reuse the current photos. Search again only for a photo or image request."""
    text = (selection or "")
    if "scope=objects" not in text:
        return False
    blob = " ".join([text, *(answers or [])]).casefold()
    return not any(
        token in blob
        for token in (
            "role=image",
            "role=photo",
            "role=bg",
            "фото",
            "картин",
            "image",
            "photo",
            "background",
            "фон",
        )
    )


def apply_revisions(
    visual: dict[str, Any],
    answers: list[str],
    selection: str | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """Apply chat follow-ups to the palette. Each revise nonce changes the colors again."""
    notes = []
    nonce = ""
    for raw in answers:
        low = raw.strip()
        if low.lower().startswith("refine="):
            notes.append(low.split("=", 1)[1].strip())
        elif low.lower().startswith("revise="):
            nonce = low.split("=", 1)[1].strip()
    if not notes:
        return visual, []
    instruction = " ".join(notes).strip()
    low = instruction.casefold()
    object_scope = "scope=objects" in (selection or "")
    palette = dict(visual.get("palette") or {})
    step = (sum(ord(ch) for ch in nonce) % 5) + 1
    named = next((hex_color for key, hex_color in _NAMED_COLORS.items() if key in low), None)
    lighter = any(word in low for word in ("светл", "lighter", "light", "святл"))
    darker = any(word in low for word in ("темн", "darker", "dark", "цямн"))
    recolor = named or any(word in low for word in ("цвет", "color", "colour", "колер", "палитр"))
    palette_request = bool(
        named
        or recolor
        or any(word in low for word in ("фон", "background", "палитр", "palette"))
    )
    if not object_scope or palette_request:
        if named:
            palette["accent"] = named
            palette["bg"] = _shift_color(named, light=0.42)
            palette["surface"] = _shift_color(named, light=0.28)
        elif recolor:
            palette["accent"] = _shift_color(str(palette.get("accent") or "#D9652B"), hue=0.11 * step)
            palette["bg"] = _shift_color(str(palette.get("bg") or "#F7F5F0"), hue=0.04 * step, light=0.02 * step)
        if lighter:
            palette["bg"] = _shift_color(str(palette.get("bg") or "#F7F5F0"), light=0.06 * step)
            palette["surface"] = _shift_color(str(palette.get("surface") or "#EFEBE3"), light=0.05 * step)
            palette["text"] = _shift_color(str(palette.get("text") or "#171717"), light=-0.02)
            palette["accent"] = _shift_color(str(palette.get("accent") or "#D9652B"), hue=0.07 * step, light=0.03)
        if darker:
            palette["bg"] = _shift_color(str(palette.get("bg") or "#F7F5F0"), light=-0.08 * step)
            palette["text"] = _shift_color(str(palette.get("text") or "#F7F5F0"), light=0.04)
    next_visual = {**visual, "palette": palette}
    target = "selected objects" if object_scope else "carousel"
    rules = [f"Revision: {instruction}. Change the {target} to match this request."]
    if palette and (not object_scope or palette_request):
        rules.append(
            "Use this palette: "
            + ", ".join(f"{key} {palette[key]}" for key in ("bg", "text", "secondary", "accent", "surface") if palette.get(key))
        )
    return next_visual, rules


def run(
    topic: str,
    style_name: str | None = None,
    slides_count: int = 6,
    brand: str | None = None,
    language: str = "ru",
    questions: list[str] | None = None,
    answers: list[str] | None = None,
    assets: list[str] | None = None,
    references: list[str] | None = None,
    out_root: Path | None = None,
    show_arrow: bool = True,
    selection: str | None = None,
    imperfect: bool = False,
    canvas_format: str | None = None,
) -> dict:
    if not topic or not topic.strip():
        raise HTTPException(status_code=400, detail="topic не задан.")

    answers_clean = [a.strip() for a in (answers or []) if isinstance(a, str) and a.strip()]
    language = language_mod.resolve_language(" ".join([topic, *answers_clean]), language)
    guard.enforce(topic, language=language)
    extracted = params_mod.extract(topic)
    locked_brief = brief_mod.lock(topic, slides_count=slides_count)
    user_copy = [
        {"heading": item.get("heading") or "", "about": item.get("about") or ""}
        for item in locked_brief.get("slides") or []
    ] or intent.parse_user_copy(topic)
    from_answers_count = locked_brief.get("slides_count") or extracted.get("slides_count") or analyze_mod.parse_slides_count(answers_clean)
    slides_final = from_answers_count or len(user_copy) or slides_count
    slides_final = max(1, min(20, int(slides_final)))
    if extracted.get("brand") and not brand:
        brand = str(extracted["brand"])
    if extracted.get("canvas") and not canvas_format:
        canvas_format = str(extracted["canvas"])

    brand_from_answers = analyze_mod.parse_brand(answers_clean)
    if brand_from_answers is not None:
        brand_final = _clean_brand_handle(brand_from_answers or None)
    else:
        brand_final = _clean_brand_handle(brand)
    merged_q = _uniq(
        _clean_questions(questions)
        + analyze_mod.answers_to_rules(answers_clean)
        + selection_rules(selection)
        + intent.user_copy_rules(user_copy)
    )

    styles = discover_styles()
    if not styles:
        raise HTTPException(status_code=404, detail="Нет доступных стилей в styles/.")
    known_style = style_name if style_name in styles else None
    if not known_style and (assets or references):
        created = template_mod.create_from_photos(
            [*(assets or []), *(references or [])],
            topic=topic.strip(),
            palette=extracted.get("palette") if isinstance(extracted.get("palette"), dict) else None,
        )
        if created:
            style_name = str(created["id"])
            styles = discover_styles()
            known_style = style_name if style_name in styles else None
    image_notes = vision.inspect_images(
        [*(assets or []), *(references or [])],
        topic=topic.strip(),
        language=language,
    ) if (assets or references) else {}
    if image_notes.get("notes"):
        merged_q = _uniq(list(merged_q) + [str(image_notes["notes"])])
    plan = orchestrate(
        topic=topic.strip(),
        references=None if known_style else references,
        styles=styles,
        style_name=known_style or style_name,
        language=language,
    )
    if image_notes:
        analysis = dict(plan.get("analysis") or {})
        analysis["photo_queries"] = list(dict.fromkeys(
            [*(analysis.get("photo_queries") or []), *(image_notes.get("photo_queries") or [])]
        ))
        analysis["photo_kind"] = analysis.get("photo_kind") or image_notes.get("photo_kind")
        analysis["encoded"] = image_notes.get("encoded") or analysis.get("encoded")
        if image_notes.get("palette") and not analysis.get("visual"):
            analysis["visual"] = {"palette": image_notes["palette"]}
        plan["analysis"] = analysis
        plan["vision"] = True
    if plan.get("style_name"):
        style_name = str(plan["style_name"])
    if plan.get("rules"):
        merged_q = _uniq(list(merged_q) + list(plan["rules"]))
    freeform = known_style is None and not plan.get("custom")
    if style_name is None:
        carousel_styles = {name: paths for name, paths in styles.items() if name.startswith("s_")}
        style_name = "s_base" if "s_base" in carousel_styles else pick_style(
            topic, carousel_styles or styles, brand_final, language, slides_final
        )
        freeform = True

    paths = resolve_style(style_name)
    rules = load_style_rules(paths["md"])
    sample = load_style_sample(paths["sample"])
    visual = load_style_visual(paths["css"])
    locked_palette = False
    if isinstance(plan.get("visual"), dict):
        custom_visual = plan["visual"]
        if isinstance(custom_visual.get("palette"), dict):
            visual["palette"] = {**visual["palette"], **custom_visual["palette"]}
            locked_palette = True
        if isinstance(custom_visual.get("fonts"), dict):
            visual["fonts"] = {**visual["fonts"], **custom_visual["fonts"]}
        if isinstance(custom_visual.get("fontUrls"), dict):
            visual["fontUrls"] = {**visual["fontUrls"], **custom_visual["fontUrls"]}
    visual = shuffle_mockup_palette(visual, style_name, locked=locked_palette)
    if isinstance(extracted.get("palette"), dict):
        visual["palette"] = {**visual.get("palette", {}), **extracted["palette"]}
        locked_palette = True
    visual, revision_rules = apply_revisions(visual, answers_clean, selection)
    if revision_rules:
        merged_q = _uniq(list(merged_q) + revision_rules)
    arrow_on = show_arrow and bool(str((sample.get("meta") or {}).get("arrow") or ""))

    errors: list[str] = []
    data: dict = {}
    for attempt in range(3):
        data = generate(
            topic.strip(),
            style_name=style_name,
            rules=rules,
            sample=sample,
            slides_count=slides_final,
            brand=brand_final,
            language=language,
            questions=merged_q,
            show_arrow=arrow_on,
            retry_errors=errors or None,
            freeform=freeform,
        )
        data = normalize(
            data,
            visual=visual,
            sample=sample,
            brand=brand_final,
            language=language,
            show_arrow=arrow_on,
            style_name=style_name,
        )
        errors = validate(data, slides_final, style_name) + unreachable_urls(data)
        if not errors:
            break
    if errors:
        raise HTTPException(
            status_code=400,
            detail="Модель вернула карусель, которая не проходит схему: " + "; ".join(errors),
        )

    data["meta"]["style"] = str(plan.get("public_style") or style_name)
    data["meta"]["route"] = str(plan.get("route") or "auto")
    data["meta"]["vision"] = bool(plan.get("vision"))
    if plan.get("custom"):
        data["meta"]["look"] = "custom"
    if selection_skips_photos(selection, answers_clean) and not assets:
        for slide in data.get("slides") or []:
            if isinstance(slide, dict) and slide.get("mode") == "A" and not slide.get("imageUrl"):
                _use_text_slide(slide)
    else:
        data = attach_images(data, assets=assets, analysis=plan.get("analysis"))
    data = brief_mod.apply(data, locked_brief)
    data = humanize.humanize_content(
        data,
        source_text=" ".join([topic, *answers_clean]),
        language=language,
        lock_copy=bool(user_copy),
        imperfect=imperfect,
        fmt="carousel",
    )
    data = brief_mod.apply(data, locked_brief)
    data["meta"]["brief_lock"] = brief_mod.check(data, locked_brief)
    data["meta"]["answers"] = answers_clean
    canvas_id = canvas_format if canvas_format in formats_mod.ids() else formats_mod.default_id()
    data["meta"]["canvas"] = {
        "format": canvas_id,
        "formats": formats_mod.ids(),
    }
    if str(style_name).startswith("g_"):
        record = next((item for item in template_mod.list_templates() if item.get("id") == style_name), {})
        data["meta"]["layout"] = record.get("layout") or "photo_top"
        data["meta"]["frame"] = True
        data["meta"]["generated_style"] = style_name

    try:
        run_dir = make_run_dir(style_name, out_root)
        fabric_doc = build_fabric_doc(data)
        fabric_path = run_dir / "fabric.json"
        fabric_path.write_text(json.dumps(fabric_doc, ensure_ascii=False, indent=2), encoding="utf-8")
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail="Не удалось сохранить fabric.json.") from exc

    return {
        "style": str(plan.get("public_style") or style_name),
        "brand": data["meta"].get("brand") or None,
        "language": language,
        "content": data,
        "out_dir": str(run_dir),
        "fabric": fabric_doc,
        "fabric_path": str(fabric_path),
        "brief": {"answers": answers_clean, "lock": data["meta"].get("brief_lock")},
    }

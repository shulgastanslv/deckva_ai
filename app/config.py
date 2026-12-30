from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import HTTPException

APP_DIR = Path(__file__).resolve().parent
PROJECT_DIR = APP_DIR.parent
OUT_DIR = APP_DIR / "out"
ENV_PATH = PROJECT_DIR / ".env"

load_dotenv(ENV_PATH)
load_dotenv()

OPENROUTER_BASE = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
OPENROUTER_URL = os.getenv("OPENROUTER_URL", f"{OPENROUTER_BASE}/chat/completions")

FONT_BAN = {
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
    "collage_brackets": "Manrope",
    "bw_serif": "Literata",
    "bleed_meta": "Onest",
    "split_thought": "Manrope",
    "grid_footer": "Unbounded",
}


def require_env(name: str) -> str:
    value = os.getenv(name)
    if not value or not str(value).strip():
        raise HTTPException(
            status_code=500,
            detail=f"Переменная окружения {name!r} не задана.",
        )
    return str(value).strip()


def optional_env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    if value is None or not str(value).strip():
        return default
    return str(value).strip()


def openrouter_headers(*, title: str = "deckva") -> dict[str, str]:
    return {
        "Authorization": f"Bearer {require_env('OPENROUTER_API_KEY')}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://localhost",
        "X-Title": title,
    }


_SINGLE_WEIGHT = {
    "Yeseva One", "Oranienbaum", "Prata", "Forum", "Kelly Slab", "Russo One", "Poiret One",
}
_ITALIC_SERIF = {
    "Cormorant Garamond", "Playfair Display", "Literata", "Fraunces",
    "Alegreya", "IBM Plex Serif", "Spectral", "Lora", "Merriweather", "Old Standard TT",
}
_CYRILLIC_FONTS = {
    "Inter", "Manrope", "Onest", "Unbounded", "Montserrat", "Rubik", "Nunito",
    "PT Sans", "PT Serif", "Playfair Display", "Cormorant Garamond", "Literata",
    "Yeseva One", "Oranienbaum", "Prata", "Forum", "Philosopher", "Old Standard TT",
    "Alegreya", "Alegreya Sans", "IBM Plex Sans", "IBM Plex Serif", "Spectral",
    "Lora", "Merriweather", "Oswald", "Russo One", "Tektur", "Kelly Slab", "Poiret One",
    "Golos Text", "Commissioner", "Geologica", "Jost", "Fira Sans", "Source Sans 3",
    "Wix Madefor Text", "Wix Madefor Display", "Sofia Sans", "Raleway",
    "JetBrains Mono", "Noto Sans", "Noto Serif",
}


def google_font_url(family: str) -> str:
    name = family.replace(" ", "+")
    if family in _SINGLE_WEIGHT:
        q = f"family={name}"
    elif family in _ITALIC_SERIF:
        q = f"family={name}:ital,wght@0,400;0,700;1,400;1,700"
    elif family == "PT Serif":
        q = f"family={name}:ital,wght@0,400;0,700;1,400;1,700"
    elif family == "Unbounded":
        q = f"family={name}:wght@500;700;800"
    elif family == "Philosopher":
        q = f"family={name}:ital,wght@0,400;0,700;1,400;1,700"
    else:
        q = f"family={name}:wght@400;700"
    subset = "latin,latin-ext"
    if family in _CYRILLIC_FONTS:
        subset = "cyrillic,cyrillic-ext,latin,latin-ext"
    script_subsets = {
        "Noto Sans": "greek,latin,latin-ext",
        "Noto Sans JP": "japanese,latin",
        "Noto Serif JP": "japanese,latin",
        "Noto Sans SC": "chinese-simplified,latin",
        "Noto Serif SC": "chinese-simplified,latin",
        "Noto Sans KR": "korean,latin",
        "Noto Serif KR": "korean,latin",
        "Noto Sans Arabic": "arabic,latin",
        "Noto Naskh Arabic": "arabic,latin",
        "Noto Sans Hebrew": "hebrew,latin",
        "Noto Serif Hebrew": "hebrew,latin",
        "Noto Sans Devanagari": "devanagari,latin",
        "Noto Serif Devanagari": "devanagari,latin",
        "Noto Sans Thai": "thai,latin",
        "Noto Serif Thai": "thai,latin",
        "Noto Sans Armenian": "armenian,latin",
        "Noto Serif Armenian": "armenian,latin",
        "Noto Sans Georgian": "georgian,latin",
        "Noto Serif Georgian": "georgian,latin",
    }
    if family in script_subsets:
        subset = script_subsets[family]
    return f"https://fonts.googleapis.com/css2?{q}&display=swap&subset={subset}"


def font_family_name(value: object) -> str:
    if isinstance(value, dict):
        name = str(value.get("family") or "Inter")
    elif isinstance(value, str) and value.strip():
        name = value.strip()
    else:
        name = "Inter"
    return FONT_BAN.get(name, name)


ROUTES = {
    "analyze": os.getenv("OPENROUTER_ANALYZE_MODEL", "google/gemini-3.5-flash-lite"),
    "copy": os.getenv("OPENROUTER_COPY_MODEL", "google/gemini-3.8-flash"),
    "director": os.getenv("OPENROUTER_DIRECTOR_MODEL", "anthropic/claude-sonnet-5.6"),
    "vision": os.getenv("OPENROUTER_VISION_MODEL", "google/gemini-3.8-flash"),
    "fallback": os.getenv("OPENROUTER_FALLBACK_MODEL", "google/gemini-3.8-flash"),
    "image": os.getenv("OPENROUTER_IMAGE_MODEL", "black-forest-labs/flux-3-image-klein"),
    "image_fast": os.getenv("OPENROUTER_IMAGE_FAST_MODEL", "black-forest-labs/flux.2-klein-4b"),
    "video": os.getenv("OPENROUTER_VIDEO_MODEL", "bytedance/seedance-2.6"),
    "video_fast": os.getenv("OPENROUTER_VIDEO_FAST_MODEL", "bytedance/seedance-2.6-flash"),
}

_TITLE_TASK = {
    "design-analyze": "analyze",
    "carousel-analyze": "analyze",
    "design-style-propose": "director",
    "design-reference-queries": "director",
    "design-reference-select": "director",
    "director-design": "director",
    "director-copy": "copy",
    "orchestrate-copy": "copy",
    "illustration-plan": "copy",
    "agent-text": "copy",
    "agent-image": "copy",
    "agent-ad": "copy",
    "agent-video": "copy",
    "user-image-vision": "vision",
    "deckva-describe": "vision",
    "style-reference-queries": "analyze",
    "style-reference-read": "vision",
}


def for_task(task: str) -> str:
    return ROUTES.get(task) or ROUTES["copy"]


def for_title(title: str | None, explicit: str | None = None) -> str:
    if explicit:
        return explicit
    task = _TITLE_TASK.get(str(title or ""), "copy")
    return for_task(task)


def image_for(fmt: str | None = None) -> str:
    del fmt
    return ROUTES["image"]


def catalog() -> dict:
    return {
        "routes": dict(ROUTES),
        "why": {
            "analyze": "Fast structured decisions: format and clarifying questions.",
            "copy": "Cheap model that fills slide copy after the design system is chosen.",
            "director": "Strong model that proposes the deck style, gathers Pinterest mood, and builds the slide structure.",
            "vision": "Reads attached photos when a dedicated vision pass is required.",
            "fallback": "Used when the primary chat model is blocked in the region.",
            "image": "FLUX 3 Klein generates about half of the photographs, plus isolated objects search cannot supply.",
            "image_fast": "Cheaper FLUX.2 Klein fallback when the primary image model is blocked.",
            "video": "Seedance 2.6 video.",
            "video_fast": "Cheaper Seedance draft video.",
        },
    }

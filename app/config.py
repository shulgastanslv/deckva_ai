from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import HTTPException

APP_DIR = Path(__file__).resolve().parent
PROJECT_DIR = APP_DIR.parent
PROMPTS_DIR = APP_DIR / "prompts"
OUT_DIR = APP_DIR / "out"
TEMPLATES_DIR = OUT_DIR / "templates"
PREVIEW_DIR = APP_DIR / "preview"
ENV_PATH = PROJECT_DIR / ".env"

load_dotenv(ENV_PATH)
load_dotenv()

OPENROUTER_BASE = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
OPENROUTER_URL = os.getenv("OPENROUTER_URL", f"{OPENROUTER_BASE}/chat/completions")

SIZE_FLOOR = {"heading": 56, "about": 32, "meta": 24, "arrow": 36}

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

SAFE_FONTS = (
    "Inter",
    "Manrope",
    "Onest",
    "Unbounded",
    "Montserrat",
    "Rubik",
    "Nunito",
    "PT Sans",
    "PT Serif",
    "Playfair Display",
    "Cormorant Garamond",
    "Literata",
)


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


def google_font_url(family: str) -> str:
    name = family.replace(" ", "+")
    if family in {"Cormorant Garamond", "Playfair Display", "Literata", "Fraunces"}:
        q = f"family={name}:ital,wght@0,400;0,600;0,700;1,400;1,600;1,700"
    elif family == "PT Serif":
        q = f"family={name}:ital,wght@0,400;0,700;1,400;1,700"
    elif family == "Unbounded":
        q = f"family={name}:wght@500;600;700;800"
    else:
        q = f"family={name}:wght@400;500;600;700;800"
    subset = "latin,latin-ext"
    if family in {
        "Inter", "Manrope", "Onest", "Unbounded", "Montserrat", "Rubik", "Nunito",
        "PT Sans", "PT Serif",
        "Playfair Display", "Cormorant Garamond", "Literata",
    }:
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

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import HTTPException

APP_DIR = Path(__file__).resolve().parent
PROJECT_DIR = APP_DIR.parent
STYLES_DIR = APP_DIR / "styles"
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
    "Outfit": "Onest",
    "Archivo Black": "Montserrat",
    "Orbitron": "Montserrat",
    "Syne": "Montserrat",
    "Italiana": "PT Serif",
    "Teko": "Montserrat",
    "Figtree": "Manrope",
    "Epilogue": "Manrope",
    "Libre Baskerville": "PT Serif",
    "Hind": "Manrope",
    "Tenor Sans": "Manrope",
    "Bodoni Moda": "PT Serif",
    "Fraunces": "PT Serif",
    "DM Sans": "Manrope",
    "Unbounded": "Montserrat",
    "Playfair Display": "PT Serif",
    "Cormorant Garamond": "PT Serif",
    "Literata": "PT Serif",
    "collage_brackets": "Manrope",
    "bw_serif": "PT Serif",
    "bleed_meta": "Onest",
    "split_thought": "Manrope",
    "grid_footer": "Montserrat",
}

SAFE_FONTS = (
    "Inter",
    "Manrope",
    "Onest",
    "Montserrat",
    "Rubik",
    "Nunito",
    "PT Sans",
    "PT Serif",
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
    if family == "PT Serif":
        q = f"family={name}:ital,wght@0,400;0,700;1,400;1,700"
    else:
        q = f"family={name}:wght@400;500;600;700;800"
    return (
        f"https://fonts.googleapis.com/css2?{q}"
        f"&display=swap&subset=cyrillic,cyrillic-ext,latin,latin-ext"
    )


def font_family_name(value: object) -> str:
    if isinstance(value, dict):
        name = str(value.get("family") or "Inter")
    elif isinstance(value, str) and value.strip():
        name = value.strip()
    else:
        name = "Inter"
    return FONT_BAN.get(name, name)

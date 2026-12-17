"""Пути, env и общие константы приложения."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

from errors import AppError

APP_DIR = Path(__file__).resolve().parent
PROJECT_DIR = APP_DIR.parent
STYLES_DIR = APP_DIR / "styles"
OUT_DIR = APP_DIR / "out"
PREVIEW_DIR = APP_DIR / "preview"
ENV_PATH = PROJECT_DIR / ".env"

# Грузим .env рядом с репо (и не молчим, если файла нет — os.environ всё равно читаем)
load_dotenv(ENV_PATH)
load_dotenv()  # fallback: cwd / parent search

OPENROUTER_BASE = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
OPENROUTER_URL = os.getenv(
    "OPENROUTER_URL", f"{OPENROUTER_BASE}/chat/completions"
)
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "google/gemini-2.5-flash-lite")
OPENROUTER_IMAGE_MODEL = os.getenv(
    "OPENROUTER_IMAGE_MODEL", "black-forest-labs/flux.2-klein-4b"
)
OPENROUTER_VIDEO_MODEL = os.getenv("OPENROUTER_VIDEO_MODEL", "alibaba/happywan")

SIZE_FLOOR = {"heading": 56, "about": 32, "meta": 24, "arrow": 36}

FONT_BAN = {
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
    "Playfair Display",
    "Cormorant Garamond",
    "Literata",
    "DM Sans",
    "Fraunces",
)


def require_env(name: str) -> str:
    value = os.getenv(name)
    if not value or not str(value).strip():
        raise AppError(
            "ENV_MISSING",
            f"Переменная окружения {name!r} не задана.",
            stage="boot.env",
            status_code=500,
            hint=f"Добавьте {name} в {ENV_PATH} или экспортируйте в окружение.",
            details={"env": name},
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
    elif family == "Unbounded":
        q = f"family={name}:wght@500;600;700;800"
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

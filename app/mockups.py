"""Device mockups served to the studio and composed into carousel slides."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

import config

MOCKUPS_DIR = config.APP_DIR / "mockups"
HOLES_PATH = MOCKUPS_DIR / "holes.json"

DEVICES = {
    "phone": "iphone_17_pro__deep_blue_portrait.webp",
    "laptop": "macbook_air_13_m5__sky_blue_landscape.webp",
    "tablet": "ipad_pro_13_m4__silver_landscape.webp",
    "tabletportrait": "ipad_mini__starlight_portrait.webp",
    "desktop": "studio_display__silver_landscape.webp",
}

STYLE_DEVICE = {
    "s_screenshots": "phone",
    "s_resources": "laptop",
}

MOCKUP_STYLES = frozenset(STYLE_DEVICE)
LOGO_STYLES = frozenset({"s_dev_tools"})
CARD_STYLES = MOCKUP_STYLES | LOGO_STYLES
PHONE_LAPTOP_STYLES = frozenset({"s_screenshots", "s_resources"})


def catalog() -> list[dict[str, str]]:
    items = []
    for path in sorted(MOCKUPS_DIR.glob("*.webp")):
        device = path.stem.split("__")[0]
        thumb = MOCKUPS_DIR / "thumbnails" / f"{device}.webp"
        items.append({
            "id": path.stem,
            "file": path.name,
            "src": f"/mockups/{path.name}",
            "thumb": f"/mockups/thumbnails/{device}.webp" if thumb.exists() else f"/mockups/{path.name}",
        })
    return items


def phone_or_laptop(style: str, requested: object = None, index: int = 0) -> str:
    key = str(requested or "").strip().lower().replace("-", "").replace("_", "")
    if key in {"phone", "laptop"}:
        return key
    if style == "s_screenshots":
        return "phone" if index % 2 == 0 else "laptop"
    if style == "s_resources":
        return "phone" if index % 2 else "laptop"
    return STYLE_DEVICE.get(style, "phone")


def device_file(style: str, requested: object = None) -> str:
    key = str(requested or "").strip().lower().replace("-", "").replace("_", "")
    if style in PHONE_LAPTOP_STYLES:
        return DEVICES[phone_or_laptop(style, key)]
    if key in DEVICES:
        return DEVICES[key]
    if key.endswith(".webp") and (MOCKUPS_DIR / Path(key).name).exists():
        return Path(key).name
    if (MOCKUPS_DIR / f"{key}.webp").exists():
        return f"{key}.webp"
    return DEVICES[STYLE_DEVICE.get(style, "phone")]


def device_src(filename: str) -> str:
    return f"/mockups/{filename}"


@lru_cache(maxsize=64)
def screen_hole(filename: str) -> dict[str, float] | None:
    cached = _holes().get(filename)
    if isinstance(cached, dict):
        return cached
    path = MOCKUPS_DIR / filename
    if not path.exists():
        return None
    hole = _measure_hole(path)
    if hole:
        data = _holes()
        data[filename] = hole
        HOLES_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
        _holes.cache_clear()
    return hole


@lru_cache(maxsize=1)
def _holes() -> dict:
    if not HOLES_PATH.exists():
        return {}
    try:
        data = json.loads(HOLES_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _measure_hole(path: Path) -> dict[str, float] | None:
    image = Image.open(path).convert("RGBA")
    width, height = image.size
    # Measure on a smaller mask: phone frames are large, and the hole is a solid region.
    scale = min(1.0, 480 / max(width, height))
    small_w = max(1, round(width * scale))
    small_h = max(1, round(height * scale))
    alpha = np.asarray(image.resize((small_w, small_h), Image.Resampling.NEAREST))[:, :, 3]
    open_px = alpha <= 20
    cx, cy = small_w // 2, small_h // 2
    if not open_px[cy, cx]:
        return None
    seen = np.zeros_like(open_px, dtype=bool)
    stack = [(cx, cy)]
    min_x = max_x = cx
    min_y = max_y = cy
    touches_edge = False
    while stack:
        x, y = stack.pop()
        if x < 0 or y < 0 or x >= small_w or y >= small_h or seen[y, x] or not open_px[y, x]:
            continue
        seen[y, x] = True
        if x == 0 or y == 0 or x == small_w - 1 or y == small_h - 1:
            touches_edge = True
        min_x, min_y = min(min_x, x), min(min_y, y)
        max_x, max_y = max(max_x, x), max(max_y, y)
        stack.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
    if touches_edge:
        return None
    return {
        "x": min_x / small_w,
        "y": min_y / small_h,
        "width": (max_x - min_x + 1) / small_w,
        "height": (max_y - min_y + 1) / small_h,
        "naturalWidth": width,
        "naturalHeight": height,
    }


def fit_contain(natural_w: float, natural_h: float, box_w: float, box_h: float) -> tuple[float, float]:
    scale = min(box_w / max(1, natural_w), box_h / max(1, natural_h))
    return natural_w * scale, natural_h * scale

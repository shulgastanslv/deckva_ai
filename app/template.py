"""Build a catalog-style HTML/CSS/JS template from an attached photo and keep it in a folder index."""
from __future__ import annotations

import hashlib
import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import config
from orchestrator import load_reference_image, palette_from_pil

TEMPLATES_DIR = config.OUT_DIR / "templates"
CATALOG_PATH = TEMPLATES_DIR / "catalog.json"
_LOCK = threading.Lock()

_LAYOUTS = ("photo_top", "split", "full_bleed", "card")


def ensure_dir() -> Path:
    TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
    return TEMPLATES_DIR


def _catalog() -> dict[str, Any]:
    ensure_dir()
    if not CATALOG_PATH.exists():
        return {"templates": []}
    try:
        data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"templates": []}
    if not isinstance(data, dict) or not isinstance(data.get("templates"), list):
        return {"templates": []}
    return data


def list_templates() -> list[dict[str, Any]]:
    return [item for item in _catalog().get("templates") or [] if isinstance(item, dict)]


def _save_catalog(data: dict[str, Any]) -> None:
    ensure_dir()
    CATALOG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _layout_from_image(src: str) -> str:
    photo = load_reference_image(src)
    if photo is None:
        return "photo_top"
    ratio = photo.width / max(1, photo.height)
    if ratio >= 1.25:
        return "split"
    if ratio <= 0.72:
        return "full_bleed"
    return "photo_top"


def _palette(sources: list[str], fallback: dict[str, str] | None = None) -> dict[str, str]:
    images = []
    for src in sources[:4]:
        photo = load_reference_image(src)
        if photo is not None:
            images.append(photo)
    measured = palette_from_pil(images) if images else {}
    palette = {
        "bg": "#F7F5F0",
        "text": "#171717",
        "secondary": "#605D57",
        "accent": "#D95D39",
        "surface": "#EAE6DE",
    }
    if fallback:
        palette.update({key: str(fallback[key]) for key in palette if fallback.get(key)})
    for key in palette:
        if measured.get(key):
            palette[key] = str(measured[key])
    return palette


def _css(palette: dict[str, str], layout: str, display: str, body: str) -> str:
    photo_rule = {
        "photo_top": ".photo { flex: 1 0 42%; border-radius: 20px; }",
        "split": ".spread { flex-direction: row; gap: 48px; } .photo { flex: 1 1 48%; border-radius: 20px; } .slot { flex: 1 1 48%; }",
        "full_bleed": ".photo { position: absolute; inset: 0; border-radius: 0; } .slot { position: relative; z-index: 1; justify-content: flex-end; } .slide::after { content: ''; position: absolute; inset: 0; background: linear-gradient(transparent, var(--bg)); opacity: .72; }",
        "card": ".photo { flex: 0 0 46%; margin: 12px; border-radius: 28px; }",
    }.get(layout, ".photo { flex: 1 0 42%; border-radius: 20px; }")
    return f""":root {{
  --bg: {palette["bg"]};
  --text: {palette["text"]};
  --secondary: {palette["secondary"]};
  --accent: {palette["accent"]};
  --surface: {palette["surface"]};
  --font-display: "{display}", Arial, sans-serif;
  --font-body: "{body}", Arial, sans-serif;
  --size-heading: 72px;
  --size-about: 34px;
  --size-meta: 26px;
  --size-arrow: 40px;
}}
.spread {{ display: flex; flex-direction: column; gap: 32px; min-height: 0; }}
{photo_rule}
.heading {{ letter-spacing: -.04em; }}
.theme {{ color: var(--secondary); }}
.arrow {{ color: var(--accent); }}
.mode-b .photo {{ display: none; }}
"""


def _html(stem: str, display: str) -> str:
    font = display.replace(" ", "+")
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family={font}:wght@400;500;600;700;800&display=swap&subset=cyrillic,cyrillic-ext,latin,latin-ext">
<link rel="stylesheet" href="/style-files/slide.css">
<link rel="stylesheet" href="{stem}.css">
</head>
<body>
<div class="slide" id="slide">
  <header><span class="brand"></span><span class="counter"></span></header>
  <main class="spread">
    <div class="photo"></div>
    <div class="slot"><div class="copy"><h1 class="heading"></h1><p class="about"></p></div></div>
  </main>
  <footer><span class="theme"></span><span class="arrow">→</span></footer>
</div>
<script src="/style-files/slide.js"></script>
<script src="{stem}.js"></script>
</body>
</html>
"""


_JS = """window.renderSlide = function (meta = {}, slide = {}, index = 0, total = 1) {
  deck.setup(meta, slide, index, total);
  deck.heading(slide.heading);
  deck.text(".about", slide.about);
  deck.text(".theme", meta.theme);
  const arrow = meta.arrow ?? "→";
  const enabled = meta.showArrow ?? meta.show_arrow ?? true;
  deck.get(".arrow").hidden = !enabled || !arrow || index === total - 1;
  deck.fit();
};
"""


def create_from_photos(
    sources: list[str],
    *,
    topic: str,
    palette: dict[str, str] | None = None,
    layout: str | None = None,
) -> dict[str, Any] | None:
    clean = [src.strip() for src in sources if isinstance(src, str) and src.strip()]
    if not clean:
        return None
    chosen_layout = layout if layout in _LAYOUTS else _layout_from_image(clean[0])
    colors = _palette(clean, palette)
    digest = hashlib.sha1(f"{chosen_layout}|{colors}|{topic[:80]}|{clean[0][:80]}".encode("utf-8")).hexdigest()[:10]
    style_id = f"g_{digest}"
    stem = digest
    folder = ensure_dir() / style_id
    folder.mkdir(parents=True, exist_ok=True)
    display, body = "Manrope", "Manrope"
    (folder / f"{stem}.html").write_text(_html(stem, display), encoding="utf-8")
    (folder / f"{stem}.css").write_text(_css(colors, chosen_layout, display, body), encoding="utf-8")
    (folder / f"{stem}.js").write_text(_JS, encoding="utf-8")
    (folder / f"{stem}.md").write_text(
        "\n".join([
            stem,
            "Шаблон собран по прикреплённому фото.",
            "Поля слайда: mode, heading, about, imagePrompt, photoKind, arenaQueries.",
            "Один слайд — одна мысль. Последний слайд — CTA.",
        ]),
        encoding="utf-8",
    )
    sample = {
        "meta": {"title": topic[:80], "theme": topic[:40], "arrow": "→", "canvas": {"format": "pin"}},
        "slides": [
            {"mode": "A", "heading": "Главная мысль", "about": "Короткое пояснение по фото.", "imageUrl": clean[0]},
            {"mode": "B", "heading": "Что сделать дальше", "about": "Один конкретный шаг."},
        ],
    }
    (folder / f"{stem}.sample.json").write_text(json.dumps(sample, ensure_ascii=False, indent=2), encoding="utf-8")
    record = {
        "id": style_id,
        "stem": stem,
        "layout": chosen_layout,
        "palette": colors,
        "fonts": {"display": display, "body": body},
        "topic": topic[:120],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "path": str(folder),
    }
    with _LOCK:
        catalog = _catalog()
        items = [item for item in catalog["templates"] if item.get("id") != style_id]
        items.append(record)
        catalog["templates"] = items[-80:]
        _save_catalog(catalog)
    return record


def style_paths(style_id: str) -> dict[str, Path] | None:
    if not style_id.startswith("g_"):
        return None
    folder = TEMPLATES_DIR / style_id
    stem = style_id.removeprefix("g_")
    paths = {
        "html": folder / f"{stem}.html",
        "css": folder / f"{stem}.css",
        "js": folder / f"{stem}.js",
        "md": folder / f"{stem}.md",
        "sample": folder / f"{stem}.sample.json",
    }
    if all(path.exists() for path in paths.values()):
        return paths
    return None

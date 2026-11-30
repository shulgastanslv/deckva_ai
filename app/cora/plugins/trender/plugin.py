"""tRender: PNG слайдов в ``renders/Имя карусели [дд.мм.гггг чч-мм]/``."""

from __future__ import annotations

import asyncio
import json
import os
import re
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from app.cora.plugins.base import CAROUSEL_BUILT, CarouselBuilt, CoraPlugin
from app.cora.plugins.trender.render import FabricRenderer

PROJECT_ROOT = Path(__file__).resolve().parents[4]
_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_DIR_LOCK = threading.Lock()
_OFF = {"0", "false", "off", "no"}


def renders_root() -> Path:
    raw = os.getenv("TRENDER_DIR", "").strip()
    if raw:
        return Path(raw)
    return PROJECT_ROOT / "renders"


def safe_name(title: str) -> str:
    text = _INVALID.sub("", title or "")
    text = re.sub(r"\s+", " ", text).strip(" .")
    text = text[:80].strip(" .")
    return text or "carousel"


def allocate_folder(root: Path, title: str, when: datetime) -> Path:
    stamp = when.strftime("%d.%m.%Y %H-%M")
    base = f"{safe_name(title)} [{stamp}]"
    root.mkdir(parents=True, exist_ok=True)
    with _DIR_LOCK:
        candidate = root / base
        number = 2
        while True:
            try:
                candidate.mkdir(parents=False, exist_ok=False)
                return candidate
            except FileExistsError:
                candidate = root / f"{base} ({number})"
                number += 1
                if number > 500:
                    raise RuntimeError("Не удалось выделить папку tRender.") from None


def public_path(folder: Path) -> str:
    try:
        return folder.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
    except ValueError:
        return str(folder)


def resolve_scale(payload: CarouselBuilt) -> float:
    raw: Any = None
    options = payload.options or {}
    for key, block in options.items():
        if re.sub(r"[^a-z0-9]", "", key.lower()) != "trender":
            continue
        if isinstance(block, dict) and block.get("scale") is not None:
            raw = block.get("scale")
    if raw is None:
        raw = os.getenv("TRENDER_SCALE", "1")
    try:
        value = float(raw)
    except (TypeError, ValueError):
        value = 1.0
    return min(1.0, max(0.25, value))


def render_run(payload: CarouselBuilt) -> dict[str, Any]:
    when = datetime.now().astimezone()
    title = (payload.title or "").strip() or (payload.topic or "").strip() or "carousel"
    folder = allocate_folder(renders_root(), title, when)
    scale = resolve_scale(payload)
    renderer = FabricRenderer(scale)
    names: list[str] = []
    slides = (payload.carousel or {}).get("slides") or []
    for index, slide in enumerate(slides, start=1):
        if not isinstance(slide, dict):
            continue
        image = renderer.render_slide(slide)
        name = f"{index:02d}.png"
        image.save(folder / name, format="PNG", optimize=True)
        names.append(name)
    meta = {
        "plugin": "tRender",
        "coraRunId": payload.cora_run_id,
        "title": title,
        "topic": payload.topic,
        "language": payload.language,
        "aspectRatio": payload.aspect_ratio,
        "width": payload.width,
        "height": payload.height,
        "skillId": payload.skill_id,
        "createdAt": when.isoformat(timespec="seconds"),
        "scale": scale,
        "slides": names,
    }
    (folder / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return {"folder": folder.name, "path": public_path(folder), "slides": names}


class TRenderPlugin(CoraPlugin):
    id = "tRender"
    title = "tRender"
    description = "Тестовый рендер карусели: PNG слайдов в папку «имя [дата]»."
    events = (CAROUSEL_BUILT,)
    activation = "auto"

    def is_auto(self) -> bool:
        flag = os.getenv("TRENDER_ENABLED", "1").strip().lower()
        return flag not in _OFF

    async def handle(self, event: str, payload: Any) -> dict[str, Any]:
        if not isinstance(payload, CarouselBuilt):
            raise TypeError("tRender ждёт событие carousel.built.")
        return await asyncio.to_thread(render_run, payload)

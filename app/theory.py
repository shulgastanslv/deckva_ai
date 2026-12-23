"""Load paraphrased public design notes for the generator."""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

import config

_PATH = config.APP_DIR / "theory" / "sources.json"


@lru_cache(maxsize=1)
def catalog() -> dict[str, Any]:
    data = json.loads(_PATH.read_text(encoding="utf-8"))
    sources = [item for item in data.get("sources") or [] if isinstance(item, dict)]
    return {"count": len(sources), "sources": sources}


def notes_for(kind: str, limit: int = 8) -> str:
    wanted = {"shared", kind}
    lines: list[str] = []
    for source in catalog()["sources"]:
        if source.get("kind") not in wanted:
            continue
        points = [str(point).strip() for point in source.get("points") or [] if str(point).strip()]
        if not points:
            continue
        lines.append(f"{source.get('title')}: " + " ".join(points[:3]))
        if len(lines) >= limit:
            break
    return "\n".join(lines)

"""Keep one visual system, but stop neighboring slides from looking stamped."""
from __future__ import annotations

from typing import Any

import compose


def apply(slides: list[dict[str, Any]], fmt: str) -> list[dict[str, Any]]:
    out = []
    for index, slide in enumerate(slides):
        current = compose.normalize_slide(slide, index, fmt)
        current["groups"] = [_humanize_group(group, index) for group in current.get("groups") or []]
        out.append(current)
    return out


def _humanize_group(group: dict[str, Any], index: int) -> dict[str, Any]:
    box = dict(group.get("box") or {})
    media = all(item.get("kind") in {"image", "illustration"} for item in group.get("items") or []) and bool(group.get("items"))
    items = []
    for offset, item in enumerate(group.get("items") or []):
        next_item = dict(item)
        if next_item.get("kind") in {"image", "illustration"}:
            angle = float(next_item.get("angle") or 0)
            if abs(angle) < 0.2:
                angle = ((index + offset) % 5) - 2
            next_item["angle"] = max(-4.0, min(4.0, angle))
        items.append(next_item)
    if media and len(items) > 0 and float(box.get("w") or 1) < 0.98:
        box["x"] = min(0.92, max(0.0, float(box.get("x") or 0) + (0.008 if index % 2 else -0.006)))
        box["y"] = min(0.92, max(0.0, float(box.get("y") or 0) + (0.006 if index % 3 else -0.004)))
    return {**group, "box": box, "items": items}

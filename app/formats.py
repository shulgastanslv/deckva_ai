from __future__ import annotations

DEFAULT = "pin"

FORMATS = {
    "pin": {"label": "Pin 4:5", "width": 1080, "height": 1350},
    "story": {"label": "Story 9:16", "width": 1080, "height": 1920},
    "square": {"label": "Square 1:1", "width": 1080, "height": 1080},
    "wide": {"label": "Wide 16:9", "width": 1920, "height": 1080},
}


def items() -> dict[str, dict[str, int | str]]:
    return FORMATS


def default_id() -> str:
    return DEFAULT


def ids() -> list[str]:
    return list(FORMATS)


def size(format_id: str | None = None) -> tuple[int, int]:
    fid = str(format_id or DEFAULT).strip().lower()
    item = FORMATS.get(fid) or FORMATS[DEFAULT]
    return int(item["width"]), int(item["height"])

"""Structured API errors with optional stack / frames for debug overlays."""

from __future__ import annotations

import os
import traceback
from typing import Any

from pydantic import BaseModel, Field


class ErrorFrame(BaseModel):
    file: str
    line: int
    function: str
    code: str | None = None


class ApiErrorDetail(BaseModel):
    message: str
    code: str = "error"
    phase: str | None = None
    cora_run_id: str | None = Field(None, alias="coraRunId")
    stack: str | None = None
    frames: list[ErrorFrame] | None = None

    model_config = {"populate_by_name": True}


def debug_errors_enabled() -> bool:
    flag = (os.getenv("DECKVA_DEBUG") or os.getenv("DECKVA_DEV_ERRORS") or "").strip().lower()
    if flag in {"1", "true", "yes", "on"}:
        return True
    if flag in {"0", "false", "no", "off"}:
        return False
    env = (os.getenv("ENV") or os.getenv("ENVIRONMENT") or "").strip().lower()
    return env not in {"production", "prod"}


def _short_path(path: str) -> str:
    normalized = path.replace("\\", "/")
    marker = "/app/"
    idx = normalized.rfind(marker)
    if idx >= 0:
        return normalized[idx + 1 :]
    parts = normalized.split("/")
    if len(parts) >= 3:
        return "/".join(parts[-3:])
    return normalized


def format_exception(
    exc: BaseException,
    *,
    code: str = "error",
    phase: str | None = None,
    cora_run_id: str | None = None,
    message: str | None = None,
) -> dict[str, Any]:
    msg = (message or str(exc) or type(exc).__name__).strip() or "Unknown error"
    detail = ApiErrorDetail(
        message=msg,
        code=code,
        phase=phase,
        coraRunId=cora_run_id,
    )
    if debug_errors_enabled():
        tb = traceback.TracebackException.from_exception(exc)
        detail.stack = "".join(tb.format())
        frames: list[ErrorFrame] = []
        for frame in tb.stack:
            frames.append(
                ErrorFrame(
                    file=_short_path(frame.filename),
                    line=int(frame.lineno or 0),
                    function=frame.name,
                    code=(frame.line.strip() if frame.line else None),
                )
            )
        detail.frames = frames[-32:] if frames else None
    return detail.model_dump(by_alias=True, exclude_none=True)

# -*- coding: utf-8 -*-
"""Структурированный журнал запросов: одна строка = один факт, легко читать глазами."""
from __future__ import annotations

import logging
import sys
from typing import Any


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger("deckva")
    if logger.handlers:
        return logger

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S"))
    logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    return logger


log = setup_logging()


def _fmt(fields: dict[str, Any]) -> str:
    parts: list[str] = []
    for key, value in fields.items():
        if value is None:
            continue
        text = str(value).replace("\n", "\\n")
        if " " in text or "=" in text:
            text = text.replace('"', "'")
            parts.append(f'{key}="{text}"')
        else:
            parts.append(f"{key}={text}")
    return " ".join(parts)


def info(event: str, **fields: Any) -> None:
    log.info("%s %s", event, _fmt(fields))


def warning(event: str, **fields: Any) -> None:
    log.warning("%s %s", event, _fmt(fields))


def error(event: str, **fields: Any) -> None:
    log.error("%s %s", event, _fmt(fields))

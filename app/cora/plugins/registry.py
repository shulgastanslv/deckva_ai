"""Реестр плагинов: обнаружение пакетов, отбор, запуск."""

from __future__ import annotations

import importlib
import logging
import os
import re
from pathlib import Path
from typing import Any

from app.cora.plugins.base import CoraPlugin

log = logging.getLogger("app.cora.plugins")

_PLUGINS: list[CoraPlugin] = []
_IDS: set[str] = set()
_BROKEN: dict[str, str] = {}
_DISCOVERED = False
_SKIP_FILES = {"__init__.py", "base.py", "registry.py"}
_OFF = {"0", "off", "none", "false", "no"}


def _norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (value or "").lower())


def register(plugin: CoraPlugin) -> None:
    key = _norm(plugin.id)
    if not key:
        raise ValueError("У плагина пустой id.")
    if key in _IDS:
        return
    _IDS.add(key)
    _PLUGINS.append(plugin)


def discover() -> None:
    """Импортировать пакеты и модули рядом с реестром. Повторный вызов ничего не делает."""
    global _DISCOVERED
    if _DISCOVERED:
        return
    _DISCOVERED = True
    root = Path(__file__).resolve().parent
    for entry in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if entry.name.startswith("_") or entry.name == "__pycache__":
            continue
        if entry.is_dir() and (entry / "__init__.py").is_file():
            module_name = f"app.cora.plugins.{entry.name}"
        elif entry.is_file() and entry.suffix == ".py" and entry.name not in _SKIP_FILES:
            module_name = f"app.cora.plugins.{entry.stem}"
        else:
            continue
        try:
            importlib.import_module(module_name)
        except Exception as exc:  # noqa: BLE001 — сломанный плагин не валит остальные
            log.exception("plugin import failed: %s", module_name)
            _BROKEN[entry.stem] = f"{type(exc).__name__}: {exc}"


def _env_ids() -> set[str]:
    raw = os.getenv("CORA_PLUGINS", "")
    return {_norm(part) for part in raw.split(",") if _norm(part) and part.strip().lower() not in _OFF}


def _wants(plugin: CoraPlugin, requested: set[str], env_ids: set[str]) -> bool:
    key = _norm(plugin.id)
    return plugin.is_auto() or key in requested or key in env_ids


def list_plugins() -> list[dict[str, Any]]:
    discover()
    env_ids = _env_ids()
    rows: list[dict[str, Any]] = []
    for plugin in _PLUGINS:
        rows.append(
            {
                "id": plugin.id,
                "title": plugin.title,
                "description": plugin.description,
                "activation": plugin.activation,
                "defaultEnabled": _wants(plugin, set(), env_ids),
                "events": list(plugin.events),
            }
        )
    for name, error in _BROKEN.items():
        rows.append(
            {
                "id": name,
                "title": name,
                "description": "",
                "activation": "manual",
                "defaultEnabled": False,
                "events": [],
                "error": error,
            }
        )
    return rows


async def dispatch(
    event: str,
    payload: Any,
    *,
    requested: list[str] | None = None,
    skip: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Запустить плагины события. Ошибка одного плагина не роняет билд и соседей."""
    discover()
    requested_ids = {_norm(item) for item in (requested or []) if _norm(item)}
    skip_ids = {_norm(item) for item in (skip or []) if _norm(item)}
    env_ids = _env_ids()
    known = {_norm(plugin.id) for plugin in _PLUGINS}

    results: list[dict[str, Any]] = []
    for plugin in _PLUGINS:
        key = _norm(plugin.id)
        if key in skip_ids or event not in plugin.events:
            continue
        if not _wants(plugin, requested_ids, env_ids):
            continue
        try:
            data = await plugin.handle(event, payload)
        except Exception as exc:  # noqa: BLE001
            log.exception("plugin %s failed", plugin.id)
            results.append({"id": plugin.id, "ok": False, "error": str(exc)})
            continue
        row: dict[str, Any] = {"id": plugin.id, "ok": True}
        if isinstance(data, dict):
            row.update(data)
        results.append(row)
    for raw in requested or []:
        key = _norm(raw)
        if key and key not in known and key not in skip_ids:
            results.append({"id": raw, "ok": False, "error": f"Неизвестный плагин: {raw}"})
    return results

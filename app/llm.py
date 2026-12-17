"""Тонкая обёртка над OpenRouter chat/completions."""
from __future__ import annotations

import json
from typing import Any

import requests

import config
from errors import from_http_error, upstream


def chat_json(
    *,
    system: str,
    user: str,
    temperature: float = 0.7,
    timeout: int = 120,
    title: str = "deckva",
    model: str | None = None,
) -> dict[str, Any]:
    """POST chat/completions, ожидает JSON-объект в message.content."""
    try:
        response = requests.post(
            config.OPENROUTER_URL,
            headers=config.openrouter_headers(title=title),
            json={
                "model": model or config.OPENROUTER_MODEL,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "temperature": temperature,
                "response_format": {"type": "json_object"},
            },
            timeout=timeout,
        )
        response.raise_for_status()
        payload = response.json()
        content = payload["choices"][0]["message"]["content"]
        data = json.loads(content)
    except (KeyError, IndexError, TypeError) as exc:
        raise upstream(
            "OPENROUTER_BAD_SHAPE",
            "OpenRouter вернул ответ без ожидаемого content/choices.",
            stage="llm.chat",
            hint="Проверьте OPENROUTER_MODEL и ключ API.",
            cause=exc,
            service="openrouter",
        ) from exc
    except Exception as exc:  # noqa: BLE001
        if isinstance(exc, json.JSONDecodeError):
            raise from_http_error(exc, stage="llm.chat.parse", service="openrouter") from exc
        raise from_http_error(exc, stage="llm.chat", service="openrouter") from exc

    if not isinstance(data, dict):
        raise upstream(
            "OPENROUTER_BAD_SHAPE",
            "OpenRouter вернул JSON не-объект.",
            stage="llm.chat.parse",
            service="openrouter",
        )
    return data

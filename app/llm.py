from __future__ import annotations

import json
import re
from typing import Any

import requests
from fastapi import HTTPException

import config
import models

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def _parse_json_object(content: str) -> dict[str, Any]:
    text = str(content or "").strip()
    if text.startswith("```"):
        text = _FENCE.sub("", text).strip()
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("JSON is not an object")
    return data


def chat_json(
    *,
    system: str,
    user: str | list[dict[str, Any]],
    temperature: float = 0.7,
    timeout: int = 120,
    title: str = "deckva",
    model: str | None = None,
) -> dict[str, Any]:
    try:
        response = requests.post(
            config.OPENROUTER_URL,
            headers=config.openrouter_headers(title=title),
            json={
                "model": models.for_title(title, model),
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
        data = _parse_json_object(content)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"OpenRouter: {exc}") from exc

    return data

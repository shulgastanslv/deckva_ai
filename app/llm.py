from __future__ import annotations

import json
import re
from typing import Any

import requests
from fastapi import HTTPException

import config
import models

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def _message_text(content: object) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("text"):
                parts.append(str(item.get("text") or ""))
        return "".join(parts)
    return str(content or "")


def _parse_json_object(content: object) -> dict[str, Any]:
    text = _message_text(content).strip()
    if text.startswith("```"):
        text = _FENCE.sub("", text).strip()
    start = text.find("{")
    if start < 0:
        raise ValueError("JSON is not an object")
    data, _end = json.JSONDecoder().raw_decode(text, start)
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
    chosen = models.for_title(title, model)
    try:
        return _chat(chosen, system=system, user=user, temperature=temperature, timeout=timeout, title=title)
    except HTTPException as exc:
        fallback = models.for_task("fallback")
        if not _region_blocked(str(exc.detail)) or fallback == chosen:
            raise
        return _chat(fallback, system=system, user=user, temperature=temperature, timeout=timeout, title=title)


def _chat(
    model: str,
    *,
    system: str,
    user: str | list[dict[str, Any]],
    temperature: float,
    timeout: int,
    title: str,
) -> dict[str, Any]:
    try:
        response = requests.post(
            config.OPENROUTER_URL,
            headers=config.openrouter_headers(title=title),
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "temperature": temperature,
                "response_format": {"type": "json_object"},
            },
            timeout=timeout,
        )
        if response.status_code >= 400:
            raise HTTPException(status_code=502, detail=_error_detail(response))
        payload = response.json()
        content = payload["choices"][0]["message"]["content"]
        data = _parse_json_object(content)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"OpenRouter: {exc}") from exc
    return data


def _error_detail(response: requests.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        payload = {}
    error = payload.get("error") if isinstance(payload, dict) else None
    if isinstance(error, dict) and str(error.get("message") or "").strip():
        return f"OpenRouter: {str(error.get('message')).strip()}"
    return f"OpenRouter: {response.status_code} {response.reason}".strip()


def _region_blocked(detail: str) -> bool:
    low = detail.casefold()
    return any(
        marker in low
        for marker in (
            "country, region, or territory not supported",
            "not available in your region",
            "unsupported_country",
        )
    )

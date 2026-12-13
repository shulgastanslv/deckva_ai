"""Model Gateway: Deckva modelId → OpenRouter. Без Ollama / BYOK / локальных весов."""

from __future__ import annotations

import asyncio
import json
import os
import random
import re
from typing import Any

import httpx

from app.catalog import get_model

OPENROUTER_BASE = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
DEFAULT_TIMEOUT = float(os.getenv("OPENROUTER_TIMEOUT", "280"))
DEFAULT_MODEL_ID = os.getenv("DECKVA_DEFAULT_MODEL_ID", "gemini-flash")
LLM_MAX_RETRIES = max(0, int(os.getenv("OPENROUTER_MAX_RETRIES", "4")))
LLM_RETRY_BASE_SEC = float(os.getenv("OPENROUTER_RETRY_BASE_SEC", "1.25"))



def openrouter_api_key() -> str:
    return (os.getenv("OPENROUTER_API_KEY") or "").strip()


def require_api_key() -> str:
    key = openrouter_api_key()
    if not key:
        raise RuntimeError(
            "OPENROUTER_API_KEY не задан. Все LLM-вызовы идут только через OpenRouter."
        )
    return key


def extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)``
        text = re.sub(r"\s*```$", "", text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        if start < 0:
            raise RuntimeError(f"Ответ не JSON: {text[:200]!r}")
        try:
            data, _ = json.JSONDecoder().raw_decode(text[start:])
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Ответ не JSON: {text[:200]!r}") from exc
    if not isinstance(data, dict):
        raise RuntimeError("JSON-ответ должен быть объектом.")
    return data


def _stringify_content(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict):
                parts.append(
                    str(part.get("text") or part.get("content") or part.get("reasoning") or "")
                )
        return "\n".join(part.strip() for part in parts if part and part.strip()).strip()
    return ""


def _message_candidates(message: dict[str, Any]) -> list[str]:
    found: list[str] = []
    for key in ("content", "reasoning", "reasoning_content"):
        text = _stringify_content(message.get(key))
        if text:
            found.append(text)
    details = message.get("reasoning_details")
    if isinstance(details, list):
        chunks: list[str] = []
        for item in details:
            if isinstance(item, str):
                chunks.append(item)
            elif isinstance(item, dict):
                chunks.append(str(item.get("text") or item.get("summary") or item.get("content") or ""))
        joined = "\n".join(chunk.strip() for chunk in chunks if chunk and chunk.strip()).strip()
        if joined:
            found.append(joined)
    return found


def _choose_text(candidates: list[str], *, as_json: bool) -> str:
    if as_json:
        for text in candidates:
            if "{" in text and "}" in text:
                return text
    for text in candidates:
        if text.strip():
            return text.strip()
    return ""


def resolve_slug(model_id: str | None = None) -> tuple[str, str]:
    mid = model_id or DEFAULT_MODEL_ID
    model = get_model(mid)
    return model.model_id, model.open_router_slug


def _retry_delay_sec(attempt: int, resp: httpx.Response | None = None) -> float:
    """Backoff for 429/5xx. Honors Retry-After when present."""
    if resp is not None:
        raw = (resp.headers.get("Retry-After") or "").strip()
        if raw:
            try:
                return max(0.5, min(60.0, float(raw)))
            except ValueError:
                pass
    # attempt 0 → ~1.25s, then 2.5, 5, 10… + jitter
    base = LLM_RETRY_BASE_SEC * (2**attempt)
    jitter = random.uniform(0.0, 0.35 * base)
    return min(45.0, base + jitter)


async def chat(
    *,
    system: str,
    user: str,
    as_json: bool = True,
    temperature: float = 0.85,
    top_p: float = 0.92,
    max_tokens: int = 4096,
    model_id: str | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> str:
    key = require_api_key()
    resolved_id, slug = resolve_slug(model_id)
    payload: dict[str, Any] = {
        "model": slug,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temperature,
        "top_p": top_p,
        "max_tokens": max_tokens,
    }
    if as_json:
        payload["response_format"] = {"type": "json_object"}

    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "HTTP-Referer": os.getenv("OPENROUTER_HTTP_REFERER", "https://deckva.app"),
        "X-Title": os.getenv("OPENROUTER_APP_TITLE", "Deckva CORA"),
    }

    use_json_mode = as_json
    use_reasoning = True
    boosted = False
    read_timeout = max(60.0, float(timeout))
    last_status = 0
    request_timeout = httpx.Timeout(read_timeout, connect=20.0)

    async with httpx.AsyncClient(base_url=OPENROUTER_BASE, timeout=request_timeout) as client:
        attempt = 0
        while attempt <= LLM_MAX_RETRIES:
            body = dict(payload)
            body["max_tokens"] = min(8192, max_tokens * (2 if boosted else 1))
            if use_json_mode:
                body["response_format"] = {"type": "json_object"}
            else:
                body.pop("response_format", None)
            # Low effort keeps thinking models from burning the whole budget
            # before they write the answer. The read timeout still waits if they do.
            if use_reasoning:
                body["reasoning"] = {"effort": "minimal" if boosted else "low"}
            else:
                body.pop("reasoning", None)

            this_read = read_timeout if use_reasoning else min(120.0, read_timeout)
            try:
                resp = await client.post(
                    "/chat/completions",
                    json=body,
                    headers=headers,
                    timeout=httpx.Timeout(this_read, connect=20.0),
                )
            except httpx.ConnectError as exc:
                if attempt < LLM_MAX_RETRIES:
                    attempt += 1
                    await asyncio.sleep(_retry_delay_sec(attempt))
                    continue
                raise RuntimeError("OpenRouter недоступен (connect error).") from exc
            except httpx.ConnectTimeout as exc:
                if attempt < LLM_MAX_RETRIES:
                    attempt += 1
                    await asyncio.sleep(_retry_delay_sec(attempt))
                    continue
                raise RuntimeError("OpenRouter недоступен (connect timeout).") from exc
            except (httpx.ReadTimeout, httpx.TimeoutException) as exc:
                # Still thinking after the long read. One more try, without a reasoning budget.
                if use_reasoning:
                    use_reasoning = False
                    boosted = True
                    continue
                raise RuntimeError(
                    "Модель долго размышляла и не успела вернуть текст. Повтори запрос."
                ) from exc

            last_status = resp.status_code
            err_text = resp.text[:400].lower()
            if resp.status_code == 400 and use_reasoning and "reasoning" in err_text:
                use_reasoning = False
                continue
            if resp.status_code == 400 and use_json_mode and (
                "response_format" in err_text or "json" in err_text
            ):
                use_json_mode = False
                continue

            if resp.status_code in {429, 500, 502, 503, 504}:
                if attempt < LLM_MAX_RETRIES:
                    attempt += 1
                    await asyncio.sleep(_retry_delay_sec(attempt, resp))
                    continue
                if resp.status_code == 429:
                    raise RuntimeError(
                        "OpenRouter 429: rate limit после повторов. Подожди и попробуй снова."
                    )
                raise RuntimeError(f"OpenRouter {resp.status_code}: upstream error после повторов.")

            if resp.status_code >= 400:
                raise RuntimeError(
                    f"OpenRouter {resp.status_code} ({resolved_id}/{slug}): {resp.text[:300]}"
                )

            data = resp.json()
            try:
                choice = data["choices"][0]
                message_obj = choice["message"]
            except (KeyError, IndexError, TypeError) as exc:
                raise RuntimeError(f"Пустой/битый ответ OpenRouter: {data}") from exc

            if not isinstance(message_obj, dict):
                message_obj = {}
            text = _choose_text(_message_candidates(message_obj), as_json=as_json)
            if text:
                return text

            finish = choice.get("finish_reason") or choice.get("native_finish_reason")
            model_name = data.get("model") or slug
            if not boosted or finish == "length":
                # Reasoning ate the token budget, or content arrived empty.
                # Retry once with a larger budget and reasoning turned down.
                if not boosted:
                    boosted = True
                    use_reasoning = False
                    continue
            raise RuntimeError(
                f"Пустой ответ OpenRouter ({model_name}, finish={finish or 'unknown'}). "
                "Модель не вернула текст."
            )

    raise RuntimeError(f"OpenRouter {last_status or 'error'}: исчерпаны повторы.")


async def chat_json(**kwargs: Any) -> dict[str, Any]:
    return extract_json(await chat(as_json=True, **kwargs))


async def complete(
    *,
    model_id: str,
    messages: list[dict[str, str]],
    response_format: str | None = "carousel_v1",
    temperature: float = 0.7,
    max_tokens: int = 2800,
) -> dict[str, Any]:
    system = ""
    user_parts: list[str] = []
    for m in messages:
        role = m.get("role", "user")
        content = m.get("content", "")
        if role == "system":
            system = content if not system else f"{system}\n{content}"
        else:
            user_parts.append(content)
    user = "\n\n".join(user_parts) if user_parts else ""
    as_json = response_format is not None
    text = await chat(
        system=system or "You are a helpful assistant. Return JSON only.",
        user=user,
        as_json=as_json,
        temperature=temperature,
        max_tokens=max_tokens,
        model_id=model_id,
    )
    result: dict[str, Any] = {
        "modelId": model_id,
        "format": response_format,
        "provider": "openrouter",
    }
    if as_json:
        result["json"] = extract_json(text)
    else:
        result["text"] = text
    return result


async def health() -> dict[str, Any]:
    if not openrouter_api_key():
        return {
            "ok": False,
            "provider": "openrouter",
            "error": "OPENROUTER_API_KEY missing",
        }
    key = openrouter_api_key()
    async with httpx.AsyncClient(base_url=OPENROUTER_BASE, timeout=8.0) as client:
        try:
            resp = await client.get("/models", headers={"Authorization": f"Bearer {key}"})
            if resp.status_code >= 400:
                return {
                    "ok": False,
                    "provider": "openrouter",
                    "status": resp.status_code,
                    "error": resp.text[:200],
                }
            return {
                "ok": True,
                "provider": "openrouter",
                "models_visible": len(resp.json().get("data", [])),
            }
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "provider": "openrouter", "error": str(exc)}

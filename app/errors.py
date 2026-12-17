# -*- coding: utf-8 -*-
"""Единая система ошибок API: код + этап + понятное сообщение для журнала и клиента."""
from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Доменная ошибка с машинным кодом и человекочитаемым описанием."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        stage: str,
        status_code: int = 400,
        hint: str | None = None,
        details: dict[str, Any] | None = None,
        cause: BaseException | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.stage = stage
        self.status_code = status_code
        self.hint = hint
        self.details = details or {}
        self.cause = cause

    def to_dict(self, *, request_id: str | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "ok": False,
            "error": {
                "code": self.code,
                "stage": self.stage,
                "message": self.message,
                "status": self.status_code,
            },
        }
        if self.hint:
            payload["error"]["hint"] = self.hint
        if self.details:
            payload["error"]["details"] = self.details
        if request_id:
            payload["error"]["request_id"] = request_id
        if self.cause is not None:
            payload["error"]["cause"] = f"{type(self.cause).__name__}: {self.cause}"
        return payload

    def log_fields(self) -> dict[str, Any]:
        fields: dict[str, Any] = {
            "code": self.code,
            "stage": self.stage,
            "status": self.status_code,
            "message": self.message,
        }
        if self.hint:
            fields["hint"] = self.hint
        if self.details:
            fields["details"] = self.details
        if self.cause is not None:
            fields["cause"] = f"{type(self.cause).__name__}: {self.cause}"
        return fields


# --- фабрики частых ошибок -------------------------------------------------

def bad_request(code: str, message: str, *, stage: str, hint: str | None = None, **details: Any) -> AppError:
    return AppError(code, message, stage=stage, status_code=422, hint=hint, details=details or None)


def not_found(code: str, message: str, *, stage: str, hint: str | None = None, **details: Any) -> AppError:
    return AppError(code, message, stage=stage, status_code=404, hint=hint, details=details or None)


def upstream(
    code: str,
    message: str,
    *,
    stage: str,
    status_code: int = 502,
    hint: str | None = None,
    cause: BaseException | None = None,
    **details: Any,
) -> AppError:
    return AppError(
        code,
        message,
        stage=stage,
        status_code=status_code,
        hint=hint,
        details=details or None,
        cause=cause,
    )


def internal(
    code: str,
    message: str,
    *,
    stage: str,
    hint: str | None = None,
    cause: BaseException | None = None,
    **details: Any,
) -> AppError:
    return AppError(
        code,
        message,
        stage=stage,
        status_code=500,
        hint=hint,
        details=details or None,
        cause=cause,
    )


def _as_dict(value: Any) -> dict[str, Any] | None:
    return value if isinstance(value, dict) else None


def _first_str(*values: Any) -> str | None:
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _parse_jsonish(raw: str) -> Any | None:
    """Parse JSON, including provider blobs that use single quotes."""
    import json

    text = (raw or "").strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except Exception:  # noqa: BLE001
        pass
    # Google / OpenRouter sometimes embed Python-ish dicts with single quotes.
    try:
        return json.loads(text.replace("'", '"'))
    except Exception:  # noqa: BLE001
        return None


def _message_from_payload(payload: Any, *, depth: int = 0) -> str | None:
    """Pull the most specific human message from OpenRouter / provider JSON."""
    if depth > 4:
        return None
    if isinstance(payload, str):
        nested = _parse_jsonish(payload)
        if nested is not None:
            return _message_from_payload(nested, depth=depth + 1)
        return payload.strip() or None

    root = _as_dict(payload)
    if root is None:
        return None

    err = _as_dict(root.get("error")) or root
    meta = _as_dict(err.get("metadata")) or {}

    nested = _message_from_payload(meta.get("raw"), depth=depth + 1)
    if nested:
        return nested

    return _first_str(
        err.get("message"),
        root.get("message"),
        err.get("detail"),
        root.get("detail"),
    )


def _hint_for_upstream(message: str | None, *, status: int, service: str) -> str | None:
    text = (message or "").lower()
    if "location is not supported" in text or "failed_precondition" in text:
        return (
            "Провайдер блокирует запросы из текущего региона. "
            "Смените модель/провайдера в OPENROUTER_MODEL или используйте VPN/другой endpoint."
        )
    if status in (401, 403):
        return f"Проверьте токен/ключ для {service} в .env."
    if status == 429:
        return f"{service} ограничил частоту запросов — подождите и повторите."
    if status == 400 and message:
        return f"Исправьте запрос или смените модель для {service}."
    return None


def from_http_error(
    exc: BaseException,
    *,
    stage: str,
    service: str,
) -> AppError:
    """Превращает requests/HTTP сбой во внешнюю ошибку с понятным текстом."""
    import json
    import requests

    if isinstance(exc, requests.Timeout):
        return upstream(
            f"{service.upper()}_TIMEOUT",
            f"Сервис {service} не ответил вовремя.",
            stage=stage,
            status_code=504,
            hint="Повторите запрос позже или увеличьте timeout.",
            cause=exc,
            service=service,
        )
    if isinstance(exc, requests.ConnectionError):
        return upstream(
            f"{service.upper()}_CONNECTION",
            f"Не удалось подключиться к {service}.",
            stage=stage,
            hint="Проверьте сеть, DNS и доступность API.",
            cause=exc,
            service=service,
        )
    if isinstance(exc, requests.HTTPError):
        resp = exc.response
        status = int(resp.status_code) if resp is not None else 502
        body_preview = ""
        parsed: Any | None = None
        if resp is not None:
            try:
                body_preview = (resp.text or "")[:800]
            except Exception:  # noqa: BLE001
                body_preview = ""
            try:
                parsed = resp.json()
            except Exception:  # noqa: BLE001
                parsed = _parse_jsonish(body_preview)

        provider_message = _message_from_payload(parsed) or _message_from_payload(body_preview)
        message = provider_message or f"{service} вернул HTTP {status}."
        mapped = 502 if status >= 500 else (401 if status in (401, 403) else 502)
        if status == 429:
            mapped = 429
        elif status == 400:
            mapped = 502
        code = f"{service.upper()}_HTTP_{status}"
        hint = _hint_for_upstream(provider_message, status=status, service=service)
        details: dict[str, Any] = {
            "service": service,
            "upstream_status": status,
            "upstream_body": body_preview or None,
        }
        meta = None
        root = _as_dict(parsed)
        if root:
            err = _as_dict(root.get("error"))
            if err:
                meta = _as_dict(err.get("metadata"))
        if meta and meta.get("provider_name"):
            details["provider"] = meta.get("provider_name")
        return upstream(
            code,
            message,
            stage=stage,
            status_code=mapped,
            hint=hint,
            cause=exc,
            **details,
        )

    if isinstance(exc, json.JSONDecodeError):
        return upstream(
            f"{service.upper()}_BAD_JSON",
            f"{service} вернул ответ, который нельзя разобрать как JSON.",
            stage=stage,
            hint="Посмотрите cause в журнале — там фрагмент ответа.",
            cause=exc,
            service=service,
        )
    return upstream(
        f"{service.upper()}_FAILED",
        f"Сбой при обращении к {service}: {exc}",
        stage=stage,
        cause=exc,
        service=service,
    )

"""OpenRouter image / video generation (low-cost standard models)."""
from __future__ import annotations

from typing import Any

import requests

import config
import journal
from errors import AppError, bad_request, from_http_error, upstream

OPENROUTER_BASE = config.OPENROUTER_BASE
DEFAULT_IMAGE_MODEL = config.OPENROUTER_IMAGE_MODEL
DEFAULT_VIDEO_MODEL = config.OPENROUTER_VIDEO_MODEL

KNOWN_IMAGE_MODELS = (
    "black-forest-labs/flux.2-klein-4b",
    "black-forest-labs/flux-3-image-klein",
    "openai/gpt-image-2",
    "sourceful/riverflow-v2.5-fast",
    "bytedance-seed/seedream-5-0-lite",
)

KNOWN_VIDEO_MODELS = (
    "alibaba/happywan",
    "alibaba/happywan-prime",
    "minimax/hailuo-3-max",
    "tbc/mischief-1",
    "heygen/heygen-video-1",
    "x-ai/grok-imagine-video-1.5-lite",
    "bytedance/seedance-2.5-flash",
)


def _headers() -> dict[str, str]:
    return config.openrouter_headers(title="deckva-media")


def list_image_models() -> list[dict[str, Any]]:
    try:
        r = requests.get(
            f"{OPENROUTER_BASE}/images/models",
            headers=_headers(),
            timeout=45,
        )
        r.raise_for_status()
        return r.json().get("data") or []
    except Exception as exc:  # noqa: BLE001
        raise from_http_error(exc, stage="media.images.models", service="openrouter") from exc


def list_video_models() -> list[dict[str, Any]]:
    try:
        r = requests.get(
            f"{OPENROUTER_BASE}/videos/models",
            headers=_headers(),
            timeout=45,
        )
        r.raise_for_status()
        return r.json().get("data") or []
    except Exception as exc:  # noqa: BLE001
        raise from_http_error(exc, stage="media.videos.models", service="openrouter") from exc


def generate_image(
    prompt: str,
    *,
    model: str | None = None,
    aspect_ratio: str = "3:4",
    resolution: str | None = None,
    n: int = 1,
    response_format: str = "url",
) -> dict[str, Any]:
    prompt = (prompt or "").strip()
    if not prompt:
        raise bad_request(
            "PROMPT_EMPTY",
            "prompt не задан.",
            stage="media.images.validate",
            hint="Передайте непустой prompt.",
        )
    model = (model or DEFAULT_IMAGE_MODEL).strip()
    body: dict[str, Any] = {
        "model": model,
        "prompt": prompt,
        "aspect_ratio": aspect_ratio,
        "n": max(1, min(n, 4)),
        "response_format": response_format,
    }
    if resolution:
        body["resolution"] = resolution

    try:
        r = requests.post(
            f"{OPENROUTER_BASE}/images",
            headers=_headers(),
            json=body,
            timeout=180,
        )
        r.raise_for_status()
        payload = r.json()
    except Exception as exc:  # noqa: BLE001
        raise from_http_error(exc, stage="media.images.generate", service="openrouter") from exc

    images = payload.get("data")
    if not isinstance(images, list) or not images:
        raise upstream(
            "OPENROUTER_IMAGE_EMPTY",
            "OpenRouter не вернул изображения.",
            stage="media.images.generate",
            service="openrouter",
            details={"model": model},
        )

    journal.info("media_image_ok", stage="media.images.generate", model=model, count=len(images))
    return {
        "kind": "image",
        "model": model,
        "prompt": prompt,
        "images": images,
        "usage": payload.get("usage"),
        "id": payload.get("id"),
    }


def submit_video(
    prompt: str,
    *,
    model: str | None = None,
    duration: int | None = 5,
    resolution: str = "480p",
    aspect_ratio: str = "9:16",
) -> dict[str, Any]:
    prompt = (prompt or "").strip()
    if not prompt:
        raise bad_request(
            "PROMPT_EMPTY",
            "prompt не задан.",
            stage="media.videos.validate",
            hint="Передайте непустой prompt.",
        )
    model = (model or DEFAULT_VIDEO_MODEL).strip()
    body: dict[str, Any] = {
        "model": model,
        "prompt": prompt,
        "resolution": resolution,
        "aspect_ratio": aspect_ratio,
    }
    if duration is not None:
        body["duration"] = duration

    try:
        r = requests.post(
            f"{OPENROUTER_BASE}/videos",
            headers=_headers(),
            json=body,
            timeout=60,
        )
        if r.status_code not in (200, 202):
            r.raise_for_status()
        payload = r.json()
    except Exception as exc:  # noqa: BLE001
        raise from_http_error(exc, stage="media.videos.submit", service="openrouter") from exc

    job_id = payload.get("id")
    if not job_id:
        raise upstream(
            "OPENROUTER_VIDEO_BAD_SHAPE",
            "OpenRouter не вернул id видео-задачи.",
            stage="media.videos.submit",
            service="openrouter",
            details={"model": model, "keys": list(payload.keys())[:20]},
        )

    journal.info("media_video_submitted", stage="media.videos.submit", model=model, job_id=job_id)
    return {
        "kind": "video",
        "status": payload.get("status") or "pending",
        "model": model,
        "prompt": prompt,
        "job_id": job_id,
        "polling_url": payload.get("polling_url"),
        "raw": payload,
    }


def poll_video(job_id: str, *, polling_url: str | None = None) -> dict[str, Any]:
    job_id = (job_id or "").strip()
    if not job_id:
        raise bad_request(
            "JOB_ID_EMPTY",
            "job_id не задан.",
            stage="media.videos.poll",
        )
    url = (polling_url or "").strip() or f"{OPENROUTER_BASE}/videos/{job_id}"
    try:
        r = requests.get(url, headers=_headers(), timeout=60)
        r.raise_for_status()
        payload = r.json()
    except Exception as exc:  # noqa: BLE001
        raise from_http_error(exc, stage="media.videos.poll", service="openrouter") from exc

    return {
        "kind": "video",
        "job_id": job_id,
        "status": payload.get("status"),
        "progress": payload.get("progress"),
        "unsigned_urls": payload.get("unsigned_urls"),
        "urls": payload.get("urls"),
        "error": payload.get("error"),
        "raw": payload,
    }


def generate_media(
    prompt: str,
    *,
    kind: str = "image",
    model: str | None = None,
    aspect_ratio: str | None = None,
    resolution: str | None = None,
    duration: int | None = None,
    n: int = 1,
) -> dict[str, Any]:
    kind = (kind or "image").strip().lower()
    if kind == "image":
        return generate_image(
            prompt,
            model=model,
            aspect_ratio=aspect_ratio or "3:4",
            resolution=resolution,
            n=n,
        )
    if kind == "video":
        return submit_video(
            prompt,
            model=model,
            duration=duration if duration is not None else 5,
            resolution=resolution or "480p",
            aspect_ratio=aspect_ratio or "9:16",
        )
    raise bad_request(
        "KIND_INVALID",
        "kind должен быть 'image' или 'video'.",
        stage="media.validate",
        details={"kind": kind},
    )


def cheap_catalog() -> dict[str, Any]:
    return {
        "defaults": {"image": DEFAULT_IMAGE_MODEL, "video": DEFAULT_VIDEO_MODEL},
        "image_models": list(KNOWN_IMAGE_MODELS),
        "video_models": list(KNOWN_VIDEO_MODELS),
        "notes": {
            "image": "POST /media → kind=image → OpenRouter POST /images",
            "video": "POST /media → kind=video → async; poll GET /media/video/{job_id}",
        },
    }

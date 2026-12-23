from __future__ import annotations

from typing import Any

import requests
from fastapi import HTTPException

import config

OPENROUTER_BASE = config.OPENROUTER_BASE
DEFAULT_IMAGE_MODEL = config.OPENROUTER_IMAGE_MODEL
DEFAULT_VIDEO_MODEL = config.OPENROUTER_VIDEO_MODEL

KNOWN_IMAGE_MODELS = (
    "google/gemini-nano-banana-3",
    "google/gemini-nano-banana-2.1",
    "google/gemini-3.1-flash-image",
    "openai/gpt-image-2.6-flare",
    "openai/gpt-image-2.6-sunburst",
    "black-forest-labs/flux-3-image",
    "bytedance-seed/seedream-5-5",
)

KNOWN_VIDEO_MODELS = (
    "bytedance/seedance-2.6",
    "bytedance/seedance-2.6-flash",
    "bytedance/seedance-2.5",
    "bytedance/seedance-2.5-flash",
    "meta/muse-video-2",
    "google/veo-3.1",
    "google/veo-3.1-fast",
    "google/veo-3.1-lite",
    "alibaba/wan-3.0",
    "alibaba/wan-3.0-prime",
    "google/gemini-omni-1.2-flash",
    "x-ai/grok-imagine-video-1.5-lite",
)

VIDEO_CAPS: dict[str, dict[str, Any]] = {
    "bytedance/seedance-2.6": {
        "resolutions": ("720p", "1080p", "4K"),
        "durations": tuple(range(4, 31)),
        "aspects": ("16:9", "4:3", "1:1", "3:4", "9:16", "21:9"),
        "default_resolution": "720p",
        "default_duration": 5,
    },
    "bytedance/seedance-2.6-flash": {
        "resolutions": ("720p", "1080p"),
        "durations": tuple(range(4, 31)),
        "aspects": ("16:9", "4:3", "1:1", "3:4", "9:16", "21:9"),
        "default_resolution": "720p",
        "default_duration": 5,
    },
    "bytedance/seedance-2.5": {
        "resolutions": ("480p", "720p", "1080p"),
        "durations": tuple(range(4, 31)),
        "aspects": ("16:9", "4:3", "1:1", "3:4", "9:16", "21:9"),
        "default_resolution": "720p",
        "default_duration": 5,
    },
    "meta/muse-video-2": {
        "resolutions": ("720p",),
        "durations": tuple(range(4, 31)),
        "aspects": ("16:9", "9:16", "1:1", "4:3", "3:4", "21:9"),
        "default_resolution": "720p",
        "default_duration": 5,
        "audio_required": True,
    },
    "google/veo-3.1": {
        "resolutions": ("720p", "1080p", "4K"),
        "durations": (4, 6, 8),
        "aspects": ("16:9", "9:16"),
        "default_resolution": "1080p",
        "default_duration": 8,
    },
    "alibaba/wan-3.0": {
        "resolutions": ("480p", "720p", "1080p"),
        "durations": tuple(range(2, 31)),
        "aspects": ("16:9", "4:3", "1:1", "3:4", "9:16", "21:9"),
        "default_resolution": "720p",
        "default_duration": 5,
    },
    "bytedance/seedance-2.5-flash": {
        "resolutions": ("480p", "720p"),
        "durations": tuple(range(4, 31)),
        "aspects": ("16:9", "4:3", "1:1", "3:4", "9:16", "21:9"),
        "default_resolution": "480p",
        "default_duration": 5,
    },
    "bytedance/seedance-2.0-fast": {
        "resolutions": ("480p", "720p"),
        "durations": tuple(range(4, 16)),
        "aspects": ("1:1", "3:4", "9:16", "4:3", "16:9", "21:9"),
        "default_resolution": "480p",
        "default_duration": 5,
    },
    "google/gemini-omni-1.2-flash": {
        "resolutions": ("360p", "720p", "1080p", "4K"),
        "durations": tuple(range(3, 16)),
        "aspects": ("16:9", "9:16"),
        "default_resolution": "360p",
        "default_duration": 5,
    },
    "google/veo-3.1-fast": {
        "resolutions": ("720p", "1080p", "4K"),
        "durations": (4, 6, 8),
        "aspects": ("16:9", "9:16"),
        "default_resolution": "720p",
        "default_duration": 4,
    },
    "google/veo-3.1-lite": {
        "resolutions": ("720p", "1080p"),
        "durations": (4, 6, 8),
        "aspects": ("16:9", "9:16"),
        "default_resolution": "720p",
        "default_duration": 4,
    },
    "x-ai/grok-imagine-video-1.5-lite": {
        "resolutions": ("480p", "720p", "1080p"),
        "durations": tuple(range(1, 16)),
        "aspects": ("16:9", "9:16", "1:1", "4:3", "3:4"),
        "default_resolution": "480p",
        "default_duration": 5,
    },
    "alibaba/wan-3.0-prime": {
        "resolutions": ("480p", "720p", "1080p"),
        "durations": tuple(range(2, 31)),
        "aspects": ("16:9", "4:3", "1:1", "3:4", "9:16", "21:9"),
        "default_resolution": "480p",
        "default_duration": 5,
    },
}


def _headers() -> dict[str, str]:
    return config.openrouter_headers(title="deckva-media")


def _nearest(value: int, allowed: tuple[int, ...]) -> int:
    return min(allowed, key=lambda item: abs(item - value))


def _resolve_video_model(model: str | None) -> str:
    requested = (model or DEFAULT_VIDEO_MODEL).strip()
    if requested in KNOWN_VIDEO_MODELS:
        return requested
    return DEFAULT_VIDEO_MODEL if DEFAULT_VIDEO_MODEL in KNOWN_VIDEO_MODELS else KNOWN_VIDEO_MODELS[0]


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
        raise HTTPException(status_code=502, detail=f"OpenRouter: {exc}") from exc


def list_video_models() -> list[dict[str, Any]]:
    try:
        r = requests.get(
            f"{OPENROUTER_BASE}/videos/models",
            headers=_headers(),
            timeout=45,
        )
        r.raise_for_status()
        data = r.json().get("data") or []
        allowed = set(KNOWN_VIDEO_MODELS)
        return [item for item in data if isinstance(item, dict) and item.get("id") in allowed]
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"OpenRouter: {exc}") from exc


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
        raise HTTPException(status_code=400, detail="prompt не задан.")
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
        raise HTTPException(status_code=502, detail=f"OpenRouter: {exc}") from exc

    images = payload.get("data")
    if not isinstance(images, list) or not images:
        raise HTTPException(status_code=502, detail="OpenRouter не вернул изображения.")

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
        raise HTTPException(status_code=400, detail="prompt не задан.")
    model = _resolve_video_model(model)
    caps = VIDEO_CAPS.get(model) or VIDEO_CAPS[KNOWN_VIDEO_MODELS[0]]

    if resolution not in caps["resolutions"]:
        resolution = str(caps["default_resolution"])
    if aspect_ratio not in caps["aspects"]:
        aspect_ratio = "9:16" if "9:16" in caps["aspects"] else caps["aspects"][0]
    duration_in = duration if duration is not None else int(caps["default_duration"])
    duration_out = _nearest(int(duration_in), tuple(caps["durations"]))

    body: dict[str, Any] = {
        "model": model,
        "prompt": prompt,
        "resolution": resolution,
        "aspect_ratio": aspect_ratio,
        "duration": duration_out,
        "generate_audio": bool(caps.get("audio_required")),
    }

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
        raise HTTPException(status_code=502, detail=f"OpenRouter: {exc}") from exc

    job_id = payload.get("id")
    if not job_id:
        raise HTTPException(status_code=502, detail="OpenRouter не вернул id видео-задачи.")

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
        raise HTTPException(status_code=400, detail="job_id не задан.")
    url = (polling_url or "").strip() or f"{OPENROUTER_BASE}/videos/{job_id}"
    try:
        r = requests.get(url, headers=_headers(), timeout=60)
        r.raise_for_status()
        payload = r.json()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"OpenRouter: {exc}") from exc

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
    raise HTTPException(status_code=400, detail="kind должен быть 'image' или 'video'.")


def cheap_catalog() -> dict[str, Any]:
    return {
        "defaults": {"image": DEFAULT_IMAGE_MODEL, "video": DEFAULT_VIDEO_MODEL},
        "image_models": list(KNOWN_IMAGE_MODELS),
        "video_models": list(KNOWN_VIDEO_MODELS),
        "notes": {
            "image": "POST /media → kind=image → OpenRouter POST /images",
            "video": "POST /media → kind=video → fast models only; poll GET /media/video/{job_id}",
        },
    }

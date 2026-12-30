from __future__ import annotations

import logging
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import requests
from fastapi import HTTPException

import config

OPENROUTER_BASE = config.OPENROUTER_BASE
DEFAULT_IMAGE_MODEL = config.for_task("image")
DEFAULT_VIDEO_MODEL = config.for_task("video")
FALLBACK_IMAGE_MODEL = config.for_task("image_fast")

KNOWN_IMAGE_MODELS = (
    "black-forest-labs/flux-3-image-klein",
    "black-forest-labs/flux.2-klein-4b",
    "black-forest-labs/flux-3-image",
    "qwen/qwen-image-2.1-turbo",
)
_NO_RESOLUTION = frozenset({
    "black-forest-labs/flux.2-klein-4b",
    "black-forest-labs/flux.2-pro",
    "black-forest-labs/flux.2-flex",
    "black-forest-labs/flux.2-max",
    "openai/gpt-image-2",
})
_PNG_MODELS = frozenset({
    "black-forest-labs/flux-3-image-klein",
    "black-forest-labs/flux-3-image",
    "black-forest-labs/flux.2-klein-4b",
})

KNOWN_VIDEO_MODELS = (
    "bytedance/seedance-2.6",
    "bytedance/seedance-2.6-flash",
    "bytedance/seedance-2.5",
    "bytedance/seedance-2.5-flash",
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
    "bytedance/seedance-2.5-flash": {
        "resolutions": ("480p", "720p"),
        "durations": tuple(range(4, 31)),
        "aspects": ("16:9", "4:3", "1:1", "3:4", "9:16", "21:9"),
        "default_resolution": "480p",
        "default_duration": 5,
    },
}


def _headers() -> dict[str, str]:
    return config.openrouter_headers(title="deckva-media")


def _error_detail(response: requests.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        payload = {}
    error = payload.get("error") if isinstance(payload, dict) else None
    if isinstance(error, dict):
        message = str(error.get("message") or "").strip()
        metadata = error.get("metadata") if isinstance(error.get("metadata"), dict) else {}
        source = str(metadata.get("limit_source") or "").strip()
        if message and source:
            return f"OpenRouter: {message} ({source})"
        if message:
            return f"OpenRouter: {message}"
    reason = str(response.reason or "").strip()
    return f"OpenRouter: {response.status_code} {reason}".strip()


def _raise_for_openrouter(response: requests.Response) -> None:
    if response.status_code < 400:
        return
    raise HTTPException(status_code=502, detail=_error_detail(response))


def _nearest(value: int, allowed: tuple[int, ...]) -> int:
    return min(allowed, key=lambda item: abs(item - value))


def _resolve_video_model(model: str | None) -> str:
    requested = (model or DEFAULT_VIDEO_MODEL).strip()
    if requested in KNOWN_VIDEO_MODELS:
        return requested
    return DEFAULT_VIDEO_MODEL if DEFAULT_VIDEO_MODEL in KNOWN_VIDEO_MODELS else KNOWN_VIDEO_MODELS[0]


def generate_image(
    prompt: str,
    *,
    model: str | None = None,
    aspect_ratio: str = "3:4",
    resolution: str | None = None,
    n: int = 1,
    response_format: str = "url",
    references: list[str] | None = None,
    quality: str | None = None,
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
    if resolution and model not in _NO_RESOLUTION:
        body["resolution"] = resolution
    if quality:
        body["quality"] = quality
    if model in _PNG_MODELS:
        body["output_format"] = "png"
    refs = [
        {"type": "image_url", "image_url": {"url": item}}
        for item in (references or [])
        if isinstance(item, str) and item.strip()
    ][:8]
    if refs:
        body["input_references"] = refs

    try:
        payload = _post_image(body)
    except HTTPException as exc:
        fallback = FALLBACK_IMAGE_MODEL
        if not _region_blocked(str(exc.detail)) or fallback == model:
            raise
        retry = dict(body)
        retry["model"] = fallback
        retry.pop("quality", None)
        if fallback in _NO_RESOLUTION:
            retry.pop("resolution", None)
        elif resolution:
            retry["resolution"] = resolution
        if fallback in _PNG_MODELS:
            retry["output_format"] = "png"
        else:
            retry.pop("output_format", None)
        payload = _post_image(retry)
        model = fallback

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


def _post_image(body: dict[str, Any]) -> dict[str, Any]:
    try:
        response = requests.post(
            f"{OPENROUTER_BASE}/images",
            headers=_headers(),
            json=body,
            timeout=300,
        )
        _raise_for_openrouter(response)
        payload = response.json()
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"OpenRouter: {exc}") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=502, detail="OpenRouter не вернул изображения.")
    return payload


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
            _raise_for_openrouter(r)
        payload = r.json()
    except HTTPException:
        raise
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
        _raise_for_openrouter(r)
        payload = r.json()
    except HTTPException:
        raise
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
            resolution=resolution or "720p",
            aspect_ratio=aspect_ratio or "9:16",
        )
    raise HTTPException(status_code=400, detail="kind должен быть 'image' или 'video'.")


def cheap_catalog() -> dict[str, Any]:
    return {
        "defaults": {"image": DEFAULT_IMAGE_MODEL, "video": DEFAULT_VIDEO_MODEL},
        "image_models": list(KNOWN_IMAGE_MODELS),
        "video_models": list(KNOWN_VIDEO_MODELS),
        "notes": {
            "image": "POST /media → kind=image → FLUX Klein via OpenRouter POST /images",
            "video": "POST /media → kind=video → Seedance; poll GET /media/video/{job_id}",
        },
    }


_LOG = logging.getLogger(__name__)
MEDIA_DIR = config.OUT_DIR / "media"
_SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{1,120}$")
_MAX_BYTES = 80_000_000


def media_dir() -> Path:
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    return MEDIA_DIR


def _safe_name(job_id: str) -> str:
    raw = (job_id or "").strip()
    if not _SAFE_ID.match(raw):
        cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", raw)[:120]
        if not cleaned:
            raise HTTPException(status_code=400, detail="job_id не задан.")
        return cleaned
    return raw


def file_path(job_id: str) -> Path:
    return media_dir() / f"{_safe_name(job_id)}.mp4"


def public_url(job_id: str) -> str:
    return f"/media/file/{_safe_name(job_id)}"


def _download(url: str, dest: Path) -> None:
    with requests.get(url, stream=True, timeout=(8, 90)) as response:
        response.raise_for_status()
        size = 0
        with dest.open("wb") as handle:
            for chunk in response.iter_content(65536):
                size += len(chunk)
                if size > _MAX_BYTES:
                    raise HTTPException(status_code=502, detail="Видео слишком большое.")
                handle.write(chunk)


def _compress(src: Path, dest: Path) -> bool:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return False
    cmd = [
        ffmpeg, "-y", "-i", str(src),
        "-vf", "scale='min(720,iw)':-2",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "28",
        "-c:a", "aac", "-b:a", "96k", "-ac", "2",
        "-movflags", "+faststart",
        str(dest),
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=120)
        return dest.exists() and dest.stat().st_size > 0
    except (subprocess.SubprocessError, OSError) as exc:
        _LOG.warning("ffmpeg compress failed: %s", type(exc).__name__)
        return False


def materialize(job_id: str, urls: list[str]) -> str | None:
    """Save and compress the first remote video. Returns a local /media/file URL."""
    existing = file_path(job_id)
    if existing.exists() and existing.stat().st_size > 0:
        return public_url(job_id)
    source = next((u.strip() for u in urls if isinstance(u, str) and u.strip().startswith("http")), "")
    if not source:
        return None
    raw = media_dir() / f"{_safe_name(job_id)}.src"
    compact = media_dir() / f"{_safe_name(job_id)}.tmp.mp4"
    try:
        _download(source, raw)
        if _compress(raw, compact):
            compact.replace(existing)
        else:
            raw.replace(existing)
        return public_url(job_id)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        _LOG.warning("Video materialize failed: %s", type(exc).__name__)
        return None
    finally:
        for leftover in (raw, compact):
            if leftover.exists() and leftover != existing:
                leftover.unlink(missing_ok=True)

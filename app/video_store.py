"""Download generated videos, compress them, and serve local files."""
from __future__ import annotations

import logging
import re
import shutil
import subprocess
from pathlib import Path

import requests
from fastapi import HTTPException

import config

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

"""In-process generation queue: accept many jobs quickly, run a worker pool."""
from __future__ import annotations

import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

import config

_LOCK = threading.Lock()
_JOBS: dict[str, dict[str, Any]] = {}
_WORKERS = max(2, min(16, int(config.optional_env("DECKVA_WORKERS", "8") or "8")))
_POOL = ThreadPoolExecutor(max_workers=_WORKERS, thread_name_prefix="deckva-job")
_DIR = config.OUT_DIR / "jobs"


def _persist(job: dict[str, Any]) -> None:
    _DIR.mkdir(parents=True, exist_ok=True)
    path = _DIR / f"{job['id']}.json"
    path.write_text(json.dumps(job, ensure_ascii=False, default=str), encoding="utf-8")


def submit(kind: str, payload: dict[str, Any], runner: Callable[[dict[str, Any]], dict[str, Any]]) -> dict[str, Any]:
    job_id = uuid.uuid4().hex
    job = {
        "id": job_id,
        "kind": kind,
        "status": "queued",
        "payload": payload,
        "result": None,
        "error": None,
        "created_at": time.time(),
        "started_at": None,
        "finished_at": None,
    }
    with _LOCK:
        _JOBS[job_id] = job
        _persist(job)
    _POOL.submit(_run, job_id, runner)
    return public_job(job)


def _run(job_id: str, runner: Callable[[dict[str, Any]], dict[str, Any]]) -> None:
    with _LOCK:
        job = _JOBS.get(job_id)
        if not job:
            return
        job["status"] = "running"
        job["started_at"] = time.time()
        payload = dict(job.get("payload") or {})
        _persist(job)
    try:
        result = runner(payload)
        error = None
        status = "done"
    except Exception as exc:  # noqa: BLE001
        result = None
        error = str(getattr(exc, "detail", None) or exc)
        status = "error"
    with _LOCK:
        job = _JOBS.get(job_id)
        if not job:
            return
        job["status"] = status
        job["result"] = result
        job["error"] = error
        job["finished_at"] = time.time()
        _persist(job)


def get(job_id: str) -> dict[str, Any] | None:
    with _LOCK:
        job = _JOBS.get(job_id)
        if job:
            return public_job(job)
    path = _DIR / f"{job_id}.json"
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return public_job(data) if isinstance(data, dict) else None


def public_job(job: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": job.get("id"),
        "kind": job.get("kind"),
        "status": job.get("status"),
        "result": job.get("result"),
        "error": job.get("error"),
        "created_at": job.get("created_at"),
        "started_at": job.get("started_at"),
        "finished_at": job.get("finished_at"),
    }


def stats() -> dict[str, Any]:
    with _LOCK:
        counts = {"queued": 0, "running": 0, "done": 0, "error": 0}
        for job in _JOBS.values():
            status = str(job.get("status") or "")
            if status in counts:
                counts[status] += 1
        total = len(_JOBS)
    return {"workers": _WORKERS, "total": total, **counts}

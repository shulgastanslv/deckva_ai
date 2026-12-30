from __future__ import annotations

import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import agent
import config
import files
import compose
import media
import search


class StyleInfo(BaseModel):
    name: str = Field(..., description="Канонический id для style_name, напр. s_faq")
    label: str = Field(..., description="Человекочитаемое имя для UI")
    description: str | None = None


class StylesResponse(BaseModel):
    styles: list[StyleInfo]
    count: int


class BrandKitColors(BaseModel):
    bg: str
    text: str
    accent: str
    surface: str


class BrandKitFonts(BaseModel):
    display: str
    body: str


class BrandKitPayload(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    colors: BrandKitColors
    fonts: BrandKitFonts


class ApplyBrandRequest(BaseModel):
    content: dict[str, Any] = Field(..., description="content из /generate")
    brand_kit: BrandKitPayload


class ApplyBrandResponse(BaseModel):
    content: dict[str, Any]
    fabric: dict[str, Any]
    brand: str | None = None


class GenerateRequest(BaseModel):
    topic: str = Field(..., min_length=1, description="Тема карусели")
    style_name: str | None = Field(
        None,
        description="Свободная подсказка стиля. Сильная модель ищет референсы и строит структуру.",
    )
    slides_count: int = Field(6, ge=1, le=20, description="Количество слайдов")
    show_arrow: bool = Field(True, description="Показывать стрелку на слайдах")
    brand: str | None = Field(
        None,
        description="Короткий brand/ник на слайдах (@handle). Не передавайте dump colors/fonts.",
    )
    language: str = Field("ru", description="Подсказка языка. Если текст запроса на другом языке, язык берётся из текста.")
    questions: list[str] = Field(
        default_factory=list,
        description="Доп. правила — миксуются в промпт генерации",
    )
    answers: list[str] = Field(
        default_factory=list,
        description="Ответы на вопросы /analyze (текст или field=value).",
    )
    assets: list[str] = Field(
        default_factory=list,
        description="URL/data-URL картинок — фон слайдов карусели. Без assets часть фото берётся из Are.na, часть генерируется.",
        max_length=8,
    )
    references: list[str] = Field(
        default_factory=list,
        description="Референсы дизайна. Сильная модель отбирает их и строит по ним структуру.",
        max_length=8,
    )
    selection: str | None = Field(
        None,
        max_length=2000,
        description="Какие выделенные слайды или объекты править. Пусто — обычная генерация.",
    )
    imperfect: bool = Field(False, description="Намеренно неровная сетка и типографика.")


class AnalyzeRequest(BaseModel):
    topic: str = Field(..., min_length=1)
    language: str = Field("ru")
    style_name: str | None = Field(
        None, description="Свободная подсказка стиля для поиска референсов."
    )
    answers: list[str] = Field(
        default_factory=list,
        description="Уже данные ответы на вопросы модели",
    )
    assets: list[str] = Field(default_factory=list, max_length=8)
    references: list[str] = Field(default_factory=list, max_length=8)
    format: str | None = Field(None, description="auto | carousel | text | ad | reel | presentation | image | video")
    files: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Файлы: {name, text} или {name, dataUrl} для txt, csv, json, md, pdf, docx.",
        max_length=6,
    )


class AnalyzeResponse(BaseModel):
    message: str
    suggestions: list[str]
    questions: list[str] = Field(
        default_factory=list, description="id ещё открытых уточнений"
    )
    field: str | None = Field(
        None, description="id текущего вопроса модели"
    )
    brief: dict[str, Any] | None = Field(
        None, description="Собранные ответы, без фиксированного брифа"
    )
    ready_to_generate: bool
    language: str | None = None
    format: str | None = None
    extracted: dict[str, Any] | None = None
    sources: dict[str, Any] | None = None
    suggested_formats: list[dict[str, str]] | None = None


class SearchRequest(BaseModel):
    topic: str = Field(..., min_length=1)
    count: int = Field(1, ge=1, le=30)
    photo_kind: str | None = Field(
        None,
        description="black_white | style | aesthetic | street | editorial | film | analog | fashion | portrait | architecture | interior | nature | still_life | night | grain | minimal | brutal | luxury | food | travel",
    )
    heading: str | None = None
    image_prompt: str | None = None


class SearchResponse(BaseModel):
    images: list[str]
    count: int


class MediaGenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=1, description="Промпт для генерации")
    kind: str = Field("image", description="image | video")
    model: str | None = Field(None, description="Модель OpenRouter")
    aspect_ratio: str | None = Field(None, description="3:4 / 9:16 / 1:1 / 16:9")
    resolution: str | None = Field(None, description="image: 1K/2K; video: 480p/720p")
    duration: int | None = Field(None, ge=1, le=30, description="Длительность видео, сек")
    n: int = Field(1, ge=1, le=4, description="Число изображений")


class MediaGenerateResponse(BaseModel):
    kind: str
    model: str
    prompt: str
    images: list[dict[str, Any]] | None = None
    job_id: str | None = None
    status: str | None = None
    polling_url: str | None = None
    usage: dict[str, Any] | None = None
    id: str | None = None
    raw: dict[str, Any] | None = None


class MediaModelsResponse(BaseModel):
    defaults: dict[str, str]
    image_models: list[str]
    video_models: list[str]
    notes: dict[str, str]


class DescribeImage(BaseModel):
    name: str = Field("image", max_length=240)
    dataUrl: str = Field(..., min_length=32, description="data-URL картинки")


class DescribeRequest(BaseModel):
    images: list[DescribeImage] = Field(..., min_length=1, max_length=8)
    language: str = Field("ru", description="Язык title, description и details")


class DescribeOneRequest(DescribeImage):
    language: str = Field("ru", description="Язык title, description и details")


class DescribeItem(BaseModel):
    name: str
    dataUrl: str
    title: str
    description: str
    details: str


class DescribeResponse(BaseModel):
    items: list[DescribeItem]
    count: int


class AgentRequest(BaseModel):
    prompt: str = Field(..., min_length=1, description="Текст запроса, описание или готовые тексты слайдов")
    format: str = Field("auto", description="auto | carousel | text | ad | reel | presentation | image | video")
    language: str | None = None
    answers: list[str] = Field(default_factory=list)
    assets: list[str] = Field(default_factory=list, max_length=8)
    references: list[str] = Field(default_factory=list, max_length=8)
    style_name: str | None = None
    slides_count: int = Field(6, ge=1, le=20)
    brand: str | None = None
    show_arrow: bool = True
    imperfect: bool = False
    aspect_ratio: str | None = None
    duration: int | None = Field(None, ge=1, le=30)
    questions: list[str] = Field(default_factory=list)
    selection: str | None = Field(None, max_length=2000)
    files: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Файлы: {name, text} или {name, dataUrl} для txt, csv, json, md, pdf, docx.",
        max_length=6,
    )


class JobAccepted(BaseModel):
    id: str
    kind: str
    status: str
    result: dict[str, Any] | None = None
    error: str | None = None
    created_at: float | None = None
    started_at: float | None = None
    finished_at: float | None = None


class JobStats(BaseModel):
    workers: int
    total: int
    queued: int
    running: int
    done: int
    error: int


class MediaVideoStatusResponse(BaseModel):
    kind: str
    job_id: str
    status: str | None = None
    progress: Any | None = None
    unsigned_urls: Any | None = None
    urls: Any | None = None
    error: Any | None = None
    raw: dict[str, Any] | None = None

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


def get_job(job_id: str) -> dict[str, Any] | None:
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

app = FastAPI(title="deckva", version="2.0.0")


@app.get("/health")


def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/styles", response_model=StylesResponse)


def get_styles() -> StylesResponse:
    return StylesResponse(styles=[], count=0)


@app.get("/looks")


def get_looks() -> dict:
    return {"looks": [], "count": 0}


@app.get("/templates")


def get_templates() -> dict:
    return {"templates": [], "count": 0}


@app.get("/theory")


def get_theory() -> dict:
    return {"sources": [], "count": 0}


@app.get("/mockup-catalog")


def get_mockups() -> dict:
    return {"mockups": [], "count": 0}


@app.get("/models")


def get_models() -> dict:
    return config.catalog()


@app.post("/search", response_model=SearchResponse)


def search_images(req: SearchRequest) -> SearchResponse:
    token = config.require_env("ARENA_TOKEN")
    try:
        images = search.search_arena_for_images(
            req.topic,
            req.count,
            bearer_token=token,
            photo_kind=req.photo_kind,
            heading=req.heading,
            image_prompt=req.image_prompt,
        )
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail="Ошибка подбора фотографий.") from exc
    return SearchResponse(images=images, count=len(images))


@app.post("/generate")


def generate_carousel(req: GenerateRequest) -> dict:
    topic = req.topic.strip()
    if not topic:
        raise HTTPException(status_code=400, detail="topic не задан.")
    result = agent.produce({
        "prompt": topic,
        "format": "carousel",
        "style_name": req.style_name,
        "slides_count": req.slides_count,
        "brand": req.brand,
        "show_arrow": req.show_arrow,
        "language": req.language,
        "questions": req.questions,
        "answers": req.answers,
        "assets": req.assets,
        "references": req.references,
        "selection": req.selection,
        "imperfect": req.imperfect,
    })
    return {
        "style": result.get("style") or "custom",
        "brand": result.get("brand"),
        "language": result.get("language") or req.language,
        "out_dir": "",
        "fabric": result.get("fabric") or {},
        "fabric_path": None,
        "content": result.get("content") or {},
        "brief": result.get("brief"),
    }


@app.post("/brand/apply", response_model=ApplyBrandResponse)


def apply_brand(req: ApplyBrandRequest) -> ApplyBrandResponse:
    content = req.content
    if not isinstance(content, dict) or not isinstance(content.get("meta"), dict):
        raise HTTPException(status_code=400, detail="content должен содержать meta и slides.")
    fmt = str((content.get("meta") or {}).get("format") or "carousel")
    slides = content.get("slides")
    if fmt != "text" and (not isinstance(slides, list) or not slides):
        raise HTTPException(status_code=400, detail="content.slides пуст.")
    try:
        updated, fabric = compose.apply_and_build_fabric(content, req.brand_kit.model_dump())
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail="Не удалось применить brand kit.") from exc
    brand_name = None
    meta = updated.get("meta")
    if isinstance(meta, dict):
        raw = meta.get("brand")
        brand_name = str(raw).strip() if raw else None
    return ApplyBrandResponse(content=updated, fabric=fabric, brand=brand_name)


@app.get("/media/models", response_model=MediaModelsResponse)


def media_models() -> MediaModelsResponse:
    return MediaModelsResponse(**media.cheap_catalog())


@app.post("/media", response_model=MediaGenerateResponse)


def media_generate(req: MediaGenerateRequest) -> MediaGenerateResponse:
    result = media.generate_media(
        req.prompt,
        kind=req.kind,
        model=req.model,
        aspect_ratio=req.aspect_ratio,
        resolution=req.resolution,
        duration=req.duration,
        n=req.n,
    )
    return MediaGenerateResponse(
        kind=result["kind"],
        model=result["model"],
        prompt=result["prompt"],
        images=result.get("images"),
        job_id=result.get("job_id"),
        status=result.get("status"),
        polling_url=result.get("polling_url"),
        usage=result.get("usage"),
        id=result.get("id"),
        raw=result.get("raw") if req.kind == "video" else None,
    )


@app.get("/media/video/{job_id}", response_model=MediaVideoStatusResponse)


def media_video_status(job_id: str) -> MediaVideoStatusResponse:
    payload = media.poll_video(job_id)
    urls = []
    for key in ("urls", "unsigned_urls"):
        raw = payload.get(key)
        if isinstance(raw, list):
            urls.extend(str(item) for item in raw if item)
        elif isinstance(raw, str) and raw.strip():
            urls.append(raw.strip())
    status = str(payload.get("status") or "").lower()
    if urls and status in {"completed", "complete", "succeeded", "success"}:
        local = media.materialize(job_id, urls)
        if local:
            payload["urls"] = [local]
            payload["unsigned_urls"] = [local]
    return MediaVideoStatusResponse(**payload)


@app.get("/media/file/{name}", include_in_schema=False)


def media_file(name: str) -> FileResponse:
    stem = Path(name).name.removesuffix(".mp4")
    path = media.file_path(stem)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Видео не найдено.")
    return FileResponse(path, media_type="video/mp4", filename=path.name)


@app.post("/describe", response_model=DescribeResponse)


def describe_library_images(req: DescribeRequest) -> DescribeResponse:
    items = files.describe_images(
        [item.model_dump() for item in req.images],
        language=req.language,
    )
    return DescribeResponse(items=items, count=len(items))


@app.post("/describe/one", response_model=DescribeItem)


def describe_one_image(req: DescribeOneRequest) -> DescribeItem:
    copy = files.describe_image(req.dataUrl, name=req.name, language=req.language)
    return DescribeItem(name=req.name, dataUrl=req.dataUrl, **copy)


@app.post("/analyze", response_model=AnalyzeResponse)


def analyze_topic(req: AnalyzeRequest) -> AnalyzeResponse:
    topic = req.topic.strip()
    if not topic:
        raise HTTPException(status_code=400, detail="topic не задан.")
    result = agent.analyze({
        "prompt": topic,
        "language": req.language,
        "answers": req.answers,
        "style_name": req.style_name,
        "assets": req.assets,
        "references": req.references,
        "format": req.format or "auto",
        "files": req.files,
    })
    return AnalyzeResponse(**result)


@app.post("/agent/analyze", response_model=AnalyzeResponse)


def agent_analyze(req: AgentRequest) -> AnalyzeResponse:
    return AnalyzeResponse(**agent.analyze(req.model_dump()))


@app.post("/agent/generate")


def agent_generate(req: AgentRequest) -> dict:
    return agent.produce(req.model_dump())


@app.post("/jobs", response_model=JobAccepted)


def enqueue_job(req: AgentRequest) -> JobAccepted:
    job = submit("agent", req.model_dump(), agent.produce)
    return JobAccepted(**job)


@app.get("/jobs/stats", response_model=JobStats)


def job_stats() -> JobStats:
    return JobStats(**stats())


@app.get("/jobs/{job_id}", response_model=JobAccepted)


def job_status(job_id: str) -> JobAccepted:
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Задача не найдена.")
    return JobAccepted(**job)


@app.get("/formats")


def get_formats() -> dict:
    return {"formats": compose.FORMATS, "count": len(compose.FORMATS)}

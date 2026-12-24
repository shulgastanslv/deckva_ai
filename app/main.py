from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

import agent
import brand as brand_mod
import compose
import describe as describe_mod
import jobs
import media
import models
import video_store
from schemas import (
    AgentRequest,
    AnalyzeRequest,
    AnalyzeResponse,
    ApplyBrandRequest,
    ApplyBrandResponse,
    DescribeItem,
    DescribeOneRequest,
    DescribeRequest,
    DescribeResponse,
    GenerateRequest,
    JobAccepted,
    JobStats,
    MediaGenerateRequest,
    MediaGenerateResponse,
    MediaModelsResponse,
    MediaVideoStatusResponse,
    SearchRequest,
    SearchResponse,
    StyleInfo,
    StylesResponse,
)
from search import search_arena_for_images

STYLE_HINTS = (
    ("s_base", "Base", "Спокойная сетка: заголовок, текст и фото отдельными блоками."),
    ("s_aesthetic", "Aesthetic", "Крупный кадр и короткая подпись."),
    ("s_faq", "FAQ", "Вопрос и ответ в соседних группах."),
    ("s_checklist", "Checklist", "Список карточек рядом друг с другом."),
    ("p_pitch", "Pitch", "Презентация 16:9 с крупной типографикой."),
    ("c_offer", "Offer", "Рекламный кадр: продукт, оффер и CTA."),
)

app = FastAPI(title="deckva", version="2.0.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/styles", response_model=StylesResponse)
def get_styles() -> StylesResponse:
    items = [StyleInfo(name=name, label=label, description=description) for name, label, description in STYLE_HINTS]
    return StylesResponse(styles=items, count=len(items))


@app.get("/looks")
def get_looks() -> dict:
    looks = [
        {"id": name, "label": label, "layout": None, "canvas": None}
        for name, label, _description in STYLE_HINTS
        if name.startswith(("p_", "c_"))
    ]
    return {"looks": looks, "count": len(looks)}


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
    return models.catalog()


@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest) -> SearchResponse:
    import config

    token = config.require_env("ARENA_TOKEN")
    try:
        images = search_arena_for_images(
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
        updated, fabric = brand_mod.apply_and_build_fabric(content, req.brand_kit.model_dump())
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
        local = video_store.materialize(job_id, urls)
        if local:
            payload["urls"] = [local]
            payload["unsigned_urls"] = [local]
    return MediaVideoStatusResponse(**payload)


@app.get("/media/file/{name}", include_in_schema=False)
def media_file(name: str) -> FileResponse:
    stem = Path(name).name.removesuffix(".mp4")
    path = video_store.file_path(stem)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Видео не найдено.")
    return FileResponse(path, media_type="video/mp4", filename=path.name)


@app.post("/describe", response_model=DescribeResponse)
def describe_library_images(req: DescribeRequest) -> DescribeResponse:
    items = describe_mod.describe_images(
        [item.model_dump() for item in req.images],
        language=req.language,
    )
    return DescribeResponse(items=items, count=len(items))


@app.post("/describe/one", response_model=DescribeItem)
def describe_one_image(req: DescribeOneRequest) -> DescribeItem:
    copy = describe_mod.describe_image(req.dataUrl, name=req.name, language=req.language)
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
    job = jobs.submit("agent", req.model_dump(), agent.produce)
    return JobAccepted(**job)


@app.get("/jobs/stats", response_model=JobStats)
def job_stats() -> JobStats:
    return JobStats(**jobs.stats())


@app.get("/jobs/{job_id}", response_model=JobAccepted)
def job_status(job_id: str) -> JobAccepted:
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Задача не найдена.")
    return JobAccepted(**job)


@app.get("/formats")
def get_formats() -> dict:
    return {"formats": compose.FORMATS, "count": len(compose.FORMATS)}

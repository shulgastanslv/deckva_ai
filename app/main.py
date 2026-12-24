from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

import agent
import config
import template as template_mod
import describe as describe_mod
import engine
import jobs
import media
import theory
import mockups
import models
import brand as brand_mod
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
    GenerateResponse,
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

PREVIEW_DIR = config.PREVIEW_DIR
STYLES_DIR = config.STYLES_DIR

app = FastAPI(title="deckva", version="1.2.0")
_STYLE_TYPES = {
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
}


@app.get("/style-files/{asset_path:path}", include_in_schema=False)
def style_file(asset_path: str) -> Response:
    relative = Path(asset_path)
    if relative.is_absolute() or ".." in relative.parts:
        raise HTTPException(status_code=404, detail="Файл стиля не найден.")
    shared = STYLES_DIR / relative
    if shared.is_file():
        media = _STYLE_TYPES.get(shared.suffix, "image/svg+xml" if shared.suffix == ".svg" else "application/octet-stream")
        return Response(shared.read_bytes(), media_type=media)
    if len(relative.parts) != 2:
        raise HTTPException(status_code=404, detail="Файл стиля не найден.")
    style_name, filename = relative.parts
    style = engine.discover_styles().get(style_name)
    if not style:
        raise HTTPException(status_code=404, detail="Файл стиля не найден.")
    stem = style_name.split("_", 1)[1]
    key = {f"{stem}.html": "html", f"{stem}.css": "css", f"{stem}.js": "js", f"{stem}.md": "md", f"{stem}.sample.json": "sample"}.get(filename)
    if not key or key not in style:
        raise HTTPException(status_code=404, detail="Файл стиля не найден.")
    payload = style[key]
    body = json.dumps(payload, ensure_ascii=False) if key == "sample" else str(payload)
    return Response(body, media_type=_STYLE_TYPES.get(Path(filename).suffix, "text/plain; charset=utf-8"))
app.mount("/mockups", StaticFiles(directory=mockups.MOCKUPS_DIR), name="mockups")
template_mod.ensure_dir()
app.mount("/generated-styles", StaticFiles(directory=template_mod.TEMPLATES_DIR), name="generated_styles")


@app.get("/preview", include_in_schema=False)
def preview_index() -> RedirectResponse:
    return RedirectResponse(url="/preview/viewer")


@app.get("/preview/viewer", include_in_schema=False)
def preview_viewer() -> FileResponse:
    path = PREVIEW_DIR / "viewer.html"
    if not path.exists():
        raise HTTPException(status_code=404, detail="preview/viewer.html не найден.")
    return FileResponse(path)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/mockup-catalog")
def get_mockups() -> dict:
    items = mockups.catalog()
    return {"mockups": items, "count": len(items)}


@app.get("/styles", response_model=StylesResponse)
def get_styles() -> StylesResponse:
    styles = engine.discover_styles()
    if not styles:
        raise HTTPException(status_code=404, detail="Стили не найдены в styles/.")

    items: list[StyleInfo] = []
    for name, paths in sorted(styles.items()):
        rules = engine.load_style_rules(paths["md"])
        items.append(
            StyleInfo(
                name=name,
                label=engine.style_label(name),
                description=engine.style_description(rules),
            )
        )
    return StylesResponse(styles=items, count=len(items))


@app.get("/templates")
def get_templates() -> dict:
    items = template_mod.list_templates()
    return {"templates": items, "count": len(items)}


@app.get("/theory")
def get_theory() -> dict:
    return theory.catalog()


@app.get("/models")
def get_models() -> dict:
    return models.catalog()


@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest) -> SearchResponse:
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


@app.post("/generate", response_model=GenerateResponse)
def generate_carousel(req: GenerateRequest) -> GenerateResponse:
    topic = req.topic.strip()
    if not topic:
        raise HTTPException(status_code=400, detail="topic не задан.")

    styles = engine.discover_styles()
    if not styles:
        raise HTTPException(status_code=404, detail="Нет доступных стилей в styles/.")
    if req.style_name is not None and req.style_name not in styles:
        raise HTTPException(status_code=404, detail=f"Стиль '{req.style_name}' не найден.")

    result = engine.run(
        topic=topic,
        style_name=req.style_name,
        slides_count=req.slides_count,
        brand=req.brand,
        show_arrow=req.show_arrow,
        language=req.language,
        questions=req.questions or None,
        answers=req.answers or None,
        assets=req.assets or None,
        references=req.references or None,
        selection=req.selection,
        imperfect=req.imperfect,
    )
    return GenerateResponse(**result)


@app.post("/brand/apply", response_model=ApplyBrandResponse)
def apply_brand(req: ApplyBrandRequest) -> ApplyBrandResponse:
    content = req.content
    if not isinstance(content, dict) or not isinstance(content.get("meta"), dict):
        raise HTTPException(status_code=400, detail="content должен содержать meta и slides из /generate.")
    slides = content.get("slides")
    if not isinstance(slides, list) or not slides:
        raise HTTPException(status_code=400, detail="content.slides пуст.")

    try:
        updated, fabric = brand_mod.apply_and_build_fabric(
            content,
            req.brand_kit.model_dump(),
        )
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
    copy = describe_mod.describe_image(
        req.dataUrl,
        name=req.name,
        language=req.language,
    )
    return DescribeItem(name=req.name, dataUrl=req.dataUrl, **copy)


@app.post("/analyze", response_model=AnalyzeResponse)
def analyze_topic(req: AnalyzeRequest) -> AnalyzeResponse:
    topic = req.topic.strip()
    if not topic:
        raise HTTPException(status_code=400, detail="topic не задан.")
    result = agent.analyze(
        {
            "prompt": topic,
            "language": req.language,
            "answers": req.answers,
            "style_name": req.style_name,
            "assets": req.assets,
            "references": req.references,
            "format": req.format or "auto",
            "files": req.files,
        }
    )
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

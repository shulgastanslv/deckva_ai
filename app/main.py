from __future__ import annotations

import time
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

import config
import engine
import journal
import media
from errors import AppError, bad_request, from_http_error, internal, not_found
import brand as brand_mod
from schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    ApplyBrandRequest,
    ApplyBrandResponse,
    GenerateRequest,
    GenerateResponse,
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

APP_DIR = config.APP_DIR
PREVIEW_DIR = config.PREVIEW_DIR
STYLES_DIR = config.STYLES_DIR

app = FastAPI(title="deckva", version="1.1.0")
app.mount("/style-files", StaticFiles(directory=STYLES_DIR), name="style_files")


@app.middleware("http")
async def request_journal(request: Request, call_next):  # type: ignore[no-untyped-def]
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    request.state.request_id = request_id
    started = time.perf_counter()
    journal.info(
        "request_start",
        request_id=request_id,
        method=request.method,
        path=request.url.path,
    )
    try:
        response = await call_next(request)
    except Exception as exc:  # noqa: BLE001
        journal.error(
            "request_crash",
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            cause=f"{type(exc).__name__}: {exc}",
        )
        raise
    ms = int((time.perf_counter() - started) * 1000)
    journal.info(
        "request_end",
        request_id=request_id,
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        ms=ms,
    )
    response.headers["X-Request-Id"] = request_id
    return response


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    rid = _request_id(request)
    journal.error(
        "request_failed",
        request_id=rid,
        method=request.method,
        path=request.url.path,
        **exc.log_fields(),
    )
    return JSONResponse(status_code=exc.status_code, content=exc.to_dict(request_id=rid))


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    rid = _request_id(request)
    issues = []
    for err in exc.errors():
        loc = ".".join(str(x) for x in err.get("loc", ()))
        issues.append({"field": loc, "message": err.get("msg"), "type": err.get("type")})
    app_exc = bad_request(
        "REQUEST_VALIDATION",
        "Тело запроса не прошло проверку схемы.",
        stage="http.validate",
        hint="Сверьте поля с OpenAPI /docs.",
        issues=issues,
    )
    journal.error(
        "request_failed",
        request_id=rid,
        method=request.method,
        path=request.url.path,
        **app_exc.log_fields(),
    )
    return JSONResponse(status_code=422, content=app_exc.to_dict(request_id=rid))


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    rid = _request_id(request)
    detail = exc.detail
    message = detail if isinstance(detail, str) else "HTTP ошибка"
    app_exc = AppError(
        "HTTP_ERROR",
        message,
        stage="http",
        status_code=exc.status_code,
        details={"detail": detail} if not isinstance(detail, str) else None,
    )
    journal.error(
        "request_failed",
        request_id=rid,
        method=request.method,
        path=request.url.path,
        **app_exc.log_fields(),
    )
    return JSONResponse(status_code=exc.status_code, content=app_exc.to_dict(request_id=rid))


@app.exception_handler(Exception)
async def unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
    rid = _request_id(request)
    app_exc = internal(
        "UNHANDLED",
        "Непредвиденная ошибка сервера.",
        stage="http.unhandled",
        hint="Смотрите cause в журнале.",
        cause=exc,
    )
    journal.error(
        "request_failed",
        request_id=rid,
        method=request.method,
        path=request.url.path,
        **app_exc.log_fields(),
    )
    journal.log.exception("unhandled_traceback request_id=%s", rid)
    return JSONResponse(status_code=500, content=app_exc.to_dict(request_id=rid))


@app.get("/preview", include_in_schema=False)
def preview_index() -> RedirectResponse:
    return RedirectResponse(url="/preview/viewer")


@app.get("/preview/viewer", include_in_schema=False)
def preview_viewer() -> FileResponse:
    path = PREVIEW_DIR / "viewer.html"
    if not path.exists():
        raise not_found(
            "PREVIEW_MISSING",
            "preview/viewer.html не найден.",
            stage="preview",
            path=str(path),
        )
    return FileResponse(path)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/styles", response_model=StylesResponse)
def get_styles() -> StylesResponse:
    styles = engine.discover_styles()
    if not styles:
        raise not_found(
            "STYLES_EMPTY",
            "Стили не найдены в styles/.",
            stage="styles.list",
            hint="Нужны папки app/styles/s_<name> с парой <name>.yaml + <name>.html.",
        )

    items: list[StyleInfo] = []
    for name, paths in sorted(styles.items()):
        try:
            y = engine.load_style_yaml(paths["yaml"])
        except AppError:
            raise
        except Exception as e:  # noqa: BLE001
            raise internal(
                "STYLE_YAML_READ",
                f"Не удалось прочитать {paths['yaml'].name}.",
                stage="styles.list",
                cause=e,
                style=name,
            ) from e
        items.append(
            StyleInfo(
                name=name,
                label=engine.style_label(name),
                description=y.get("description"),
                when=y.get("when"),
            )
        )
    return StylesResponse(styles=items, count=len(items))


@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest) -> SearchResponse:
    token = config.require_env("ARENA_TOKEN")
    try:
        images = search_arena_for_images(req.topic, req.count, bearer_token=token)
    except Exception as exc:  # noqa: BLE001
        raise from_http_error(exc, stage="search.arena", service="arena") from exc
    journal.info("search_ok", stage="search.arena", topic=req.topic, count=len(images))
    return SearchResponse(images=images, count=len(images))


@app.post("/generate", response_model=GenerateResponse)
def generate_carousel(req: GenerateRequest) -> GenerateResponse:
    topic = req.topic.strip()
    if not topic:
        raise bad_request(
            "TOPIC_EMPTY",
            "topic не задан.",
            stage="generate.validate",
            hint="Передайте непустой topic.",
        )

    styles = engine.discover_styles()
    if not styles:
        raise not_found(
            "STYLES_EMPTY",
            "Нет доступных стилей в styles/.",
            stage="generate.styles",
            hint="Проверьте app/styles: пары yaml+html.",
        )
    if req.style_name is not None and req.style_name not in styles:
        raise not_found(
            "STYLE_NOT_FOUND",
            f"Стиль '{req.style_name}' не найден.",
            stage="generate.styles",
            hint="Сверьте имя со списком GET /styles.",
            style=req.style_name,
            available=sorted(styles)[:40],
            available_count=len(styles),
        )

    result = engine.run(
        topic=topic,
        style_name=req.style_name,
        slides_count=req.slides_count,
        brand=req.brand,
        language=req.language,
        questions=req.questions or None,
        answers=req.answers or None,
        assets=req.assets or None,
    )
    return GenerateResponse(**result)


@app.post("/brand/apply", response_model=ApplyBrandResponse)
def apply_brand(req: ApplyBrandRequest) -> ApplyBrandResponse:
    content = req.content
    if not isinstance(content, dict) or not isinstance(content.get("meta"), dict):
        raise bad_request(
            "CONTENT_INVALID",
            "content должен содержать meta и slides из /generate.",
            stage="brand.apply",
            hint="Передайте content из ответа POST /generate.",
        )
    slides = content.get("slides")
    if not isinstance(slides, list) or not slides:
        raise bad_request(
            "CONTENT_INVALID",
            "content.slides пуст.",
            stage="brand.apply",
        )

    try:
        updated, fabric = brand_mod.apply_and_build_fabric(
            content,
            req.brand_kit.model_dump(),
        )
    except Exception as exc:  # noqa: BLE001
        raise internal(
            "BRAND_APPLY",
            "Не удалось применить brand kit.",
            stage="brand.apply",
            cause=exc,
        ) from exc

    brand_name = None
    meta = updated.get("meta")
    if isinstance(meta, dict):
        raw = meta.get("brand")
        brand_name = str(raw).strip() if raw else None

    journal.info(
        "brand_apply_ok",
        stage="brand.apply",
        brand=brand_name or "-",
        slides=len(slides),
    )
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
    return MediaVideoStatusResponse(**media.poll_video(job_id))


@app.post("/analyze", response_model=AnalyzeResponse)
def analyze_topic(req: AnalyzeRequest) -> AnalyzeResponse:
    topic = req.topic.strip()
    if not topic:
        raise bad_request(
            "TOPIC_EMPTY",
            "topic не задан.",
            stage="analyze.validate",
            hint="Передайте непустой topic.",
        )
    result = engine.analyze_topic(
        topic=topic,
        language=req.language,
        answers=req.answers or None,
    )
    journal.info(
        "analyze_ok",
        stage="analyze.done",
        ready=result.get("ready_to_generate"),
        field=result.get("field"),
        remaining=len(result.get("questions") or []),
        suggestions=len(result.get("suggestions") or []),
    )
    return AnalyzeResponse(**result)

from __future__ import annotations

import os
import time
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import engine
import journal
from errors import AppError, bad_request, from_http_error, internal, not_found
from search import search_arena_for_images

APP_DIR = Path(__file__).resolve().parent
PREVIEW_DIR = APP_DIR / "preview"
STYLES_DIR = APP_DIR / "styles"

app = FastAPI(
    version="1.0.0",
)

# HTML/sample файлы стилей (не путать с API GET /styles)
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
        # до глобальных handlers не дойдёт, если middleware глотает — пробрасываем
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
        hint="Сверьте поля с OpenAPI /docs: обязательные типы и min/max.",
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
        hint="Смотрите cause в журнале и stacktrace выше/ниже этой строки.",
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
    """Liveness for deploy/ubuntu.sh curl checks."""
    return {"status": "ok"}


class StyleInfo(BaseModel):
    name: str
    description: str | None = None
    when: dict[str, Any] | None = None


class StylesResponse(BaseModel):
    styles: list[StyleInfo]
    count: int


class GenerateRequest(BaseModel):
    topic: str = Field(..., min_length=1, description="Тема карусели")
    style_name: str | None = Field(
        None, description="Имя стиля из /styles. Если не задано — авто-выбор."
    )
    slides_count: int = Field(6, ge=1, le=20, description="Количество слайдов")
    brand: str | None = Field(None, description="Бренд/ник, например @username")
    language: str = Field("ru", description="Язык текстов (ru/en/...)")
    questions: list[str] = Field(
        default_factory=list,
        description="Уточнения / правила — миксуются в промпт генерации",
    )


class AnalyzeRequest(BaseModel):
    topic: str = Field(..., min_length=1)
    language: str = Field("ru")
    answers: list[str] = Field(
        default_factory=list,
        description="Уже выбранные чипы / ответы пользователя",
    )


class AnalyzeResponse(BaseModel):
    message: str
    suggestions: list[str]
    questions: list[str]
    ready_to_generate: bool


class GenerateResponse(BaseModel):
    style: str
    brand: str | None
    language: str
    out_dir: str
    fabric: dict[str, Any]
    fabric_path: str | None = None
    content: dict[str, Any]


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
                description=y.get("description"),
                when=y.get("when"),
            )
        )

    return StylesResponse(styles=items, count=len(items))


class SearchRequest(BaseModel):
    topic: str = Field(..., min_length=1)
    count: int = Field(1, ge=1, le=30)


class SearchResponse(BaseModel):
    images: list[str]
    count: int


@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest) -> SearchResponse:
    token = os.getenv("ARENA_TOKEN")
    if not token:
        raise AppError(
            "ENV_MISSING",
            "Переменная окружения 'ARENA_TOKEN' не задана.",
            stage="search.env",
            status_code=500,
            hint="Добавьте ARENA_TOKEN в .env.",
            details={"env": "ARENA_TOKEN"},
        )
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
    )
    return GenerateResponse(**result)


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
        suggestions=len(result.get("suggestions") or []),
    )
    return AnalyzeResponse(**result)

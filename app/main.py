from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import engine
from search import search_arena_for_images

APP_DIR = Path(__file__).resolve().parent
PREVIEW_DIR = APP_DIR / "preview"
STYLES_DIR = APP_DIR / "styles"

app = FastAPI(
    version="1.0.0",
)

# HTML/sample файлы стилей (не путать с API GET /styles)
app.mount("/style-files", StaticFiles(directory=STYLES_DIR), name="style_files")


@app.get("/preview", include_in_schema=False)
def preview_index() -> RedirectResponse:
    return RedirectResponse(url="/preview/viewer")


@app.get("/preview/viewer", include_in_schema=False)
def preview_viewer() -> FileResponse:
    path = PREVIEW_DIR / "viewer.html"
    if not path.exists():
        raise HTTPException(status_code=404, detail="preview/viewer.html не найден")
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
        raise HTTPException(status_code=404, detail="Стили не найдены в styles/")

    items: list[StyleInfo] = []
    for name, paths in sorted(styles.items()):
        try:
            y = engine.load_style_yaml(paths["yaml"])
        except Exception as e:  # noqa: BLE001
            raise HTTPException(
                status_code=500,
                detail=f"Не удалось прочитать {paths['yaml'].name}: {e}",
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
    topic: str
    count: int = 1

class SearchResponse(BaseModel):
    images: list[str]
    count: int

@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest) -> SearchResponse:
    images = search_arena_for_images(
        req.topic, req.count, bearer_token=os.getenv("ARENA_TOKEN")
    )
    return SearchResponse(images=images, count=len(images))


@app.post("/generate", response_model=GenerateResponse)
def generate_carousel(req: GenerateRequest) -> GenerateResponse:
    topic = req.topic.strip()
    if not topic:
        raise HTTPException(status_code=422, detail="topic не задан")

    styles = engine.discover_styles()
    if not styles:
        raise HTTPException(status_code=500, detail="Нет доступных стилей в styles/")

    if req.style_name is not None and req.style_name not in styles:
        raise HTTPException(
            status_code=404,
            detail=f"Стиль '{req.style_name}' не найден. Доступны: {sorted(styles)}",
        )

    try:
        result = engine.run(
            topic=topic,
            style_name=req.style_name,
            slides_count=req.slides_count,
            brand=req.brand,
            language=req.language,
            questions=req.questions or None,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Ошибка генерации: {e}") from e

    return GenerateResponse(**result)


@app.post("/analyze", response_model=AnalyzeResponse)
def analyze_topic(req: AnalyzeRequest) -> AnalyzeResponse:
    topic = req.topic.strip()
    if not topic:
        raise HTTPException(status_code=422, detail="topic не задан")
    try:
        result = engine.analyze_topic(
            topic=topic,
            language=req.language,
            answers=req.answers or None,
        )
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Ошибка анализа: {e}") from e
    return AnalyzeResponse(**result)


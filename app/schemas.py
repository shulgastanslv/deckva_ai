"""Pydantic-схемы HTTP API."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class StyleInfo(BaseModel):
    name: str = Field(..., description="Канонический id для style_name, напр. s_faq")
    label: str = Field(..., description="Человекочитаемое имя для UI")
    description: str | None = None
    when: dict[str, Any] | None = None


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
        None, description="Имя стиля из /styles. Если не задано — авто-выбор."
    )
    slides_count: int = Field(6, ge=1, le=20, description="Количество слайдов")
    brand: str | None = Field(
        None,
        description="Короткий brand/ник на слайдах (@handle). Не передавайте dump colors/fonts.",
    )
    language: str = Field("ru", description="Язык текстов (ru/en/...)")
    questions: list[str] = Field(
        default_factory=list,
        description="Доп. правила — миксуются в промпт генерации",
    )
    answers: list[str] = Field(
        default_factory=list,
        description="Ответы из /analyze (порядок или key=value).",
    )
    assets: list[str] = Field(
        default_factory=list,
        description="URL/data-URL картинок — подставляются в mode A слайды вместо Are.na.",
        max_length=8,
    )


class AnalyzeRequest(BaseModel):
    topic: str = Field(..., min_length=1)
    language: str = Field("ru")
    answers: list[str] = Field(
        default_factory=list,
        description="Уже выбранные ответы (чипы по порядку или slides_count=6)",
    )


class AnalyzeResponse(BaseModel):
    message: str
    suggestions: list[str]
    questions: list[str] = Field(
        default_factory=list, description="id оставшихся шагов брифа"
    )
    field: str | None = Field(
        None, description="id текущего вопроса: slides_count|brand|counter|next|tone"
    )
    brief: dict[str, Any] | None = Field(None, description="Частично собранный бриф")
    ready_to_generate: bool


class GenerateResponse(BaseModel):
    style: str
    brand: str | None
    language: str
    out_dir: str
    fabric: dict[str, Any]
    fabric_path: str | None = None
    content: dict[str, Any]
    brief: dict[str, Any] | None = None


class SearchRequest(BaseModel):
    topic: str = Field(..., min_length=1)
    count: int = Field(1, ge=1, le=30)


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


class MediaVideoStatusResponse(BaseModel):
    kind: str
    job_id: str
    status: str | None = None
    progress: Any | None = None
    unsigned_urls: Any | None = None
    urls: Any | None = None
    error: Any | None = None
    raw: dict[str, Any] | None = None

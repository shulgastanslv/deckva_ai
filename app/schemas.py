"""Pydantic-схемы HTTP API."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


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
        description="Имя стиля из /styles. Если стиль есть в библиотеке, карусель собирается по шаблону без Vision.",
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
        description="URL/data-URL картинок — фон слайдов карусели. Без assets mode A берёт фото из Are.na.",
        max_length=8,
    )
    references: list[str] = Field(
        default_factory=list,
        description="Слайды public work без известного стиля. Vision читает структуру и палитру. При известном style_name поле игнорируется.",
        max_length=8,
    )
    selection: str | None = Field(
        None,
        max_length=2000,
        description="Какие выделенные слайды или объекты править. Пусто — обычная генерация.",
    )
    imperfect: bool = Field(False, description="Намеренно неровная сетка и типографика.")
    format: str | None = Field(None, description="carousel | presentation")


class AnalyzeRequest(BaseModel):
    topic: str = Field(..., min_length=1)
    language: str = Field("ru")
    style_name: str | None = Field(
        None, description="Имя стиля из /styles. Если задано — вопросы учитывают шаблон стиля."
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


class GenerateResponse(BaseModel):
    style: str
    brand: str | None
    language: str
    out_dir: str
    fabric: dict[str, Any]
    fabric_path: str | None = None
    content: dict[str, Any]
    brief: dict[str, Any] | None = Field(
        None, description="Контекст ответов /analyze, переданных в generate"
    )


class SearchRequest(BaseModel):
    topic: str = Field(..., min_length=1)
    count: int = Field(1, ge=1, le=30)
    photo_kind: str | None = Field(
        None,
        description="people | animals | style | abstract | it | aesthetic",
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
    generate_media: bool = Field(False, description="Оставлено для совместимости. Картинка, видео, реклама, презентация и рилс генерируются сразу.")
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

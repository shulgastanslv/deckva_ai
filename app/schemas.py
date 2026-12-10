from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

AspectRatio = Literal["1:1", "4:5", "9:16", "16:9"]
CoraMode = Literal["fast", "thinking"]
CoraStatus = Literal["queued", "planning", "executing", "assembling", "done", "failed"]
SlideLayout = Literal[
    "cover",
    "statement",
    "orange_quote",
    "tips",
    "funnel",
    "results",
    "cta",
]


class BrandKit(BaseModel):
    palette: list[str] | None = None
    fonts: list[str] | None = None
    voice: str | None = None
    logo_asset_id: str | None = Field(None, alias="logoAssetId")

    model_config = {"populate_by_name": True}


class CoraAttachment(BaseModel):
    """Client attach: text notes → seed; images → cover / mid-slide photos."""

    name: str = Field("", max_length=256)
    kind: Literal["image", "text"] = "image"
    data_url: str | None = Field(None, alias="dataUrl")
    text: str | None = Field(None, max_length=8000)
    role: str | None = Field(
        None,
        description="Optional hint: cover | slide",
        max_length=32,
    )

    model_config = {"populate_by_name": True}


class CoraRunRequest(BaseModel):
    user_id: str = Field(..., alias="userId", min_length=1, max_length=128)
    topic: str = Field(..., min_length=2, max_length=800)
    language: str = Field(..., min_length=2, max_length=8)
    ratio: AspectRatio
    slides_count: int = Field(..., alias="slidesCount", ge=1, le=20)
    handle: str = Field("", max_length=64, description="Author handle; optional if showHandle=false")
    show_handle: bool = Field(
        True,
        alias="showHandle",
        description="Рисовать author handle на слайдах",
    )
    font: str | None = Field(
        None,
        max_length=64,
        description="Опциональный override шрифта; иначе ИИ выбирает из каталога /fonts",
    )
    cover: str = Field("", description="URL/путь обложки; пустая строка = placeholder")
    mode: CoraMode = "fast"
    model_id: str | None = Field(None, alias="modelId")
    brand_kit: BrandKit | None = Field(None, alias="brandKit")
    seed_text: str | None = Field(None, alias="seedText", max_length=8000)
    skill_id: str | None = Field(
        None,
        alias="skillId",
        description=(
            "launch|howto|offer|tips|story|comparison|checklist|myths|framework|pricing|"
            "aesthetic|manifesto|niches|lookbook"
        ),
        max_length=32,
    )
    attachments: list[CoraAttachment] = Field(default_factory=list)
    stock_photos: bool = Field(
        False,
        alias="stockPhotos",
        description="Не используется: поиск стоковых фото отключён, пустые слоты — плейсхолдеры",
    )
    save: bool = False
    plugins: list[str] | None = Field(
        None,
        description=(
            "Дополнительные плагины на этот билд (id). "
            "auto-плагины (tRender) запускаются и без этого списка."
        ),
    )
    skip_plugins: list[str] = Field(
        default_factory=list,
        alias="skipPlugins",
        description='Не запускать эти плагины. Пример: ["tRender"].',
    )
    plugin_options: dict[str, Any] = Field(
        default_factory=dict,
        alias="pluginOptions",
        description='Опции плагинов. Пример: {"tRender": {"scale": 0.5}}.',
    )

    model_config = {"populate_by_name": True}

    @model_validator(mode="after")
    def _handle_required_when_shown(self) -> CoraRunRequest:
        h = (self.handle or "").strip()
        if self.show_handle and len(h) < 2:
            raise ValueError("handle обязателен (мин. 2 символа), если showHandle=true")
        self.handle = h
        return self

class CoraEditRequest(BaseModel):
    """Editor prompt: change copy, colors, and type on an existing carousel."""

    user_id: str = Field(..., alias="userId", min_length=1, max_length=128)
    instruction: str = Field(..., min_length=2, max_length=2000)
    language: str = Field("en", min_length=2, max_length=8)
    model_id: str | None = Field(None, alias="modelId")
    document: dict[str, Any]

    model_config = {"populate_by_name": True}

    @model_validator(mode="after")
    def _document_has_slides(self) -> CoraEditRequest:
        slides = self.document.get("slides") if isinstance(self.document, dict) else None
        if not isinstance(slides, list) or len(slides) == 0:
            raise ValueError("document.slides is required")
        return self


class GatewayCompleteRequest(BaseModel):
    model_id: str = Field(..., alias="modelId")
    messages: list[dict[str, str]]
    response_format: str | None = Field("carousel_v1", alias="responseFormat")
    user_id: str | None = Field(None, alias="userId")
    cora_run_id: str | None = Field(None, alias="coraRunId")

    model_config = {"populate_by_name": True}


class PaletteResponse(BaseModel):
    name: str
    bg: str
    text: str
    muted: str
    accent: str
    accent_text: str
    grid: str
    photo: str


class SlideContent(BaseModel):
    layout: SlideLayout
    heading: str
    highlight: str = ""
    body: str = ""
    items: list[str] = Field(default_factory=list)
    badges: list[str] = Field(default_factory=list)
    flow: str = ""
    callout: str = ""
    tag: str = ""
    image_prompt: str = ""


class CarouselContent(BaseModel):
    title: str
    tagline: str
    handle: str
    category: str
    cover: str
    slides: list[SlideContent]


class PostPack(BaseModel):
    caption: str = ""
    hashtags: list[str] = Field(default_factory=list)
    cta: str = ""


class OutlineSlide(BaseModel):
    role: str = "point"
    heading: str = ""
    body: str = ""


class OutlineRequest(BaseModel):
    user_id: str = Field(..., alias="userId", min_length=1, max_length=128)
    url: str = Field(..., min_length=8, max_length=2000)
    language: str = Field("en", min_length=2, max_length=8)
    slides_count: int = Field(7, alias="slidesCount", ge=1, le=20)
    model_id: str | None = Field(None, alias="modelId")

    model_config = {"populate_by_name": True}


class OutlineResponse(BaseModel):
    sourceUrl: str
    sourceTitle: str
    topic: str
    title: str
    summary: str = ""
    slides: list[OutlineSlide]
    caption: str = ""
    hashtags: list[str] = Field(default_factory=list)
    cta: str = ""
    seedText: str = ""
    modelId: str


class CoraRunResponse(BaseModel):
    coraRunId: str
    status: CoraStatus
    mode: CoraMode
    modelId: str
    plan: dict[str, Any]
    objectBindings: list[dict[str, Any]] = Field(default_factory=list)
    title: str | None = None
    aspectRatio: str | None = None
    width: int | None = None
    height: int | None = None
    path: str | None = None
    palette: PaletteResponse | None = None
    carousel: dict[str, Any] | None = None
    postPack: PostPack | None = None
    error: str | None = None
    llmProvider: str | None = None
    pluginResults: list[dict[str, Any]] = Field(default_factory=list)

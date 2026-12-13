"""CORA Fast: intake → plan → execute → assemble."""

from __future__ import annotations

import asyncio
import uuid
from typing import Any

from app.catalog import resolve_model_id
from app.content import fill_and_layout, normalize_slides
from app.cora.assemble import assemble_carousel, content_from_raw
from app.cora.copy import compose_raw, copy_misses_topic
from app.cora.plan import bind_content_to_plan, build_skeleton_plan, decide_design, object_bindings
from app.cora.plugins import CAROUSEL_BUILT, CarouselBuilt, dispatch
from app.cora.skills import normalize_skill_id
from app.cora.store import save_run
from app.cover_media import resolve_cover_src
from app.fonts import font_for_language, quick_typography
from app.palette import DEFAULT_PALETTE, generate_palette, palette_from_brand
from app.post_pack import generate_post_pack
from app.schemas import CoraRunRequest, CoraRunResponse, PostPack
from app.search import search_arena_for_images

ARENA_BEARER_TOKEN="jUu-wPMJSGwHF1OILLMvEhDhOhYkYVqBzP9tcMunlII"

async def _resolve_images(req: CoraRunRequest) -> list[str]:
    """Cover + image attachments → data URLs; если картинок нет — ищем в Are.na по topic."""
    out: list[str] = []
    seen: set[str] = set()

    async def add(raw: str | None) -> None:
        src = (raw or "").strip()
        if not src or src in seen:
            return
        try:
            resolved = await resolve_cover_src(src)
        except Exception:
            return
        if not resolved or resolved in seen:
            return
        seen.add(src)
        seen.add(resolved)
        out.append(resolved)

    # 1. Cover
    cover_role = next(
        (
            a
            for a in req.attachments
            if a.kind == "image"
            and (a.role or "").lower() == "cover"
            and (a.data_url or "").strip()
        ),
        None,
    )
    if cover_role:
        await add(cover_role.data_url)
    elif (req.cover or "").strip():
        await add(req.cover)

    # 2. Остальные image-вложения
    for att in req.attachments:
        if att.kind != "image":
            continue
        await add(att.data_url)

    # 3. Fallback: ничего не набрали → ищем в Are.na по topic
    if not out and req.slides_count > 0:
        topic = (req.topic or "").strip()
        if topic:
            found = await search_arena_for_images(
                topic,
                req.slides_count,
                bearer_token=ARENA_BEARER_TOKEN,
            )
            for u in found:
                if len(out) >= req.slides_count:
                    break
                await add(u)

    return out


def _seed_from_attachments(req: CoraRunRequest) -> str:
    chunks: list[str] = []
    if (req.seed_text or "").strip():
        chunks.append(req.seed_text.strip())
    for att in req.attachments:
        if att.kind != "text":
            continue
        body = (att.text or "").strip()
        if not body:
            continue
        name = (att.name or "note").strip() or "note"
        chunks.append(f"Attached “{name}”: {body}")
    return "\n\n".join(chunks)[:8000]


def _assign_slide_photos(
    *,
    images: list[str],
    slides_count: int,
    has_cover: bool,
) -> list[str]:
    """Map images onto slide indexes: [0]=cover, then mid slides, never CTA."""
    photos = [""] * slides_count
    if not images:
        return photos
    if has_cover:
        photos[0] = images[0]
        extras = images[1:]
    else:
        extras = images
    mid = list(range(1, max(1, slides_count - 1)))
    for i, src in enumerate(extras):
        if i >= len(mid):
            break
        photos[mid[i]] = src
    return photos

LLM_PROVIDER = "openrouter"


def _new_run_id() -> str:
    return f"cor_{uuid.uuid4().hex[:14]}"


def _brand_dict(req: CoraRunRequest) -> dict[str, Any]:
    if not req.brand_kit:
        return {}
    raw = {
        "palette": req.brand_kit.palette,
        "fonts": req.brand_kit.fonts,
        "voice": req.brand_kit.voice,
        "logoAssetId": req.brand_kit.logo_asset_id,
    }
    return {k: v for k, v in raw.items() if v}


async def run_cora_fast(req: CoraRunRequest) -> CoraRunResponse:
    try:
        model_id = resolve_model_id(req.model_id)
    except PermissionError as exc:
        raise RuntimeError(str(exc)) from exc

    mode = "fast" if req.mode != "fast" else req.mode  # Thinking = phase B
    slides_count = max(1, min(20, req.slides_count))
    cora_run_id = _new_run_id()
    provider = LLM_PROVIDER
    status = "planning"

    base_record: dict[str, Any] = {
        "coraRunId": cora_run_id,
        "userId": req.user_id,
        "status": status,
        "mode": mode,
        "modelId": model_id,
        "intake": req.model_dump(by_alias=True),
        "llmProvider": provider,
    }
    save_run(base_record)

    try:
        skill_id = normalize_skill_id(req.skill_id)
        images = await _resolve_images(req)
        seed_text = _seed_from_attachments(req)
        force_cover = bool(images) or bool((req.cover or "").strip())

        design = decide_design(
            cora_run_id=cora_run_id,
            topic=req.topic,
            slides_count=slides_count,
            skill_id=skill_id,
            force_cover=force_cover,
        )
        design["language"] = req.language

        plan = build_skeleton_plan(
            cora_run_id=cora_run_id,
            mode=mode,
            topic=req.topic,
            language=req.language,
            ratio=req.ratio,
            slides_count=slides_count,
            model_id=model_id,
            brand=_brand_dict(req),
            seed_text=seed_text or None,
            design=design,
        )
        if skill_id:
            plan.setdefault("analysis", {})
            if isinstance(plan["analysis"], dict):
                plan["analysis"]["intent"] = skill_id
                plan["analysis"]["skillId"] = skill_id
        save_run({**base_record, "status": "planning", "plan": plan})

        status = "executing"
        save_run({**base_record, "status": status, "plan": plan})

        design = plan.get("design") or {}
        has_cover = bool(design.get("hasCover", True))

        font_override = font_for_language(req.font, req.language)
        if not font_override and req.brand_kit and req.brand_kit.fonts:
            for candidate in req.brand_kit.fonts:
                font_override = font_for_language(candidate, req.language)
                if font_override:
                    break

        slide_photos = _assign_slide_photos(
            images=images,
            slides_count=slides_count,
            has_cover=has_cover,
        )
        cover_src = slide_photos[0] if has_cover and slide_photos else ""

        mood = str(design.get("mood") or "")
        brand_palette = palette_from_brand(req.brand_kit.palette if req.brand_kit else None)
        # Brand colors are fixed. Otherwise the palette runs while the copy is written.
        palette_task = None
        if brand_palette is None:
            palette_task = asyncio.create_task(
                generate_palette(
                    topic=req.topic,
                    language=req.language,
                    model_id=model_id,
                    mood=mood,
                )
            )

        # The model writes the subject of the topic. Local copy is only the fallback.
        try:
            raw = await fill_and_layout(
                topic=req.topic,
                slides_count=slides_count,
                language=req.language,
                handle=req.handle,
                model_id=model_id,
                plan=plan,
                seed=seed_text,
            )
        except Exception:
            raw = None
        if copy_misses_topic(raw if isinstance(raw, dict) else None, req.topic):
            raw = compose_raw(
                topic=req.topic,
                skill_id=skill_id,
                slides_count=slides_count,
                language=req.language,
            )
        slides = await normalize_slides(
            raw,
            topic=req.topic,
            slides_count=slides_count,
            language=req.language,
            handle=req.handle,
            model_id=model_id,
            plan=plan,
        )

        orientation = {
            "1:1": "square",
            "16:9": "landscape",
        }.get(req.ratio, "portrait")

        if skill_id == "aesthetic" and isinstance(design, dict):
            from app.cora.aesthetic import build_aesthetic_photo_sets

            design["aestheticSeed"] = cora_run_id
            design.pop("aestheticCoverVariant", None)
            design.pop("engine", None)
            photo_sets = await build_aesthetic_photo_sets(
                slides=slides,
                slide_photos=slide_photos,
                topic=req.topic,
                salt=cora_run_id,
                seed=cora_run_id,
                design=design,
                orientation=orientation,
                use_stock=False,
            )
            design["slidePhotoSets"] = photo_sets
            if photo_sets and photo_sets[0] and photo_sets[0][0]:
                cover_src = photo_sets[0][0]
                slide_photos[0] = cover_src
            try:
                from app.cora.aesthetic import build_corner_phrases

                design["cornerPhrases"] = await build_corner_phrases(
                    slides=slides,
                    topic=req.topic,
                    language=req.language,
                    model_id=model_id,
                )
            except Exception:
                design["cornerPhrases"] = []
            plan["design"] = design

        content = content_from_raw(
            raw=raw,
            slides=slides,
            handle=req.handle if req.show_handle else (req.handle or ""),
            cover_src=cover_src,
        )
        if brand_palette is not None:
            palette = brand_palette
        else:
            try:
                palette = await palette_task
            except Exception:
                palette = DEFAULT_PALETTE
        typo_fonts = None
        if skill_id == "aesthetic":
            from app.fonts import AESTHETIC_FONT_CATALOG

            typo_fonts = AESTHETIC_FONT_CATALOG
        typography = quick_typography(
            topic=req.topic,
            mood=mood,
            show_handle=bool(req.show_handle),
            font_override=font_override,
            allowed_fonts=typo_fonts,
            language=req.language,
        )
        if isinstance(design, dict):
            design["typography"] = typography.to_dict()
            design["fontFamily"] = typography.font_family
            design["showHandle"] = typography.show_handle
            plan["design"] = design

        status = "assembling"
        plan = bind_content_to_plan(plan, slides)
        assembled = assemble_carousel(
            content=content,
            ratio=req.ratio,
            palette=palette,
            plan=plan,
            cora_run_id=cora_run_id,
            save=req.save,
            slide_photos=slide_photos,
            typography=typography,
        )
        post_pack_raw = await generate_post_pack(
            topic=req.topic,
            language=req.language,
            handle=req.handle,
            slides=slides,
            model_id=model_id,
            title=str(assembled.get("title") or ""),
        )
        post_pack = PostPack(**post_pack_raw)
        status = "done"
        try:
            plugin_results = await dispatch(
                CAROUSEL_BUILT,
                CarouselBuilt(
                    cora_run_id=cora_run_id,
                    user_id=req.user_id,
                    topic=req.topic,
                    language=req.language,
                    title=str(assembled["title"] or ""),
                    aspect_ratio=str(assembled["aspectRatio"] or req.ratio),
                    width=int(assembled["width"]),
                    height=int(assembled["height"]),
                    carousel=assembled["carousel"],
                    skill_id=skill_id,
                    options=req.plugin_options,
                ),
                requested=req.plugins,
                skip=req.skip_plugins,
            )
        except Exception as exc:  # noqa: BLE001 — рендер не должен ронять готовый билд
            plugin_results = [{"id": "plugins", "ok": False, "error": str(exc)}]
        response = CoraRunResponse(
            coraRunId=cora_run_id,
            status=status,
            mode=mode,  # type: ignore[arg-type]
            modelId=model_id,
            plan=plan,
            objectBindings=object_bindings(plan),
            title=assembled["title"],
            aspectRatio=assembled["aspectRatio"],
            width=assembled["width"],
            height=assembled["height"],
            path=assembled.get("path"),
            palette=assembled["palette"],
            carousel=assembled["carousel"],
            postPack=post_pack,
            llmProvider=provider,
            pluginResults=plugin_results,
        )
        save_run(
            {
                **base_record,
                **response.model_dump(),
                "status": "done",
            }
        )
        return response
    except Exception as exc:
        task = locals().get("palette_task")
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except (Exception, asyncio.CancelledError):
                pass
        err = f"CORA failed ({status}): {exc}"
        save_run(
            {
                **base_record,
                "status": "failed",
                "error": err,
            }
        )
        raise RuntimeError(err) from exc

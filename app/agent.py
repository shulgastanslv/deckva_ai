"""One brief in, layered Fabric slides out."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

import analyze as analyze_mod
import brief as brief_mod
import compose
import config
import intake
import llm
import media
import models
import orchestrator
from search import search_arena_for_images

_MAX_SLIDES = 12


def analyze(payload: dict[str, Any]) -> dict[str, Any]:
    prepared = intake.prepare(payload)
    result = analyze_mod.analyze(
        prepared.topic,
        language=prepared.language,
        answers=prepared.answers,
        context=prepared.topic,
        fmt=prepared.fmt,
        assets=prepared.assets,
    )
    result["language"] = prepared.language
    result["format"] = prepared.fmt
    result["extracted"] = prepared.payload.get("extracted")
    result["sources"] = prepared.payload.get("sources")
    result["suggested_formats"] = prepared.payload.get("suggested_formats")
    return result


def produce(payload: dict[str, Any]) -> dict[str, Any]:
    prepared = intake.prepare(payload)
    fmt = prepared.fmt
    if fmt == "text":
        result = _text(prepared)
    elif fmt == "image":
        result = _image(prepared)
    elif fmt == "ad":
        result = _ad(prepared)
    elif fmt == "video":
        result = _video(prepared)
    elif fmt == "reel":
        result = _video(prepared)
        result["format"] = "reel"
        content = result.get("content")
        if isinstance(content, dict):
            meta = dict(content.get("meta") or {})
            meta["format"] = "reel"
            content["meta"] = meta
    else:
        result = _visual(prepared, "carousel" if fmt not in compose.CANVAS_FOR else fmt)
    result["extracted"] = prepared.payload.get("extracted")
    result["sources"] = {
        "files": (prepared.payload.get("sources") or {}).get("files") or [],
        "facts": (prepared.payload.get("sources") or {}).get("facts") or [],
    }
    result["suggested_formats"] = prepared.payload.get("suggested_formats")
    result["assist"] = _assist(result.get("content") or {}, prepared.language, str(result.get("format") or fmt))
    return result


def _visual(prepared: intake.Prepared, fmt: str) -> dict[str, Any]:
    payload = prepared.payload
    locked = brief_mod.lock(prepared.topic, slides_count=int(payload.get("slides_count") or 0) or None)
    count = _slide_count(fmt, {**payload, "answers": prepared.answers}, locked)
    brand = str(payload.get("brand") or "").strip() or None
    style_name = str(payload.get("style_name") or "").strip() or None
    design = orchestrator.plan_design(
        topic=prepared.topic,
        answers=prepared.answers,
        assets=prepared.assets,
        language=prepared.language,
        fmt=fmt,
        slides_count=count,
        style_name=style_name,
        brand=brand,
    )
    design = orchestrator.write_groups(
        design,
        topic=prepared.topic,
        answers=prepared.answers,
        assets=prepared.assets,
        language=prepared.language,
        fmt=fmt,
        brand=brand,
    )
    design["slides"] = _lock_copy(design["slides"], locked, fmt)
    design["slides"] = _attach_user_images(design["slides"], prepared.assets)
    if fmt == "carousel":
        design["slides"] = _ensure_images(design["slides"], prepared.topic, fmt, str(design.get("style") or ""))
        design["slides"] = _search_images(design["slides"], prepared.topic)
    else:
        if fmt == "presentation":
            design["slides"] = _ensure_images(design["slides"], prepared.topic, fmt, str(design.get("style") or ""))
            design["slides"] = _mix_presentation_images(design["slides"], prepared.topic, prepared.assets)
        else:
            design["slides"] = _render_images(design["slides"], fmt, prepared.assets)
    try:
        design = orchestrator.place_text(design, language=prepared.language, fmt=fmt)
    except Exception:
        pass
    design["slides"] = _lock_copy(design["slides"], locked, fmt)
    meta = {
        "title": design.get("title") or prepared.topic[:80],
        "language": prepared.language,
        "brand": brand or "",
        "showBrand": bool(brand),
        "palette": design["palette"],
        "fonts": design["fonts"],
        "layer_direction": design.get("layer_direction") or "",
        "format": fmt,
        "style": str(design.get("style") or style_name or "custom"),
        "direction": design.get("direction") or "",
        "model": "are.na" if fmt == "carousel" else "mixed" if fmt == "presentation" else models.image_for(fmt),
    }
    fabric = compose.build_fabric(meta, design["slides"])
    slides = [
        {
            "heading": slide.get("heading") or "",
            "about": slide.get("about") or "",
            "imageUrl": slide.get("imageUrl") or None,
            "imagePrompt": slide.get("imagePrompt") or "",
            "layout": slide.get("layout"),
            "groups": slide.get("groups") or [],
        }
        for slide in design["slides"]
    ]
    return {
        "format": fmt,
        "language": prepared.language,
        "style": meta["style"],
        "brand": brand,
        "content": {"meta": fabric["meta"], "title": meta["title"], "slides": slides},
        "fabric": fabric,
        "canvas": {"format": compose.canvas_id(fmt)},
        "media": {
            "kind": "image",
            "model": "are.na" if fmt == "carousel" else "mixed" if fmt == "presentation" else models.image_for(fmt),
            "images": [{"url": slide.get("imageUrl"), "prompt": slide.get("imagePrompt")} for slide in slides if slide.get("imageUrl")],
        },
        "brief": {"answers": prepared.answers},
    }


def _text(prepared: intake.Prepared) -> dict[str, Any]:
    plan = llm.chat_json(
        system=(
            "Write a social post. Return JSON only: "
            '{"title":"","hook":"","body":"","cta":"","hashtags":[]}. '
            "Use only facts from the brief. Write in the request language."
        ),
        user=f"Language: {prepared.language}\nBrief:\n{prepared.topic}\nAnswers:\n" + ("\n".join(prepared.answers) or "- none"),
        temperature=0.45,
        timeout=90,
        title="agent-text",
    )
    content = {
        "meta": {"title": plan.get("title") or prepared.topic[:80], "language": prepared.language, "format": "text"},
        "title": plan.get("title") or "",
        "hook": plan.get("hook") or "",
        "body": plan.get("body") or "",
        "cta": plan.get("cta") or "",
        "hashtags": plan.get("hashtags") or [],
    }
    return {"format": "text", "language": prepared.language, "content": content, "brief": {"answers": prepared.answers}}


_AD_PLAN_SYSTEM = """You write one finished advertising creative for an image model.
Return JSON only:
{"headline":"","line":"","cta":"","brand":"","subject":"","prompt":"","caption":""}
Rules:
- headline, line, cta, and caption use the request language.
- headline is the offer: 1 to 6 words, concrete, no slogan soup.
- line is optional and at most 8 words. cta is optional and at most 3 words.
- brand is the brand name if the brief has one, otherwise empty.
- subject is the real product, person, or object of the ad, in English.
- prompt is an English scene description for the picture: hero subject, color field, camera, light. Do not put the final headline inside prompt; the renderer will place the exact copy.
- Use only facts from the brief. Do not invent prices, discounts, ratings, or statistics.
- caption is one sentence for the chat, in the request language.
"""

_AD_IMAGE_RULES = """Create one finished square advertising creative, not a raw photo and not a slide mockup.
Canvas: 1:1 paid-social ad, edge to edge, print-sharp, campaign quality.
Look: contemporary designer poster, the kind a brand would run as a target ad. Clean, expensive, minimal.
Do not make a 2000s banner, a flyer collage, a website screenshot, a UI mockup, a presentation slide, or a stock photo with a caption bar.

Composition:
- One hero subject only. The product, person, or object is the visual center and occupies about 40 to 60 percent of the frame.
- Keep a clear focal point. No secondary scenes, no grid of products, no before/after split, no inset photos.
- Leave quiet margins, about 6 to 8 percent on every side. Nothing important touches the edge.
- Align type to a simple poster grid: top, center, or lower third. Do not scatter words around the frame.
- Text may sit near the subject, but never cover the face, logo mark of the product, or the key silhouette.
- If the subject is a person, show a real gesture and a readable face. If it is a product, show the real object, not a metaphor.

Background and color:
- Use one dominant color field or a very simple two-stop gradient in that same hue.
- Prefer a saturated campaign color: cobalt, persimmon, cherry, wasabi, plum, black, or clean white.
- The field must stay calm. No busy scenery, no patterned wallpaper, no lens-flare soup, no particles explosion.
- Keep strong contrast between type and the field. Dark type on a light field, or light type on a dark field.
- Use at most one accent color, and only for a single word, a small rule, or the CTA.

Hero treatment:
- Studio or controlled advertising light. Soft shadow under the subject is allowed.
- The subject is sharp, tactile, and photographic. No plastic CGI skin, no extra fingers, no warped logos on the product.
- Isolate the subject cleanly against the color field. No room interior unless the brief is explicitly about a place.
- Crop with intent: full product, three-quarter product, or a confident portrait. No random extreme macro unless the brief asks for it.

Typography and copy:
- Render the exact headline, supporting line, CTA, and brand given below. Do not rewrite, translate, or invent extra claims.
- Headline is huge, bold, geometric sans-serif, tight leading, and instantly readable at thumbnail size.
- Supporting line is small and quiet. CTA is smaller still, or omitted if none is given.
- Brand or logo word sits small in a corner. It never competes with the headline.
- Spell every word correctly, including Cyrillic. No melted letters, no extra glyphs, no mirrored text, no fake alphabet.
- Do not add lorem ipsum, hashtags, URLs, QR codes, app-store badges, star ratings, or legal paragraphs unless the brief contains them.
- Do not add a second headline, a paragraph, or a list of benefits.

Hierarchy:
- The eye reads: headline or offer, then hero subject, then brand or CTA.
- One message only. The ad must be understandable in one glance.
- Prefer the offer as type and the product as image. Do not repeat the same sentence three times.

Finish:
- No watermark, no mockup frame, no phone bezel, no drop-shadow card, no torn paper, no sticker bomb, no 3D chrome type.
- No extra logos besides the given brand. No social-network UI.
- Keep the image self-contained: a viewer should recognize it as an advertisement without surrounding interface.
"""


def _ad_copy_block(plan: dict[str, Any], brand: str | None, language: str) -> str:
    headline = str(plan.get("headline") or "").strip()
    line = str(plan.get("line") or "").strip()
    cta = str(plan.get("cta") or "").strip()
    name = str(plan.get("brand") or brand or "").strip()
    rows = [
        f"On-image language: {language}.",
        f"Exact headline: {headline or '-'}",
        f"Exact supporting line: {line or '-'}",
        f"Exact CTA: {cta or '-'}",
        f"Exact brand: {name or '-'}",
    ]
    return "\n".join(rows)


def _ad(prepared: intake.Prepared) -> dict[str, Any]:
    brand = str(prepared.payload.get("brand") or "").strip() or None
    plan = llm.chat_json(
        system=_AD_PLAN_SYSTEM,
        user=(
            f"Language: {prepared.language}\nBrand: {brand or '-'}\n"
            f"Brief:\n{prepared.topic}\nAnswers:\n" + ("\n".join(prepared.answers) or "- none")
        ),
        temperature=0.45,
        timeout=60,
        title="agent-ad",
    )
    scene = str(plan.get("prompt") or plan.get("subject") or prepared.topic).strip()
    prompt = (
        f"{scene}\nSubject: {plan.get('subject') or prepared.topic}.\n"
        f"{_ad_copy_block(plan, brand, prepared.language)}\n\n{_AD_IMAGE_RULES}"
    )
    media_result = media.generate_image(
        prompt,
        model=models.image_for("ad"),
        aspect_ratio="1:1",
        resolution="2K",
        references=_refs(prepared),
    )
    images = media_result.get("images") or []
    first = images[0] if images and isinstance(images[0], dict) else {}
    url = str(first.get("url") or "")
    if not url and first.get("b64_json"):
        url = "data:image/png;base64," + str(first.get("b64_json"))
    headline = str(plan.get("headline") or "").strip()
    caption = str(plan.get("caption") or headline or prepared.topic[:80]).strip()
    return {
        "format": "ad",
        "language": prepared.language,
        "style": "poster",
        "brand": brand,
        "content": {
            "meta": {"title": caption[:80], "language": prepared.language, "format": "ad"},
            "title": caption[:80],
            "prompt": prompt,
            "caption": caption,
            "slides": [{
                "heading": headline,
                "about": str(plan.get("line") or "").strip(),
                "imageUrl": url or None,
                "imagePrompt": prompt,
            }],
        },
        "media": media_result,
        "brief": {"answers": prepared.answers},
    }


def _image(prepared: intake.Prepared) -> dict[str, Any]:
    plan = llm.chat_json(
        system=(
            "Write one image prompt for Nano Banana. Return JSON only: "
            '{"prompt":"","caption":""}. The prompt is English and must not ask for letters or captions. '
            "The caption is in the request language."
        ),
        user=f"Language: {prepared.language}\nBrief:\n{prepared.topic}",
        temperature=0.4,
        timeout=60,
        title="agent-image",
    )
    prompt = _photo_prompt(str(plan.get("prompt") or prepared.topic), prepared.topic)
    media_result = media.generate_image(
        prompt,
        model=models.for_task("image"),
        aspect_ratio=str(prepared.payload.get("aspect_ratio") or "3:4"),
        resolution="2K",
        references=_refs(prepared),
    )
    return {
        "format": "image",
        "language": prepared.language,
        "content": {
            "meta": {"title": plan.get("caption") or prepared.topic[:80], "language": prepared.language, "format": "image"},
            "prompt": prompt,
            "caption": plan.get("caption") or "",
        },
        "media": media_result,
        "brief": {"answers": prepared.answers},
    }


def _video(prepared: intake.Prepared) -> dict[str, Any]:
    plan = llm.chat_json(
        system=(
            "Write one Seedance video prompt. Return JSON only: "
            '{"prompt":"","caption":"","duration":5}. The prompt is English and must not ask for on-screen text. '
            "The caption is in the request language."
        ),
        user=f"Language: {prepared.language}\nBrief:\n{prepared.topic}",
        temperature=0.4,
        timeout=60,
        title="agent-video",
    )
    prompt = str(plan.get("prompt") or prepared.topic).strip()
    duration = int(prepared.payload.get("duration") or plan.get("duration") or 5)
    media_result = media.submit_video(
        prompt,
        model=models.for_task("video"),
        duration=duration,
        aspect_ratio=str(prepared.payload.get("aspect_ratio") or "9:16"),
        resolution=str(prepared.payload.get("resolution") or "720p"),
    )
    return {
        "format": "video",
        "language": prepared.language,
        "content": {
            "meta": {"title": plan.get("caption") or prepared.topic[:80], "language": prepared.language, "format": "video"},
            "prompt": prompt,
            "caption": plan.get("caption") or "",
            "duration": duration,
        },
        "media": media_result,
        "brief": {"answers": prepared.answers},
    }


def _slide_count(fmt: str, payload: dict[str, Any], locked: dict[str, Any]) -> int:
    if fmt == "reel":
        return 4
    wanted = (
        analyze_mod.parse_slides_count(payload.get("answers") if isinstance(payload.get("answers"), list) else None)
        or locked.get("slides_count")
        or payload.get("slides_count")
        or (8 if fmt == "presentation" else 6)
    )
    return max(1, min(_MAX_SLIDES, int(wanted)))


def _lock_copy(slides: list[dict[str, Any]], locked: dict[str, Any], fmt: str) -> list[dict[str, Any]]:
    out = [dict(slide) for slide in slides]
    for item in locked.get("slides") or []:
        index = int(item.get("index") or 0) - 1
        if index < 0 or index >= len(out):
            continue
        heading = str(item.get("heading") or "").strip()
        about = str(item.get("about") or "").strip()
        if heading:
            out[index]["heading"] = heading
            out[index] = _replace_kind(out[index], "heading", heading, fmt, index)
        if about:
            out[index]["about"] = about
            out[index] = _replace_kind(out[index], "body", about, fmt, index)
    return out


def _replace_kind(slide: dict[str, Any], kind: str, text: str, fmt: str, index: int) -> dict[str, Any]:
    groups = []
    replaced = False
    for group in slide.get("groups") or []:
        items = []
        for item in group.get("items") or []:
            next_item = dict(item)
            if not replaced and next_item.get("kind") == kind:
                next_item["text"] = text
                replaced = True
            items.append(next_item)
        groups.append({**group, "items": items})
    if not replaced:
        if not groups:
            groups = [{"id": "copy", "box": compose.preset_groups("stack", fmt)[0]["box"], "items": []}]
        groups[0]["items"] = [{"kind": kind, "text": text, "size": 56 if kind == "heading" else 28, "align": "left", "weight": "bold" if kind == "heading" else "normal", "font": "display" if kind == "heading" else "body", "prompt": "", "src": "", "about": "", "color": ""}, *groups[0].get("items", [])]
    return compose.normalize_slide({**slide, "groups": groups}, index, fmt)


def _attach_user_images(slides: list[dict[str, Any]], assets: list[str]) -> list[dict[str, Any]]:
    pending = [item for item in assets if item]
    if not pending:
        return slides
    out = []
    cursor = 0
    for slide in slides:
        groups = []
        used = False
        for group in slide.get("groups") or []:
            items = []
            for item in group.get("items") or []:
                next_item = dict(item)
                if not used and next_item.get("kind") == "image" and cursor < len(pending):
                    next_item["src"] = pending[cursor]
                    cursor += 1
                    used = True
                items.append(next_item)
            groups.append({**group, "items": items})
        image = next((item.get("src") for group in groups for item in group.get("items") or [] if item.get("kind") == "image" and item.get("src")), "")
        out.append({**slide, "groups": groups, "imageUrl": image or slide.get("imageUrl") or ""})
    return out


def _ensure_images(slides: list[dict[str, Any]], topic: str, fmt: str, style_id: str = "") -> list[dict[str, Any]]:
    out = []
    for index, slide in enumerate(slides):
        groups = [{**group, "items": [dict(item) for item in group.get("items") or []]} for group in slide.get("groups") or []]
        prompt = str(slide.get("imagePrompt") or slide.get("heading") or topic).strip() or topic
        layout = str(slide.get("layout") or "")
        if layout == "fullbleed":
            layout = "split"
            slide = {**slide, "layout": layout}
        if fmt == "presentation" and layout not in {"cover", "split"}:
            out.append(compose.normalize_slide({**slide, "groups": groups}, index, fmt))
            continue
        has_image = False
        for group in groups:
            for item in group.get("items") or []:
                if item.get("kind") != "image":
                    continue
                has_image = True
                if not str(item.get("prompt") or "").strip():
                    item["prompt"] = prompt
        if not has_image:
            media_box = next((preset["box"] for preset in compose.preset_groups(str(slide.get("layout") or "cover"), fmt) if preset["id"] == "media"), {"x": 0.08, "y": 0.52, "w": 0.84, "h": 0.36})
            groups.append({"id": "media", "box": media_box, "items": [{"kind": "image", "prompt": prompt, "src": "", "text": "", "about": "", "size": 28, "align": "left", "weight": "normal", "font": "body", "color": ""}]})
        image_count = sum(1 for group in groups for item in group.get("items") or [] if item.get("kind") == "image")
        if style_id in {"collage", "zine", "scrapbook"} and image_count < 2:
            groups.append({"id": "media-2", "box": {"x": 0.48, "y": 0.28, "w": 0.44, "h": 0.34}, "items": [{"kind": "image", "prompt": prompt, "src": "", "text": "", "about": "", "size": 28, "align": "left", "weight": "normal", "font": "body", "color": ""}]})
        out.append(compose.normalize_slide({**slide, "groups": groups}, index, fmt))
    return out


def _clone_slides(slides: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{**slide, "groups": [{**group, "items": [dict(item) for item in group.get("items") or []]} for group in slide.get("groups") or []]} for slide in slides]


def _search_one(topic: str, heading: str, prompt: str, used: set[str]) -> str:
    token = config.optional_env("ARENA_TOKEN")
    if not token:
        return ""
    try:
        found = search_arena_for_images(
            topic,
            1,
            bearer_token=token,
            image_prompt=prompt,
            heading=heading,
            exclude_urls=used,
        )
    except Exception:
        return ""
    return found[0] if found else ""


def _generate_one(item: dict[str, Any], fmt: str, assets: list[str], topic: str) -> str:
    prompt = _photo_prompt(str(item.get("prompt") or ""), topic or str(item.get("text") or ""))
    try:
        result = media.generate_image(
            prompt,
            model=models.image_for(fmt),
            aspect_ratio=compose.aspect_for(fmt),
            references=[asset for asset in assets if asset][:4],
            resolution="2K",
        )
    except Exception:
        return ""
    images = result.get("images") or []
    first = images[0] if images and isinstance(images[0], dict) else {}
    url = str(first.get("url") or "")
    if not url and first.get("b64_json"):
        url = "data:image/png;base64," + str(first.get("b64_json"))
    return url


def _mix_presentation_images(slides: list[dict[str, Any]], topic: str, assets: list[str]) -> list[dict[str, Any]]:
    jobs = compose.image_jobs(slides)
    if not jobs:
        return slides
    out = _clone_slides(slides)
    used: set[str] = set()
    for slide_index, group_index, item_index, item in jobs:
        current = out[slide_index]["groups"][group_index]["items"][item_index]
        if current.get("src"):
            continue
        prompt = str(item.get("prompt") or item.get("text") or topic)
        heading = str(out[slide_index].get("heading") or "")
        prefer_search = slide_index % 2 == 0
        url = ""
        if prefer_search:
            url = _search_one(topic, heading, prompt, used) or _generate_one(item, "presentation", assets, topic)
        else:
            url = _generate_one(item, "presentation", assets, topic) or _search_one(topic, heading, prompt, used)
        if not url:
            continue
        current["src"] = url
        used.add(url)
        if not out[slide_index].get("imageUrl"):
            out[slide_index]["imageUrl"] = url
    return out


def _search_images(slides: list[dict[str, Any]], topic: str) -> list[dict[str, Any]]:
    jobs = compose.image_jobs(slides)
    if not jobs:
        return slides
    token = config.require_env("ARENA_TOKEN")
    used: set[str] = set()
    out = [{**slide, "groups": [{**group, "items": [dict(item) for item in group.get("items") or []]} for group in slide.get("groups") or []]} for slide in slides]
    for slide_index, group_index, item_index, item in jobs:
        prompt = str(item.get("prompt") or item.get("text") or topic)
        found = search_arena_for_images(
            topic,
            1,
            bearer_token=token,
            image_prompt=prompt,
            heading=str(out[slide_index].get("heading") or ""),
            exclude_urls=used,
        )
        if not found:
            continue
        url = found[0]
        used.add(url)
        out[slide_index]["groups"][group_index]["items"][item_index]["src"] = url
        if not out[slide_index].get("imageUrl"):
            out[slide_index]["imageUrl"] = url
    return out


def _render_images(slides: list[dict[str, Any]], fmt: str, assets: list[str]) -> list[dict[str, Any]]:
    jobs = compose.image_jobs(slides)
    if not jobs:
        return slides
    aspect = compose.aspect_for(fmt)
    refs = [item for item in assets if item][:4]

    def one(job: tuple[int, int, int, dict[str, Any]]) -> tuple[int, int, int, str]:
        slide_index, group_index, item_index, item = job
        prompt = _photo_prompt(str(item.get("prompt") or ""), str(item.get("text") or ""))
        try:
            result = media.generate_image(prompt, model=models.image_for(fmt), aspect_ratio=aspect, references=refs, resolution="2K")
        except Exception:
            return slide_index, group_index, item_index, ""
        images = result.get("images") or []
        first = images[0] if images and isinstance(images[0], dict) else {}
        url = str(first.get("url") or "")
        if not url and first.get("b64_json"):
            url = "data:image/png;base64," + str(first.get("b64_json"))
        return slide_index, group_index, item_index, url

    workers = min(3, max(1, len(jobs)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rendered = list(pool.map(one, jobs))
    out = [{**slide, "groups": [{**group, "items": [dict(item) for item in group.get("items") or []]} for group in slide.get("groups") or []]} for slide in slides]
    for slide_index, group_index, item_index, url in rendered:
        if not url:
            continue
        out[slide_index]["groups"][group_index]["items"][item_index]["src"] = url
        if not out[slide_index].get("imageUrl"):
            out[slide_index]["imageUrl"] = url
    return out


def _photo_prompt(prompt: str, topic: str) -> str:
    subject = prompt.strip() or topic
    return (
        f"{subject}. Photograph or clean visual strictly about: {topic}. "
        "Leave a quiet area for a headline. "
        "No text, no letters, no words, no captions, no logos, no watermarks."
    )[:1800]


def _refs(prepared: intake.Prepared) -> list[str]:
    refs: list[str] = []
    for item in [*(prepared.assets or []), *(prepared.references or [])]:
        if item and item not in refs:
            refs.append(item)
        if len(refs) >= 4:
            break
    return refs


def _assist(content: dict[str, Any], language: str, fmt: str) -> dict[str, Any]:
    slides = [slide for slide in (content.get("slides") or []) if isinstance(slide, dict)]
    heading = str((slides[0].get("heading") if slides else content.get("hook") or content.get("title") or content.get("caption") or "")).strip()
    body = str(content.get("body") or content.get("caption") or "").strip()
    if not body and slides:
        body = " ".join(str(slide.get("about") or "").strip() for slide in slides if slide.get("about"))
    return {
        "caption": "\n\n".join(part for part in (heading, body[:280]) if part),
        "hashtags": [],
        "cta": str(content.get("cta") or (slides[-1].get("heading") if slides else "")).strip(),
        "hooks": [heading] if heading else [],
        "language": language,
        "format": fmt,
    }

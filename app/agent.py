"""One brief in, layered Fabric slides out."""
from __future__ import annotations

import random
import threading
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
import pins
import styles
from search import search_arena_for_images, search_style_references

_MAX_SLIDES = 12
_TEMPLATE_SEARCH = {
    "carousel": (
        "instagram carousel design",
        "editorial social slide",
        "poster carousel typography",
        "lookbook carousel layout",
        "collage instagram post",
        "minimal carousel design",
        "magazine cover carousel",
        "photo essay carousel",
        "brutalist social post",
        "fashion lookbook slide",
    ),
    "presentation": (
        "presentation slide design",
        "pitch deck layout",
        "editorial presentation",
        "swiss grid slide",
        "portfolio presentation",
        "creative keynote slide",
        "magazine inspired slides",
        "minimal pitch deck",
        "brutalist presentation",
        "studio portfolio deck",
    ),
}


def _fresh_direction(fmt: str, style: str) -> str:
    if style:
        return style
    pool = _TEMPLATE_SEARCH.get(fmt) or _TEMPLATE_SEARCH["carousel"]
    return random.choice(pool)


def _style_queries(style: str, fmt: str, topic: str = "") -> list[str]:
    pool = list(_TEMPLATE_SEARCH.get(fmt) or ())
    random.shuffle(pool)
    subject = " ".join(str(topic or "").split()[:5])
    fallback = [
        f"{style} {fmt} design".strip(),
        pool[0] if pool else f"{fmt} layout",
        f"{style} layout".strip(),
    ]
    if subject:
        fallback.append(f"{style} {subject}"[:80])
    try:
        raw = llm.chat_json(
            system=(
                "You collect one complete visual reference for a deck. "
                "Return JSON only: {\"queries\":[\"\",\"\",\"\"]}. "
                "Each query is a short Are.na search for a full carousel or a full presentation: several slides of the same deck, not a single poster and not a plain photograph. "
                "Ask for the whole sequence: cover, inner slides, and closing slide. "
                "Use the topic only as mood."
            ),
            user=f"Direction: {style}\nFormat: {fmt}\nTopic: {topic or '-'}",
            temperature=0.9,
            timeout=40,
            title="style-reference-queries",
            model=models.for_task("analyze"),
        )
    except Exception:
        return fallback[:4]
    queries = [str(item).strip() for item in (raw.get("queries") or []) if str(item).strip()]
    merged = list(dict.fromkeys([*queries, *fallback]))
    return merged[:5] or fallback[:4]


def _read_style_references(style: str, references: list[str]) -> tuple[str, dict[str, str]]:
    if not references:
        return "", {}
    try:
        raw = llm.chat_json(
            system=(
                "Read these slides as one full carousel or one full presentation. "
                "Return JSON only: {\"notes\":\"\",\"palette\":{\"bg\":\"#FFFFFF\",\"text\":\"#111111\",\"secondary\":\"#3A3A3A\",\"accent\":\"#FF5C34\"}}. "
                "Describe every slide in order: layout, margins, type scale, photo crop, alignment, and contrast. "
                "Palette is the shared color system of this deck, as hex. Prefer the bright field, type, and accent you see. "
                "Do not copy any words from the images. The designer must rebuild this same deck with new copy."
            ),
            user=[
                {"type": "text", "text": f"Requested direction: {style}"},
                *[{"type": "image_url", "image_url": {"url": url}} for url in references[:6]],
            ],
            temperature=0.2,
            timeout=60,
            title="style-reference-read",
            model=models.for_task("vision"),
        )
    except Exception:
        return "", {}
    palette = raw.get("palette") if isinstance(raw.get("palette"), dict) else {}
    return str(raw.get("notes") or "").strip()[:1200], {key: str(palette.get(key) or "") for key in ("bg", "text", "secondary", "accent")}


def collect_style_references(
    *,
    topic: str,
    style_name: str | None,
    answers: list[str],
    fmt: str,
    references: list[str],
    always: bool = False,
) -> tuple[str, list[str], str, dict[str, str]]:
    style = styles.requested(topic, style_name, answers, fmt)
    found = [item for item in references if item][:6]
    if fmt not in {"carousel", "presentation"}:
        return style, found, "", {}
    if not style and not always:
        return "", found, "", {}
    direction = _fresh_direction(fmt, style)
    if not found:
        token = config.optional_env("ARENA_TOKEN")
        if token:
            try:
                found = search_style_references(_style_queries(direction, fmt, topic), 6, bearer_token=token)
            except Exception:
                found = []
    notes, palette = _read_style_references(direction, found)
    return style or direction, found, notes, palette


def analyze(payload: dict[str, Any]) -> dict[str, Any]:
    prepared = intake.prepare(payload)
    style, references, notes, _palette = collect_style_references(
        topic=prepared.topic,
        style_name=str(prepared.payload.get("style_name") or "").strip() or None,
        answers=prepared.answers,
        fmt=prepared.fmt,
        references=prepared.references,
    )
    result = analyze_mod.analyze(
        prepared.topic,
        language=prepared.language,
        answers=prepared.answers,
        context=prepared.topic,
        fmt=prepared.fmt,
        assets=prepared.assets,
        style_rules=notes or None,
    )
    brief = dict(result.get("brief") or {})
    if style:
        brief["style"] = style
    if references:
        brief["references"] = references
    result["brief"] = brief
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
    show_numbers = analyze_mod.parse_numbering(prepared.answers) is True
    style, references, style_notes, reference_palette = collect_style_references(
        topic=prepared.topic,
        style_name=style_name,
        answers=prepared.answers,
        fmt=fmt,
        references=prepared.references,
        always=fmt in {"carousel", "presentation"},
    )
    design = orchestrator.plan_design(
        topic=prepared.topic,
        answers=prepared.answers,
        assets=prepared.assets,
        language=prepared.language,
        fmt=fmt,
        slides_count=count,
        style_name=style or style_name,
        brand=brand,
        references=references,
        style_notes=style_notes,
        reference_palette=reference_palette,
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
    design["slides"] = _pad_slides(design["slides"], count, fmt, prepared.topic)
    design["slides"] = _finish_thoughts(design["slides"], fmt)
    design["slides"] = _lock_copy(design["slides"], locked, fmt)
    design["slides"] = _attach_user_images(design["slides"], prepared.assets)
    if fmt == "carousel":
        design["slides"], photo_filter = pins.search_pins(
            design["slides"],
            topic=prepared.topic,
            assets=prepared.assets,
        )
        design["slides"], _, pin_fonts = pins.convert_pins(design["slides"], language=prepared.language)
        design["slides"] = [
            compose.add_illustration(compose.structure_blocks(slide, "carousel"), "carousel", prepared.topic)
            for slide in design["slides"]
        ]
        design["slides"] = _fill_missing_images(
            design["slides"],
            "carousel",
            prepared.assets,
            prepared.topic,
        )
        design["photo_filter"] = photo_filter["id"]
        if pin_fonts and not references:
            design["fonts"] = compose.fonts_of({**design["fonts"], **{key: pin_fonts[key] for key in ("display", "body") if pin_fonts.get(key)}})
        if any(not pins.photo_led(slide) for slide in design["slides"]):
            try:
                placed = orchestrator.place_text(design, language=prepared.language, fmt=fmt)
                design["slides"] = [
                    before if pins.photo_led(before) and before.get("imageUrl") else after
                    for before, after in zip(design["slides"], placed["slides"])
                ]
            except Exception:
                pass
    else:
        if fmt == "presentation":
            design["slides"] = [
                compose.add_illustration(compose.structure_blocks(slide, fmt), fmt, prepared.topic)
                for slide in design["slides"]
            ]
            design["slides"] = _ensure_images(design["slides"], prepared.topic, fmt)
            design["slides"] = _mix_presentation_images(design["slides"], prepared.topic, prepared.assets)
            design["slides"] = _fill_missing_images(design["slides"], "presentation", prepared.assets, prepared.topic)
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
        "showNumbers": show_numbers,
        "palette": design["palette"],
        "fonts": design["fonts"],
        "layer_direction": design.get("layer_direction") or "",
        "format": fmt,
        "style": str(design.get("style") or style or style_name or "custom"),
        "direction": design.get("direction") or style_notes[:120],
        "from_pins": fmt == "carousel",
        "follow_layout": fmt in {"carousel", "presentation"},
        "style_notes": style_notes,
        "photo_filter": design.get("photo_filter") or "",
        "model": "mixed" if fmt in {"carousel", "presentation"} else models.image_for(fmt),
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
            "model": "mixed" if fmt in {"carousel", "presentation"} else models.image_for(fmt),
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
    title = str(plan.get("title") or prepared.topic[:80]).strip()
    content = {
        "meta": {"title": title, "language": prepared.language, "format": "text"},
        "title": title,
        "hook": str(plan.get("hook") or "").strip(),
        "body": str(plan.get("body") or "").strip(),
        "cta": str(plan.get("cta") or "").strip(),
        "hashtags": [str(tag).strip() for tag in (plan.get("hashtags") or []) if str(tag).strip()],
    }
    fabric = compose.build_post_fabric(
        {"title": title, "language": prepared.language, "format": "text", "fonts": {"display": "Manrope", "body": "Manrope"}},
        content,
    )
    return {"format": "text", "language": prepared.language, "content": content, "fabric": fabric, "brief": {"answers": prepared.answers}}


_AD_PLAN_SYSTEM = """You write one finished advertising creative for an image model.
Return JSON only:
{"subject":"","prompt":"","caption":""}
Rules:
- caption uses the request language and is one sentence for the chat.
- subject is the real product, person, or object of the ad, in English.
- prompt is an English scene description for the picture: hero subject, color field, camera, light.
- The picture itself has no words. Do not put a headline, CTA, brand name, slogan, or any letters into prompt.
- Use only facts from the brief. Do not invent prices, discounts, ratings, or statistics.
"""

_AD_IMAGE_RULES = """Create one finished square advertising creative, not a raw photo and not a slide mockup.
Canvas: 1:1 paid-social ad, edge to edge, print-sharp, campaign quality.
Look: contemporary designer poster, the kind a brand would run as a target ad. Clean, expensive, minimal.
Do not make a 2000s banner, a flyer collage, a website screenshot, a UI mockup, a presentation slide, or a stock photo with a caption bar.

STRICTLY NO TEXT:
- The image contains zero text. No headline, no supporting line, no CTA, no brand word, no slogan, no caption, no price, no hashtag, no URL, no QR code.
- No letters, no numbers used as copy, no Cyrillic, no Latin, no fake alphabet, no handwriting, no neon sign, no packaging copy, no label, no logo wordmark.
- No typography of any kind. The offer is communicated only by the subject, color field, crop, and light.
- If a product would normally show a readable label, turn the label away, crop it out, or keep it blank and unreadable.

Composition:
- One hero subject only. The product, person, or object is the visual center and occupies about 40 to 60 percent of the frame.
- Keep a clear focal point. No secondary scenes, no grid of products, no before/after split, no inset photos.
- Leave quiet margins, about 6 to 8 percent on every side. Nothing important touches the edge.
- If the subject is a person, show a real gesture and a readable face. If it is a product, show the real object, not a metaphor.

Background and color:
- Use one dominant color field or a very simple two-stop gradient in that same hue.
- Prefer a saturated campaign color: cobalt, persimmon, cherry, wasabi, plum, black, or clean white.
- The field must stay calm. No busy scenery, no patterned wallpaper, no lens-flare soup, no particles explosion.
- Use at most one accent color in the set, lighting, or a small graphic shape. Never use type as the accent.

Hero treatment:
- Studio or controlled advertising light. Soft shadow under the subject is allowed.
- The subject is sharp, tactile, and photographic. No plastic CGI skin, no extra fingers, no warped product marks.
- Isolate the subject cleanly against the color field. No room interior unless the brief is explicitly about a place.
- Crop with intent: full product, three-quarter product, or a confident portrait. No random extreme macro unless the brief asks for it.

Hierarchy:
- The eye reads the hero subject first. One visual message only. The ad must be understandable in one glance without any words.
- Do not add badges, stickers, price tags, rating stars, app-store marks, or legal paragraphs.

Finish:
- No watermark, no mockup frame, no phone bezel, no drop-shadow card, no torn paper, no sticker bomb, no 3D chrome type.
- No logos, no social-network UI, no buttons that look like a CTA.
- Keep the image self-contained: a viewer should recognize it as an advertisement without surrounding interface and without reading anything.
"""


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
        "No text, no letters, no words, no captions, no logos, no watermarks.\n\n"
        f"{_AD_IMAGE_RULES}"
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
    caption = str(plan.get("caption") or prepared.topic[:80]).strip()
    fabric = compose.build_ad_fabric(
        {"title": caption[:80], "language": prepared.language, "format": "ad", "fonts": {"display": "Manrope", "body": "Manrope"}},
        url,
    )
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
                "heading": caption,
                "about": "",
                "imageUrl": url or None,
                "imagePrompt": prompt,
            }],
        },
        "fabric": fabric,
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


def _pad_slides(slides: list[dict[str, Any]], count: int, fmt: str, topic: str) -> list[dict[str, Any]]:
    out = [dict(slide) for slide in slides]
    while len(out) < count:
        index = len(out)
        out.append(compose.normalize_slide({"layout": "cover" if index == 0 else "stack", "heading": topic[:80]}, index, fmt))
    return out[:count]


def _finish_thoughts(slides: list[dict[str, Any]], fmt: str) -> list[dict[str, Any]]:
    out = []
    for index, slide in enumerate(slides):
        groups = [{**group, "items": [dict(item) for item in group.get("items") or []]} for group in slide.get("groups") or []]
        has_thought = any(item.get("kind") in {"body", "list", "quote", "card"} and str(item.get("text") or item.get("about") or "").strip() for group in groups for item in group.get("items") or [])
        about = str(slide.get("about") or "").strip()
        heading = str(slide.get("heading") or "").strip()
        if not has_thought and (about or heading):
            text = about or heading
            kind = "list" if compose._looks_like_list(text) else "body"
            target = next((group for group in groups if group.get("id") in {"copy", "paragraph", "list"}), None)
            item = {"kind": kind, "text": text, "size": 40 if fmt == "presentation" else 34, "align": "left", "weight": "normal", "font": "body", "prompt": "", "src": "", "about": "", "color": ""}
            if target:
                target["items"].append(item)
            else:
                groups.append({"id": "paragraph" if kind == "body" else "list", "box": {"x": 0.08, "y": 0.42, "w": 0.84, "h": 0.28}, "items": [item]})
        out.append(compose.normalize_slide({**slide, "groups": groups, "about": about or heading}, index, fmt))
    return out


def _fill_missing_images(slides: list[dict[str, Any]], fmt: str, assets: list[str], topic: str) -> list[dict[str, Any]]:
    out = _clone_slides(slides)
    used: set[str] = {
        str(item.get("src") or "")
        for slide in out
        for group in slide.get("groups") or []
        for item in group.get("items") or []
        if item.get("kind") == "image" and item.get("src")
    }
    lock = threading.Lock()

    def one(pair: tuple[int, dict[str, Any]]) -> tuple[int, dict[str, Any]]:
        index, slide = pair
        image = next((item for group in slide.get("groups") or [] for item in group.get("items") or [] if item.get("kind") == "image"), None)
        if not image:
            return index, slide
        if image.get("src"):
            slide["imageUrl"] = image.get("src")
            return index, slide
        prompt = str(image.get("prompt") or slide.get("imagePrompt") or slide.get("heading") or topic)
        url = _generate_one({"prompt": prompt, "role": image.get("role") or "illustration"}, fmt, assets, topic) or _search_one(topic, str(slide.get("heading") or ""), prompt, used, lock)
        if not url:
            return index, slide
        image["src"] = url
        slide["imageUrl"] = url
        return index, compose.normalize_slide(slide, index, fmt)

    workers = min(6, max(1, len(out)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        filled = list(pool.map(one, list(enumerate(out))))
    for index, slide in filled:
        out[index] = slide
    return out


def _slide_count(fmt: str, payload: dict[str, Any], locked: dict[str, Any]) -> int:
    if fmt == "reel":
        return 4
    wanted = (
        analyze_mod.parse_slides_count(payload.get("answers") if isinstance(payload.get("answers"), list) else None)
        or locked.get("slides_count")
        or payload.get("slides_count")
        or (8 if fmt == "presentation" else 6)
    )
    floor = 4 if fmt in {"carousel", "presentation"} else 1
    return max(floor, min(_MAX_SLIDES, int(wanted)))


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


def _slide_image_prompt(slide: dict[str, Any], topic: str) -> str:
    heading = str(slide.get("heading") or "").strip()
    about = str(slide.get("about") or "").strip()
    existing = str(slide.get("imagePrompt") or "").strip()
    meaning = ". ".join(part for part in (existing, heading, about, topic) if part)
    return meaning[:800] or topic


def _ensure_images(slides: list[dict[str, Any]], topic: str, fmt: str) -> list[dict[str, Any]]:
    out = []
    for index, slide in enumerate(slides):
        groups = [{**group, "items": [dict(item) for item in group.get("items") or []]} for group in slide.get("groups") or []]
        prompt = _slide_image_prompt(slide, topic)
        layout = str(slide.get("layout") or "")
        has_image = False
        for group in groups:
            items = list(group.get("items") or [])
            if str(group.get("id") or "").startswith("media") and not any(item.get("kind") == "image" for item in items):
                items.append({"kind": "image", "prompt": prompt, "src": "", "text": "", "about": "", "size": 28, "align": "left", "weight": "normal", "font": "body", "color": ""})
            for item in items:
                if item.get("kind") != "image":
                    continue
                has_image = True
                if not str(item.get("prompt") or "").strip():
                    item["prompt"] = prompt
                if not str(item.get("role") or "").strip():
                    item["role"] = "illustration" if layout in {"cards", "steps", "metrics", "columns"} else "photo"
            group["items"] = items
        if fmt == "presentation" and not has_image:
            box = {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0} if layout == "fullbleed" else {"x": 0.54, "y": 0.16, "w": 0.40, "h": 0.68}
            groups.append({
                "id": "media",
                "box": box,
                "items": [{"kind": "image", "prompt": prompt, "src": "", "text": "", "about": "", "size": 28, "align": "left", "weight": "normal", "font": "body", "color": ""}],
            })
        out.append(compose.normalize_slide({**slide, "groups": groups, "imagePrompt": prompt}, index, fmt))
    return out


def _clone_slides(slides: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{**slide, "groups": [{**group, "items": [dict(item) for item in group.get("items") or []]} for group in slide.get("groups") or []]} for slide in slides]


def _claim_url(url: str, used: set[str], lock: threading.Lock) -> bool:
    if not url:
        return False
    with lock:
        if url in used:
            return False
        used.add(url)
        return True


def _search_one(topic: str, heading: str, prompt: str, used: set[str], lock: threading.Lock | None = None) -> str:
    token = config.optional_env("ARENA_TOKEN")
    if not token:
        return ""
    held = lock or threading.Lock()
    for _attempt in range(2):
        with held:
            exclude = set(used)
        try:
            found = search_arena_for_images(
                topic,
                6,
                bearer_token=token,
                image_prompt=prompt,
                heading=heading,
                exclude_urls=exclude,
            )
        except Exception:
            return ""
        for url in found:
            if _claim_url(url, used, held):
                return url
    return ""


def _generate_one(item: dict[str, Any], fmt: str, assets: list[str], topic: str) -> str:
    raw = str(item.get("prompt") or "")
    prompt = _illustration_prompt(raw, topic or str(item.get("text") or "")) if item.get("role") == "illustration" else _photo_prompt(raw, topic or str(item.get("text") or ""))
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
    used: set[str] = {
        str(item.get("src") or "")
        for _slide_index, _group_index, _item_index, item in jobs
        if item.get("src")
    }
    lock = threading.Lock()

    def one(job: tuple[int, int, int, dict[str, Any]]) -> tuple[int, int, int, str]:
        slide_index, group_index, item_index, item = job
        current = out[slide_index]["groups"][group_index]["items"][item_index]
        if current.get("src"):
            return slide_index, group_index, item_index, str(current.get("src") or "")
        heading = str(out[slide_index].get("heading") or "")
        about = str(out[slide_index].get("about") or "")
        prompt = str(item.get("prompt") or "").strip() or _slide_image_prompt(out[slide_index], topic)
        current["prompt"] = prompt
        url = _generate_one({"prompt": prompt, "text": about or heading, "role": current.get("role") or "photo"}, "presentation", assets, topic)
        if not url:
            url = _search_one(topic, heading, prompt, used, lock)
        if url:
            _claim_url(url, used, lock)
        return slide_index, group_index, item_index, url

    workers = min(6, max(1, len(jobs)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rendered = list(pool.map(one, jobs))
    for slide_index, group_index, item_index, url in rendered:
        if not url:
            continue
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

    workers = min(6, max(1, len(jobs)))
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


def _illustration_prompt(prompt: str, topic: str) -> str:
    subject = prompt.strip() or topic
    return (
        f"{subject}. Editorial illustration or clean diagram that matches this meaning: {topic}. "
        "Draw the real subject, objects, blocks, and arrows if the slide is a sequence. "
        "Leave empty blocks and quiet space for a headline. "
        "No text, no letters, no words, no numbers, no captions, no logos, no watermarks, no emoji, no UI, no poster mockup."
    )[:1800]


def _photo_prompt(prompt: str, topic: str) -> str:
    subject = prompt.strip() or topic
    return (
        f"{subject}. Photograph or clean visual that matches this meaning: {topic}. "
        "Show the real subject of the slide, not a metaphor. "
        "Leave a quiet area for a headline. "
        "Natural photograph, real light, believable hands and faces. "
        "No text, no letters, no words, no captions, no logos, no watermarks, no emoji, no UI, no poster mockup."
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

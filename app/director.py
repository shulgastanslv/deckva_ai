"""Strong model picks a unique topic reference and copies its design system."""
from __future__ import annotations

import json
import random
from typing import Any

import compose
import config
import fonts as fonts_mod
import llm
import models
import search

_QUERY_SYSTEM = """You write search queries for Pinterest Style design references, not stock photos.
Return JSON only: {"queries":["","","",""]}
Rules:
- Each query looks for Pinterest Style slides, carousels, posters, or presentation layouts about this topic.
- Always include Pinterest Style or Pinterest, plus the topic and format words: carousel, editorial layout, presentation slides, collage, scrapbook.
- Search designed pins and layouts. Do not search for random photography, app screenshots, or memes.
"""

_DIRECTOR_SYSTEM = """You design in Pinterest Style. Choose one Pinterest Style reference and copy its visual system 1:1 onto this brief.
Return JSON only:
{
  "reference_index": 0,
  "title": "",
  "direction": "",
  "palette": {"bg":"#F4F1EA","text":"#171717","secondary":"#6B6560","accent":"#C4531A"},
  "fonts": {"display":"Manrope","body":"Manrope"},
  "motifs": [""],
  "slides": [{
    "groups": [{
      "id": "media",
      "box": {"x":0.0,"y":0.0,"w":1.0,"h":1.0},
      "items": [{"kind":"image","prompt":"","angle":0}]
    },{
      "id": "heading",
      "box": {"x":0.08,"y":0.10,"w":0.84,"h":0.18},
      "items": [{"kind":"heading","text":"","size":64}]
    }]
  }]
}
Rules:
- Stay in Pinterest Style: layered objects, tactile crops, collage or editorial pin layouts, human slide rhythm.
- Look at the attached references. Pick the Pinterest Style reference that best fits THIS topic. Do not pick a generic template.
- Copy that reference as a SYSTEM: palette, type scale, margins, crop, overlap, object types, and layering.
- Do not paste the reference image as a slide. Recreate the layout with new objects.
- Slide 1 reconstructs the chosen reference structure. Later slides keep the same theme, palette, fonts, and motifs.
- Invent a distinct composition for every slide. Neighboring slides must not share the same structure.
- Do not use named layout templates. Place every group yourself with exact boxes.
- Separate every object: photo, cutout, ui card, frame, tape, shape, texture. One image item per media group.
- Image prompts are English object searches, not full-slide scenes, and must not ask for letters.
- Boxes are fractions of the canvas, from 0 to 1. Overlap photos if the reference overlaps. Keep text readable.
- Fonts only from the allowed list.
- Palette comes from the chosen reference, not from a random catalog.
- Do not write the final marketing copy. Leave short placeholders or empty text.
- A carousel is a vertical social card. A presentation is 16:9. Keep one visual system across the whole deck.
- Motifs are recurring objects or marks that stretch the theme across slides: a bar, a frame, a paperclip, a number, a crop style.
- Return exactly the requested number of slides. Every slide must include groups with boxes.
"""

_COPY_SYSTEM = """You fill Pinterest Style slide groups with real copy. Return JSON only:
{
  "slides": [{
    "heading": "",
    "about": "",
    "groups": [{"id":"heading","items":[{"kind":"heading","text":""}]}]
  }]
}
Rules:
- Write in the request language. Keep the same slides, groups, item kinds, and image prompts.
- Do not change boxes or the visual system.
- Each slide finishes one complete thought. The last slide closes the idea.
- Use only facts from the brief. Do not invent prices, ratings, discounts, or statistics.
- If the user pasted slide text, keep that wording.
- Headings stay short. Body is one paragraph or a short list.
"""


def find_references(
    *,
    topic: str,
    fmt: str,
    style_hint: str | None,
    references: list[str],
) -> list[str]:
    found = [item for item in references if item][:8]
    token = config.optional_env("ARENA_TOKEN")
    queries = _design_queries(topic, fmt, style_hint)
    if token:
        try:
            searched = search.search_style_references(queries, 8, bearer_token=token)
        except Exception:
            searched = []
        for url in searched:
            if url not in found:
                found.append(url)
    random.shuffle(found)
    return found[:8]


def choose_design(
    *,
    topic: str,
    answers: list[str],
    language: str,
    fmt: str,
    slides_count: int,
    style_name: str | None,
    brand: str | None,
    references: list[str],
) -> dict[str, Any]:
    shown = [item for item in references if item][:4]
    brief = _brief(topic, answers, language, fmt, slides_count, style_name, brand, shown)
    raw = _ask_director(brief, shown, language)
    if not _complete(raw, slides_count):
        raw = _ask_director(brief + "\nPrevious answer was incomplete. Return a full palette, fonts, and every slide with groups and boxes.", shown, language)
    design = _normalize_choice(raw, fmt, slides_count, topic, language)
    index = int(raw.get("reference_index") or 0) if isinstance(raw, dict) else 0
    if shown:
        design["reference"] = shown[index] if 0 <= index < len(shown) else shown[0]
        design["references"] = shown
    else:
        design["reference"] = ""
        design["references"] = []
    return design


def write_copy(
    design: dict[str, Any],
    *,
    topic: str,
    answers: list[str],
    language: str,
    fmt: str,
    brand: str | None,
) -> dict[str, Any]:
    try:
        raw = llm.chat_json(
            system=_COPY_SYSTEM,
            user=(
                _brief(topic, answers, language, fmt, len(design.get("slides") or []), str(design.get("style") or "") or None, brand, design.get("references") or [])
                + "\nDesign plan:\n"
                + json.dumps({
                    "title": design.get("title"),
                    "direction": design.get("direction"),
                    "palette": design.get("palette"),
                    "fonts": design.get("fonts"),
                    "motifs": design.get("motifs"),
                    "slides": [
                        {
                            "groups": [
                                {
                                    "id": group.get("id"),
                                    "items": [{"kind": item.get("kind"), "prompt": item.get("prompt"), "text": item.get("text")} for item in group.get("items") or []],
                                }
                                for group in slide.get("groups") or []
                            ],
                        }
                        for slide in design.get("slides") or []
                    ],
                }, ensure_ascii=False)
            ),
            temperature=0.4,
            timeout=90,
            title="director-copy",
            model=models.for_task("copy"),
        )
    except Exception:
        raw = {}
    written = raw.get("slides") if isinstance(raw.get("slides"), list) else []
    slides = []
    for index, planned in enumerate(design.get("slides") or []):
        current = written[index] if index < len(written) and isinstance(written[index], dict) else {}
        slides.append(_merge_copy(planned, current, fmt, index, topic))
    title = str(raw.get("title") or design.get("title") or topic[:80]).strip()[:80]
    return {**design, "title": title or topic[:80], "slides": slides}


def _ask_director(brief: str, references: list[str], language: str) -> dict[str, Any]:
    try:
        raw = llm.chat_json(
            system=_DIRECTOR_SYSTEM + "\nAllowed fonts: " + ", ".join(fonts_mod.allowed(language)),
            user=_with_images(brief, references),
            temperature=0.7,
            timeout=90,
            title="director-design",
            model=models.for_task("director"),
        )
    except Exception:
        return {}
    return raw if isinstance(raw, dict) else {}


def _complete(raw: dict[str, Any], slides_count: int) -> bool:
    palette = raw.get("palette") if isinstance(raw.get("palette"), dict) else {}
    slides = raw.get("slides") if isinstance(raw.get("slides"), list) else []
    if not palette.get("bg") or len(slides) < slides_count:
        return False
    for slide in slides[:slides_count]:
        if not isinstance(slide, dict):
            return False
        groups = slide.get("groups") if isinstance(slide.get("groups"), list) else []
        if not groups:
            return False
        if not any(isinstance(group, dict) and group.get("box") for group in groups):
            return False
    return True


def _design_queries(topic: str, fmt: str, style_hint: str | None) -> list[str]:
    fallback = search.build_design_queries(topic, fmt, style_hint)
    try:
        raw = llm.chat_json(
            system=_QUERY_SYSTEM,
            user=f"Topic: {topic}\nFormat: {fmt}\nStyle hint: {style_hint or '-'}",
            temperature=0.4,
            timeout=40,
            title="design-reference-queries",
            model=models.for_task("analyze"),
        )
    except Exception:
        return fallback
    queries = [str(item).strip() for item in (raw.get("queries") or []) if str(item).strip()]
    return (queries[:4] or fallback)


def _brief(
    topic: str,
    answers: list[str],
    language: str,
    fmt: str,
    slides_count: int,
    style_name: str | None,
    brand: str | None,
    references: list[str],
) -> str:
    return (
        f"Format: {fmt}\nLanguage: {language}\nSlides: {slides_count}\n"
        f"Brand: {brand or '-'}\nStyle: Pinterest Style\nStyle hint: {style_name or '-'}\n"
        f"References attached: {len(references)}\n"
        f"Brief:\n{topic}\n"
        f"Answers:\n" + ("\n".join(answers) if answers else "- none")
    )


def _with_images(brief: str, references: list[str]) -> str | list[dict[str, Any]]:
    if not references:
        return brief + "\nNo reference images were found. Invent a Pinterest Style system from the topic. Place every object yourself."
    return [
        {"type": "text", "text": brief + "\nPick one attached Pinterest Style reference by index, starting at 0. Copy its system 1:1."},
        *[{"type": "image_url", "image_url": {"url": url}} for url in references],
    ]


def _normalize_choice(raw: dict[str, Any], fmt: str, slides_count: int, topic: str, language: str = "ru") -> dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    slides_in = data.get("slides") if isinstance(data.get("slides"), list) else []
    slides = []
    for index in range(slides_count):
        source = slides_in[index] if index < len(slides_in) and isinstance(slides_in[index], dict) else {}
        slide = compose.normalize_slide(source, index, fmt)
        slides.append(slide)
    palette = data.get("palette") if isinstance(data.get("palette"), dict) else {}
    fonts = fonts_mod.fit(language, data.get("fonts") if isinstance(data.get("fonts"), dict) else {})
    motifs = [str(item).strip() for item in (data.get("motifs") or []) if str(item).strip()][:6]
    return {
        "title": str(data.get("title") or topic[:80]).strip()[:80],
        "direction": str(data.get("direction") or "").strip()[:240],
        "style": "pinterest",
        "palette": compose.palette_of(palette),
        "fonts": fonts,
        "motifs": motifs,
        "slides": slides,
    }


def _merge_copy(planned: dict[str, Any], written: dict[str, Any], fmt: str, index: int, topic: str) -> dict[str, Any]:
    groups = []
    written_groups = {str(group.get("id") or ""): group for group in written.get("groups") or [] if isinstance(group, dict)}
    heading = str(written.get("heading") or planned.get("heading") or "").strip()
    about = str(written.get("about") or planned.get("about") or "").strip()
    for group in planned.get("groups") or []:
        source = written_groups.get(str(group.get("id") or "")) or {}
        source_items = [item for item in source.get("items") or [] if isinstance(item, dict)]
        items = []
        for offset, item in enumerate(group.get("items") or []):
            next_item = dict(item)
            update = source_items[offset] if offset < len(source_items) else {}
            if next_item.get("kind") not in {"image", "illustration"} and str(update.get("text") or "").strip():
                next_item["text"] = str(update.get("text") or "").strip()
            items.append(next_item)
        groups.append({**group, "items": items})
    slide = compose.normalize_slide({**planned, "heading": heading, "about": about, "groups": groups}, index, fmt)
    if heading:
        slide["heading"] = heading
    if about:
        slide["about"] = about
    if not slide.get("heading"):
        slide["heading"] = topic[:80]
    return slide

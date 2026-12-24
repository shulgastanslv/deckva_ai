"""Design director: palette, groups, copy, and final text placement."""
from __future__ import annotations

import json
from typing import Any

import compose
import llm
import models
import palettes
import styles

_DESIGN_SYSTEM = """You are the Deckva design orchestrator. Decide the visual system before any image is drawn.
Return JSON only:
{
  "title": "",
  "direction": "",
  "style": "",
  "fonts": {"display":"Manrope","body":"Manrope"},
  "slides": [{"layout":"cover","groups":[{"id":"copy","box":{"x":0.06,"y":0.18,"w":0.5,"h":0.64}},{"id":"media","box":{"x":0.58,"y":0.12,"w":0.36,"h":0.76}}]}]
}
Rules:
- Palette is assigned separately. Do not invent colors.
- Fonts come from the chosen style. Do not invent a font pair.
- Each slide is a column grid. Photo and text occupy different columns and never overlap. Collage photos may overlap each other, never the text column.
- layout must be one of: cover, split, stack, columns, cards, metrics, quote, close.
- Vary layouts across the deck. Do not repeat the same layout on neighboring slides. A presentation is a 16:9 slide system: cover, split photo, stack, columns, quote, metrics, and a close.
- Cards, columns, and metrics appear at most twice in the whole deck, and never on two slides in a row. Other slides use an inset photo split, a large statement, or a short text stack.
- Presentation photos stay inset with margins. Never stretch a photo across the full canvas or the full slide height.
- One presentation uses one palette and one layer direction for the whole deck: text on one side, inset photo on the other.
- Every presentation slide fills the canvas. Leave no empty half-slide.
- A carousel is a vertical social card. A reel is a vertical story frame.
- Boxes are fractions of the canvas, from 0 to 1. Keep 6% margins.
- Fill the canvas. Groups hug their content. Do not stretch a card or column into a tall empty panel.
- Cards and blocks are always transparent. Never fill a group with white, tint, or any color. Color belongs to the slide background, type, and a small accent.
- Do not write the final marketing copy yet. Only decide structure: which groups the slide needs.
- On a carousel, decide per slide whether a photo helps the thought. Add a media group only where the slide needs an image. Text-only carousel slides are allowed.
- On a presentation, every slide must include a media group. The photo is required and must match that slide's meaning.
- A carousel or presentation has at least 4 slides. Each slide finishes one complete thought, and the last slide closes the idea.
- If style references are attached, design from those references first. Keep the requested style and the reference layout logic.
- If the user asked for a style hint, treat it as mood, not as a locked HTML template.
- For carousel and presentation choose exactly one style id from the shuffled list in the brief. Return that id in "style". Follow its rules for layouts, photo count, and type scale. Do not invent a style outside the list.
- On presentations ignore full-bleed photo rules. Keep one palette and one photo side for the whole deck.
"""

_COPY_SYSTEM = """You are Astra, the Deckva writer and art director. Fill the planned groups with real content.
Return JSON only:
{
  "slides": [{
    "heading": "",
    "about": "",
    "groups": [{
      "id": "heading",
      "items": [{"kind":"heading","text":"","size":72,"align":"left"}]
    }, {
      "id": "paragraph",
      "items": [{"kind":"body","text":"","size":48}]
    }, {
      "id": "list",
      "items": [{"kind":"list","text":"","size":48}]
    }, {
      "id": "media",
      "items": [{"kind":"image","prompt":""}]
    }]
  }]
}
Rules:
- Write copy in the request language. Image prompts are English and must not ask for letters, captions, logos, or UI text.
- Follow the chosen style rules: poster and brutalism keep headlines short; editorial and newspaper can use denser body text.
- On a carousel, add an image item only on slides where the design plan asked for a photo. Leave text-only carousel slides without a media group.
- On a presentation, every slide must have an image item. Its prompt is a short English description of that slide's real subject and meaning: heading, paragraph, and topic. It is not a metaphor and must not ask for letters.
- The deck has at least 4 slides. Each slide states one finished thought in a full paragraph or a short list. The last slide closes the idea. Do not leave a slide with only a heading.
- Use only facts from the brief. If the user pasted slide text, keep that wording.
- Do not invent prices, ratings, discounts, or statistics.
- kind is one of: heading, body, list, metric, cta, quote, card, image, shape, code. Carousels and presentations do not use kickers, captions, tiny labels, or a lone leftover word where slide numbering would sit.
- Put the heading in its own group. Put the paragraph in a separate group. Put a list in its own group. Never mix heading, paragraph, and list in one group.
- Presentation type stays large for headings, at least 64. Paragraphs stay regular weight and smaller than the heading: presentation body 28-36, carousel body 26-32. Never stack two text blocks on the same pixels.
- Put commands, snippets, and fenced code into a separate code item. Do not mix code into a body paragraph.
- A group stacks items from top to bottom. Cards and metrics belong in their own groups, side by side.
- Card about text is two to four short lines, enough to fill the card without empty space.
- Never ask for colored cards, tinted panels, or empty poster blocks.
- Presentation image prompts are a short English query for the real subject, usable both as an Are.na search and as a photo generation prompt. They are not metaphors.
- Keep headings short. Presentations use large type. Fill a slide with the planned layout: photo, statement, columns, or metrics. Do not add cards to a slide that was not planned as cards, columns, or metrics.
- Every presentation slide has an inset image that matches the slide meaning. Never full bleed.
"""

_PLACE_SYSTEM = """You are the Deckva orchestrator. Place every text block on the canvas after the groups and images exist.
Return JSON only:
{
  "slides": [{
    "groups": [{
      "id": "copy",
      "box": {"x":0.06,"y":0.18,"w":0.48,"h":0.64},
      "items": [{"kind":"heading","text":"...","size":96,"align":"left","weight":"bold","color":"#171717"}]
    }]
  }]
}
Rules:
- Keep the same slides, groups, item kinds, and wording. Move and size them. Do not rewrite the copy.
- Text is a real editable block, never part of the picture. Put text in the quiet area, not over the subject.
- Groups stay side by side. Items inside a group stack top to bottom.
- Boxes are fractions of the canvas. Keep every box inside 0..1.
- Fill the canvas. Do not leave tall empty card bodies. A card box ends just below its text.
- Blocks stay transparent. Never paint a group with white, tint, or any fill.
- heading size: presentation 72-140, carousel 44-72, reel 48-80.
- Paragraphs stay regular weight. Presentation body size stays 28-36. Carousel body size stays 26-32. A code block fills the remaining height of its group. Text blocks stack with a clear gap and never overlap.
- Do not place kickers, captions, or a single stray word as slide numbering.
- Use the given palette colors only.
- If a presentation slide has a photo, keep it inset with margins and put text in the opposite column.
- Keep heading, paragraph, and list in separate groups.
"""


def _brief(
    topic: str,
    answers: list[str],
    assets: list[str],
    language: str,
    fmt: str,
    slides_count: int,
    style_name: str | None,
    brand: str | None,
    references: list[str] | None = None,
    style_notes: str = "",
) -> str:
    style_block = ""
    if fmt in {"carousel", "presentation"}:
        style_block = "Choose one visual style id from this shuffled list:\n" + styles.catalog_prompt(fmt) + "\n"
    refs = [item for item in (references or []) if item]
    return (
        f"Format: {fmt}\nLanguage: {language}\nSlides: {slides_count}\n"
        f"Brand: {brand or '-'}\nStyle hint: {style_name or '-'}\n"
        f"{style_block}"
        f"User images: {len(assets)}\nStyle references: {len(refs)}\n"
        f"Reference notes:\n{style_notes or '-'}\n"
        f"Brief:\n{topic}\n"
        f"Answers:\n" + ("\n".join(answers) if answers else "- none")
    )


def _design_user(brief: str, references: list[str] | None) -> str | list[dict[str, Any]]:
    refs = [item for item in (references or []) if item][:4]
    if not refs:
        return brief
    return [
        {"type": "text", "text": brief + "\nFollow the attached style references. Keep their layout rhythm, type scale, and crop. Do not copy their words."},
        *[{"type": "image_url", "image_url": {"url": url}} for url in refs],
    ]


def plan_design(
    *,
    topic: str,
    answers: list[str],
    assets: list[str],
    language: str,
    fmt: str,
    slides_count: int,
    style_name: str | None,
    brand: str | None,
    references: list[str] | None = None,
    style_notes: str = "",
) -> dict[str, Any]:
    brief = _brief(topic, answers, assets, language, fmt, slides_count, style_name, brand, references, style_notes)
    raw = llm.chat_json(
        system=_DESIGN_SYSTEM.replace("{fonts}", ", ".join(compose.FONTS)),
        user=_design_user(brief, references),
        temperature=0.7,
        timeout=90,
        title="orchestrator-design",
        model=models.for_task("orchestrator"),
    )
    design = compose.normalize_design(raw, fmt)
    if fmt in {"carousel", "presentation"}:
        chosen = styles.choose(raw.get("style") or design.get("style"), fmt, style_name)
        design["style"] = chosen["id"]
        design["fonts"] = dict(chosen["fonts"])
        design["direction"] = design.get("direction") or chosen["label"]
    picked = palettes.pick()
    design["palette"] = {key: picked[key] for key in ("bg", "text", "secondary", "accent", "surface")}
    if fmt == "presentation":
        design["layer_direction"] = "photo-right"
    if len(design["slides"]) < slides_count:
        for index in range(len(design["slides"]), slides_count):
            design["slides"].append(compose.normalize_slide({"layout": "cover" if index == 0 else "stack"}, index, fmt))
    design["slides"] = design["slides"][:slides_count]
    if fmt == "presentation":
        design["slides"] = compose.vary_presentation_layouts(design["slides"])
    if not design["title"]:
        design["title"] = topic.strip()[:80]
    design["references"] = [item for item in (references or []) if item][:4]
    design["style_notes"] = style_notes
    return design


def write_groups(
    design: dict[str, Any],
    *,
    topic: str,
    answers: list[str],
    assets: list[str],
    language: str,
    fmt: str,
    brand: str | None,
) -> dict[str, Any]:
    raw = llm.chat_json(
        system=_COPY_SYSTEM,
        user=(
            _brief(
                topic,
                answers,
                assets,
                language,
                fmt,
                len(design["slides"]),
                str(design.get("style") or "") or None,
                brand,
                design.get("references") if isinstance(design.get("references"), list) else [],
                str(design.get("style_notes") or ""),
            )
            + "\nDesign plan:\n"
            + json.dumps({
                "title": design.get("title"),
                "direction": design.get("direction"),
                "style": design.get("style"),
                "style_rules": (styles.get(str(design.get("style") or "")) or {}).get("rules"),
                "palette": design.get("palette"),
                "fonts": design.get("fonts"),
                "slides": [
                    {"layout": slide.get("layout"), "groups": [{"id": group.get("id"), "box": group.get("box")} for group in slide.get("groups") or []]}
                    for slide in design.get("slides") or []
                ],
            }, ensure_ascii=False)
        ),
        temperature=0.4,
        timeout=120,
        title="astra-copy",
        model=models.for_task("astra"),
    )
    written = compose.normalize_design({**design, "slides": raw.get("slides") or design.get("slides")}, fmt)
    slides = []
    for index, planned in enumerate(design["slides"]):
        current = written["slides"][index] if index < len(written["slides"]) else planned
        groups = []
        planned_groups = {group["id"]: group for group in planned.get("groups") or []}
        source_groups = current.get("groups") or planned.get("groups") or []
        for group in source_groups:
            base = planned_groups.get(group["id"]) or group
            groups.append({
                "id": group["id"],
                "box": group.get("box") or base.get("box"),
                "items": group.get("items") or [],
            })
        if not any(group.get("items") for group in groups):
            groups = planned.get("groups") or groups
        planned_media = [
            group for group in planned.get("groups") or []
            if any(item.get("kind") == "image" for item in group.get("items") or []) or str(group.get("id") or "").startswith("media")
        ]
        has_media = any(
            any(item.get("kind") == "image" for item in group.get("items") or []) or str(group.get("id") or "").startswith("media")
            for group in groups
        )
        if planned_media and not has_media:
            groups.extend(planned_media)
        slides.append(compose.normalize_slide({**current, "layout": planned.get("layout"), "groups": groups}, index, fmt))
    return {**design, "slides": slides}


def place_text(design: dict[str, Any], *, language: str, fmt: str) -> dict[str, Any]:
    raw = llm.chat_json(
        system=_PLACE_SYSTEM,
        user=(
            f"Format: {fmt}\nLanguage: {language}\n"
            f"Style: {design.get('style')}\n"
            f"Palette: {design.get('palette')}\nFonts: {design.get('fonts')}\n"
            f"Slides: {json.dumps(design.get('slides'), ensure_ascii=False)}"
        ),
        temperature=0.2,
        timeout=90,
        title="orchestrator-place",
        model=models.for_task("orchestrator"),
    )
    placed = compose.normalize_design({**design, "slides": raw.get("slides") or design.get("slides")}, fmt)
    slides = []
    for index, original in enumerate(design["slides"]):
        current = placed["slides"][index] if index < len(placed["slides"]) else original
        slides.append(_keep_copy(original, current, fmt, index))
    return {**design, "slides": slides}


def _keep_copy(original: dict[str, Any], placed: dict[str, Any], fmt: str, index: int) -> dict[str, Any]:
    placed_groups = {group["id"]: group for group in placed.get("groups") or []}
    groups = []
    for group in original.get("groups") or []:
        nxt = placed_groups.get(group["id"]) or group
        items = []
        placed_items = list(nxt.get("items") or [])
        for offset, item in enumerate(group.get("items") or []):
            update = placed_items[offset] if offset < len(placed_items) else {}
            kept = dict(item)
            if isinstance(update, dict):
                if update.get("size"):
                    kept["size"] = update["size"]
                if update.get("align") in {"left", "center", "right"}:
                    kept["align"] = update["align"]
                if update.get("weight") in {"normal", "bold"} and kept.get("kind") in {"heading", "metric", "cta", "quote"}:
                    kept["weight"] = update["weight"]
                if update.get("color"):
                    kept["color"] = update["color"]
            items.append(kept)
        groups.append({
            "id": group["id"],
            "box": nxt.get("box") or group.get("box"),
            "items": items,
        })
    return compose.normalize_slide({**original, "groups": groups, "layout": original.get("layout")}, index, fmt)

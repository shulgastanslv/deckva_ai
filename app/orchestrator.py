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
- layout must be one of: cover, split, stack, columns, cards, metrics, quote, close, fullbleed.
- Vary layouts across the deck. Do not repeat the same layout on neighboring slides. A presentation is a 16:9 slide system: cover, split photo, fullbleed, stack, columns, quote, metrics, and a close.
- Cards, columns, and metrics appear at most twice in the whole deck, and never on two slides in a row. Other slides use a photo split, a full-bleed image, a large statement, or a short text stack.
- Every presentation slide fills the canvas. Leave no empty half-slide.
- A carousel is a vertical social card. A reel is a vertical story frame.
- An ad is one square poster: solid color field, one hero subject, huge offer, almost no body text. Logo sits small. Do not make a boxed photo next to a paragraph.
- Boxes are fractions of the canvas, from 0 to 1. Keep 6% margins except fullbleed media.
- Fill the canvas. Groups hug their content. Do not stretch a card or column into a tall empty panel.
- Cards and blocks are always transparent. Never fill a group with white, tint, or any color. Color belongs to the slide background, type, and a small accent.
- Do not write the final marketing copy yet. Only decide structure: which groups the slide needs.
- Every carousel slide includes a media group with a photo. A presentation needs a media group only on cover, split, and fullbleed. Quote, metrics, columns, cards, stack, and close can stay typographic. Every ad includes one media group with the hero subject.
- If the user asked for a style hint, treat it as mood, not as a locked HTML template.
- For carousel and presentation choose exactly one style id from the shuffled list in the brief. Return that id in "style". Follow its rules for layouts, photo count, and type scale. Do not invent a style outside the list.
"""

_COPY_SYSTEM = """You are Astra, the Deckva writer and art director. Fill the planned groups with real content.
Return JSON only:
{
  "slides": [{
    "heading": "",
    "about": "",
    "groups": [{
      "id": "copy",
      "items": [
        {"kind":"kicker","text":""},
        {"kind":"heading","text":"","size":72,"align":"left"},
        {"kind":"body","text":"","size":28},
        {"kind":"card","text":"","about":""},
        {"kind":"metric","text":"","about":""},
        {"kind":"image","prompt":""}
      ]
    }]
  }]
}
Rules:
- Write copy in the request language. Image prompts are English and must not ask for letters, captions, logos, or UI text.
- Follow the chosen style rules: poster and brutalism keep headlines short; editorial and newspaper can use denser body text.
- Every carousel slide has an image item. Its prompt is a short English Are.na search query for the real subject of that slide.
- Use only facts from the brief. If the user pasted slide text, keep that wording.
- Do not invent prices, ratings, discounts, or statistics.
- kind is one of: kicker, heading, body, caption, metric, label, cta, quote, card, image, shape, code.
- Put commands, snippets, and fenced code into a separate code item. Do not mix code into a body paragraph.
- A group stacks items from top to bottom. Cards and metrics belong in their own groups, side by side.
- Card about text is two to four short lines, enough to fill the card without empty space.
- Never ask for colored cards, tinted panels, or empty poster blocks.
- Presentation image prompts describe a photograph of the real subject, not a metaphor.
- Ad image prompts describe one hero subject for a studio poster, isolated on a seamless solid background. No scenery collage, no poster layout, no letters.
- Keep headings short. Presentations use large type. Fill a slide with the planned layout: photo, statement, columns, or metrics. Do not add cards to a slide that was not planned as cards, columns, or metrics.
- An ad keeps a short offer as the heading, one optional line, and a CTA. No cards, no long body, no code.
- A presentation image item belongs on cover, split, and fullbleed only. Every ad has one image item.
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
- heading size: presentation 72-140, carousel 44-72, ad 72-120, reel 48-80.
- An ad stays a poster: headline in the top quiet area, hero in the center, short line or CTA at the bottom. Text never sits on the subject.
- Use the given palette colors only.
"""


def _brief(topic: str, answers: list[str], assets: list[str], language: str, fmt: str, slides_count: int, style_name: str | None, brand: str | None) -> str:
    style_block = ""
    if fmt in {"carousel", "presentation"}:
        style_block = "Choose one visual style id from this shuffled list:\n" + styles.catalog_prompt(fmt) + "\n"
    return (
        f"Format: {fmt}\nLanguage: {language}\nSlides: {slides_count}\n"
        f"Brand: {brand or '-'}\nStyle hint: {style_name or '-'}\n"
        f"{style_block}"
        f"User images: {len(assets)}\nBrief:\n{topic}\n"
        f"Answers:\n" + ("\n".join(answers) if answers else "- none")
    )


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
) -> dict[str, Any]:
    raw = llm.chat_json(
        system=_DESIGN_SYSTEM.replace("{fonts}", ", ".join(compose.FONTS)),
        user=_brief(topic, answers, assets, language, fmt, slides_count, style_name, brand),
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
        picked = palettes.pick(chosen.get("palette_family"))
    elif fmt == "ad":
        design["style"] = "poster"
        design["fonts"] = {"display": "Unbounded", "body": "Inter"}
        design["direction"] = design.get("direction") or "poster"
        picked = palettes.pick_ad()
    else:
        picked = palettes.pick()
    design["palette"] = {key: picked[key] for key in ("bg", "text", "secondary", "accent", "surface")}
    if len(design["slides"]) < slides_count:
        for index in range(len(design["slides"]), slides_count):
            design["slides"].append(compose.normalize_slide({"layout": "cover" if index == 0 else "stack"}, index, fmt))
    design["slides"] = design["slides"][:slides_count]
    if fmt == "presentation":
        design["slides"] = compose.vary_presentation_layouts(design["slides"])
    if not design["title"]:
        design["title"] = topic.strip()[:80]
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
            _brief(topic, answers, assets, language, fmt, len(design["slides"]), None, brand)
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
                if update.get("weight") in {"normal", "bold"}:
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

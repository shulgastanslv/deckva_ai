"""One brief in, layered Fabric slides out."""
from __future__ import annotations

import json
import random
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import brief
import compose
import config
import llm
import media
import orchestrate
import search

_CYRILLIC = (
    "Inter",
    "Manrope",
    "Onest",
    "Unbounded",
    "Montserrat",
    "Rubik",
    "Nunito",
    "PT Sans",
    "PT Serif",
    "Playfair Display",
    "Cormorant Garamond",
    "Literata",
    "Yeseva One",
    "Oranienbaum",
    "Prata",
    "Forum",
    "Philosopher",
    "Old Standard TT",
    "Alegreya",
    "Alegreya Sans",
    "IBM Plex Sans",
    "IBM Plex Serif",
    "Spectral",
    "Lora",
    "Merriweather",
    "Oswald",
    "Russo One",
    "Tektur",
    "Kelly Slab",
    "Poiret One",
    "Golos Text",
    "Commissioner",
    "Geologica",
    "Jost",
    "Fira Sans",
    "Source Sans 3",
    "Wix Madefor Text",
    "Wix Madefor Display",
    "Sofia Sans",
    "Raleway",
)
_LATIN = _CYRILLIC + ("Fraunces", "DM Sans", "Outfit")
_CAROUSEL_VARIATIONS = ("split", "stylistic", "minimalism")
_BY_LANG: dict[str, tuple[str, ...]] = {
    "ru": _CYRILLIC,
    "uk": _CYRILLIC,
    "be": _CYRILLIC,
    "en": _LATIN,
    "es": _LATIN,
    "pt": _LATIN,
    "fr": _LATIN,
    "de": _LATIN,
    "it": _LATIN,
    "pl": _LATIN,
    "tr": _LATIN,
    "ja": ("Noto Sans JP", "Noto Serif JP"),
    "zh": ("Noto Sans SC", "Noto Serif SC"),
    "ko": ("Noto Sans KR", "Noto Serif KR"),
    "ar": ("Noto Sans Arabic", "Noto Naskh Arabic"),
    "he": ("Noto Sans Hebrew", "Noto Serif Hebrew"),
    "hi": ("Noto Sans Devanagari", "Noto Serif Devanagari"),
    "th": ("Noto Sans Thai", "Noto Serif Thai"),
    "el": ("Inter", "Manrope", "Noto Sans"),
    "hy": ("Noto Sans Armenian", "Noto Serif Armenian"),
    "ka": ("Noto Sans Georgian", "Noto Serif Georgian"),
}
_DEFAULT_PAIR: dict[str, dict[str, str]] = {
    "cyrillic": {"display": "Playfair Display", "body": "Manrope"},
    "latin": {"display": "Fraunces", "body": "DM Sans"},
    "ja": {"display": "Noto Serif JP", "body": "Noto Sans JP"},
    "zh": {"display": "Noto Serif SC", "body": "Noto Sans SC"},
    "ko": {"display": "Noto Serif KR", "body": "Noto Sans KR"},
    "ar": {"display": "Noto Naskh Arabic", "body": "Noto Sans Arabic"},
    "he": {"display": "Noto Serif Hebrew", "body": "Noto Sans Hebrew"},
    "hi": {"display": "Noto Serif Devanagari", "body": "Noto Sans Devanagari"},
    "th": {"display": "Noto Serif Thai", "body": "Noto Sans Thai"},
    "el": {"display": "Inter", "body": "Manrope"},
    "hy": {"display": "Noto Serif Armenian", "body": "Noto Sans Armenian"},
    "ka": {"display": "Noto Serif Georgian", "body": "Noto Sans Georgian"},
}

def allowed(language: str) -> tuple[str, ...]:
    code = str(language or "en").strip().lower()[:8]
    return _BY_LANG.get(code) or _LATIN


def defaults(language: str) -> dict[str, str]:
    code = str(language or "en").strip().lower()[:8]
    if code in {"ru", "uk", "be"}:
        return dict(_DEFAULT_PAIR["cyrillic"])
    if code in _DEFAULT_PAIR:
        return dict(_DEFAULT_PAIR[code])
    return dict(_DEFAULT_PAIR["latin"])


def supports(font: str, language: str) -> bool:
    return str(font or "").strip() in allowed(language)


def fit(language: str, raw: object) -> dict[str, str]:
    pair = defaults(language)
    data = raw if isinstance(raw, dict) else {}
    display = str(data.get("display") or data.get("displayFont") or "").strip()
    body = str(data.get("body") or data.get("bodyFont") or "").strip()
    if supports(display, language):
        pair["display"] = display
    if supports(body, language):
        pair["body"] = body
    return pair


_STYLE_SYSTEM = """You propose one visual style for this deck. Do not copy a found pin.
Return JSON only:
{
  "name": "",
  "direction": "",
  "variation": "",
  "palette": {"bg":"","text":"","secondary":"","accent":""},
  "fonts": {"display":"","body":""},
  "motifs": [""],
  "queries": ["","","","",""]
}
Rules:
- Invent the style from the topic, format, and any style hint. The look should feel like strong Pinterest design: clear zones, confident type, a distinct palette, and a pin-ready crop.
- For a carousel, choose one variation: split, stylistic, or minimalism. split puts type and photo in opposite zones. stylistic uses expressive type and a stronger visual motif. minimalism uses large empty space and few elements.
- Fonts only from the allowed list. Pair an expressive display face with a calm body face. Do not reuse one default pair.
- Palette colors are hex. Keep text readable on the background.
- Write 5 English Pinterest queries that can find mood images for this proposed style and topic. The queries support the style. They do not choose it.
- Name the style in a few words. Direction is one sentence about layout, type, and color.
"""

_QUERY_SYSTEM = """You search Pinterest for mood images that support an already proposed style.
Return JSON only: {"queries":["","","","",""]}
Rules:
- Write 5 English Pinterest search queries for designed work that fits this topic, format, and proposed style.
- Each query names Pinterest, the format, the proposed style, and the topic.
- Search layouts and mood, not stock photos, selfies, product shots, app screenshots, or memes.
- Do not replace the proposed style with a different house look.
"""

_SELECT_SYSTEM = """You select Pinterest mood images for an already proposed style.
Return JSON only: {"keep":[0,2,3]}
Rules:
- keep is a list of image indexes, starting at 0, best first.
- Keep designed layouts that match the proposed style mood: posters, magazine spreads, carousels, presentation boards, typography.
- Drop photographs, selfies, product shots, interiors with no type, memes, and app screenshots.
- These images do not choose the style. Keep 3 to 6 mood references when that many designed layouts exist.
"""

_DIRECTOR_SYSTEM = """You are the art director. Follow the proposed style and build the structure of every slide.
Return JSON only:
{
  "reference_index": 0,
  "title": "",
  "direction": "",
  "palette": {"bg":"","text":"","secondary":"","accent":""},
  "fonts": {"display":"","body":""},
  "variation": "",
  "motifs": [""],
  "slides": [{
    "groups": [{
      "id": "",
      "box": {"x":0.0,"y":0.0,"w":0.0,"h":0.0},
      "items": [{"kind":"heading","text":"","size":72}]
    }]
  }]
}
Rules:
- The style is already proposed. Keep that name, variation, palette, fonts, and motifs unless a value is missing.
- Attached Pinterest images are mood only. Do not copy a pin, rebuild its layout, or extract a new system from one image.
- Invent the deck structure from the proposed style and the topic. The result should still feel like Pinterest design: clear zones, confident type, and a pin-ready crop.
- Keep one visual system across the whole deck, including the last CTA or thanks slide. Slides may repeat the system with different content. Do not invent a new collage on every slide.
- Use the proposed palette. Keep text readable against the background.
- Fonts only from the allowed list. Keep the proposed pair unless it is missing.
- For a carousel, keep the proposed variation: split, stylistic, or minimalism. Rebuild every slide in that one variation.
- Every group needs an exact box in canvas fractions from 0 to 1.
- Leave text fields empty. Later copy will fill them. Still reserve one heading. Add a body or list close under the heading when the slide needs a sentence. A chart, table, or comparison can replace the body.
- One idea per slide. Do not add kicker, caption, label, mark, slide numbers, idea numbers, or a second heading or body block.
- Image prompts are English searches for the photograph or object that belongs in that crop. No letters in the prompt.
- Use kind image for photographs. Use kind illustration when a small isolated object or simple drawing explains the idea better than a photograph.
- When the brief needs it, add the visual that carries the idea:
  - kind chart with chartType bar and empty series, only when the brief has real numbers to compare
  - kind table with empty columns and rows, when several facts share the same fields
  - two kind card groups, when the idea is A versus B
  - kind metric, when one real number from the brief is the point of the slide
  - kind list, when the idea is a short set of steps or parts
- Use at most one of chart, table, comparison, or photo on a slide. An illustration may sit beside them.
- Do not invent statistics. If the brief has no numbers, do not add a chart or metric.
- Set rounded true or false on photos to match the reference crop.
- Full-bleed photos are allowed when the reference uses them. Keep text off the photo unless the reference places type on a quiet area of the image.
- If the brief is a guide, each middle slide is one step. If it asks for sources, one slide is a source list. If it is about code, code is its own kind code group. If it compares options, one slide is a comparison. If it has numbers or a table, one slide can be a chart or table.
- Do not add slide numbers, page counters, idea counters such as Idea 02, or decorative filler.
- A carousel is a vertical social card. A presentation is 16:9.
- Return exactly the requested number of slides.
"""

_COPY_SYSTEM = """You fill the designed slide groups with real copy. Return JSON only:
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
- Each slide finishes one complete thought. Spread the brief across slides. Do not dump every fact on slide 1.
- Slide 1 is a hook. Middle slides carry one idea each.
- Fill only the first heading and the first body, list, quote, cta, or code. Leave kickers, captions, labels, marks, and any extra heading or body empty.
- If the slide has a chart, fill series with labels and numbers from the brief only. If the brief has no numbers, leave series empty.
- If the slide has a table, fill columns and rows from the brief only.
- If the slide has two cards, write the two sides of the comparison.
- If the slide has a metric, write only a real number from the brief.
- Keep illustration prompts as English object searches, with no letters.
- For a carousel the last slide is a CTA. For a presentation the last slide is thanks.
- Thanks is only the heading. The last body must say something concrete about the topic.
- Write only words the audience should read. Ignore placeholder or instructional text from the design plan. Never describe the slide role, never write intros such as вводная часть презентации or первые две идеи, and never write labels such as Идея 02.
- If a heading promises N days, steps, or rules, write those N readable labeled points.
- Use only facts from the brief. Do not invent prices, ratings, discounts, or statistics.
- If the user pasted slide text, keep that wording.
- Headings stay short. Body is one paragraph or a real short list of 2 to 7 items.
- Write like a person. No em dashes, en dashes, quotation marks, or filler lists.
- Keep code in kind code. Keep a guide as steps. Keep sources as a readable list of names from the brief.
- Keep chart numbers, table cells, and comparison cards faithful to the brief. Do not invent missing values.
- Every sentence must be complete and grammatical. Do not smash two thoughts into one broken line.
- Write one heading and one body. Do not repeat the same sentence in another group.
"""


def propose_style(
    *,
    topic: str,
    fmt: str,
    language: str,
    style_hint: str | None,
) -> dict[str, Any]:
    try:
        raw = llm.chat_json(
            system=_STYLE_SYSTEM + "\nAllowed fonts: " + ", ".join(allowed(language)),
            user=f"Topic: {topic}\nFormat: {fmt}\nLanguage: {language}\nStyle hint: {style_hint or '-'}\nBrief form: {brief_form(topic)}",
            temperature=0.5,
            timeout=60,
            title="design-style-propose",
            model=config.for_task("director"),
        )
    except Exception:
        raw = {}
    return _normalize_style(raw, fmt, topic, language, style_hint)


def find_references(
    *,
    topic: str,
    fmt: str,
    style_hint: str | None,
    references: list[str],
    queries: list[str] | None = None,
) -> list[str]:
    found = [item for item in references if item][:12]
    queries = [item for item in (queries or []) if item] or _design_queries(topic, fmt, style_hint)
    try:
        pinned = search.search_pinterest_references(queries, 12)
    except Exception:
        pinned = []
    for url in pinned:
        if url not in found:
            found.append(url)
    token = config.optional_env("ARENA_TOKEN")
    if token and len(found) < 12:
        try:
            searched = search.search_style_references(queries, 12, bearer_token=token)
        except Exception:
            searched = []
        for url in searched:
            if url not in found:
                found.append(url)
    return _select_references(found[:12], topic=topic, fmt=fmt)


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
    proposal: dict[str, Any] | None = None,
) -> dict[str, Any]:
    shown = [item for item in references if item][:6]
    brief_text = _brief(topic, answers, language, fmt, slides_count, style_name, brand, shown, proposal)
    raw = _ask_director(brief_text, shown, language)
    if not _complete(raw, slides_count):
        retry = _ask_director(
            brief_text + "\nPrevious answer was incomplete. Return a full palette, fonts, and every slide with groups and boxes.",
            shown,
            language,
        )
        if _complete(retry, slides_count):
            raw = retry
    design = _normalize_choice(raw, fmt, slides_count, topic, language, style_name, proposal)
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
                    "variation": design.get("variation"),
                    "motifs": design.get("motifs"),
                    "slides": [
                        {
                            "groups": [
                                {
                                    "id": group.get("id"),
                                    "items": [_copy_slot(item) for item in group.get("items") or []],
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
            model=config.for_task("copy"),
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


def _ask_director(brief_text: str, references: list[str], language: str) -> dict[str, Any]:
    try:
        raw = llm.chat_json(
            system=_DIRECTOR_SYSTEM + "\nAllowed fonts: " + ", ".join(allowed(language)),
            user=_with_images(brief_text, references),
            temperature=0.4,
            timeout=120,
            title="director-design",
            model=config.for_task("director"),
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
        if not all(isinstance(group, dict) and isinstance(group.get("box"), dict) for group in groups):
            return False
        if any(not group.get("box") for group in groups if isinstance(group, dict)):
            return False
    return True


def _normalize_style(raw: object, fmt: str, topic: str, language: str, style_hint: str | None) -> dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    variation = _carousel_variation(data.get("variation"), fmt, topic, style_hint or str(data.get("name") or ""))
    queries = [str(item).strip() for item in (data.get("queries") or []) if str(item).strip()]
    name = str(data.get("name") or style_hint or "").strip()[:80]
    direction = str(data.get("direction") or "").strip()[:240]
    palette = data.get("palette") if isinstance(data.get("palette"), dict) else {}
    fonts = fit(language, data.get("fonts") if isinstance(data.get("fonts"), dict) else {})
    motifs = [str(item).strip() for item in (data.get("motifs") or []) if str(item).strip()][:6]
    if not queries:
        queries = search.build_design_queries(topic, fmt, name or style_hint)
    return {
        "name": name or (variation or "pinterest style"),
        "direction": direction,
        "variation": variation,
        "palette": compose.structure_palette(palette) if palette.get("bg") else {},
        "fonts": fonts,
        "motifs": motifs,
        "queries": queries[:8],
    }


def _design_queries(topic: str, fmt: str, style_hint: str | None) -> list[str]:
    fallback = search.build_design_queries(topic, fmt, style_hint)
    try:
        raw = llm.chat_json(
            system=_QUERY_SYSTEM,
            user=f"Topic: {topic}\nFormat: {fmt}\nProposed style: {style_hint or '-'}",
            temperature=0.4,
            timeout=40,
            title="design-reference-queries",
            model=config.for_task("director"),
        )
    except Exception:
        return fallback
    queries = [str(item).strip() for item in (raw.get("queries") or []) if str(item).strip()]
    merged = list(dict.fromkeys([*queries, *fallback]))
    return merged[:8] or fallback


def _select_references(urls: list[str], *, topic: str, fmt: str) -> list[str]:
    shown = [item for item in urls if item][:8]
    if len(shown) <= 3:
        return shown
    try:
        raw = llm.chat_json(
            system=_SELECT_SYSTEM,
            user=_with_images(
                f"Topic: {topic}\nFormat: {fmt}\nKeep the designed layouts that can donate a deck structure.",
                shown,
            ),
            temperature=0.2,
            timeout=90,
            title="design-reference-select",
            model=config.for_task("director"),
        )
    except Exception:
        return shown[:6]
    keep = raw.get("keep") if isinstance(raw, dict) else None
    picked: list[str] = []
    if isinstance(keep, list):
        for item in keep:
            try:
                index = int(item)
            except (TypeError, ValueError):
                continue
            if 0 <= index < len(shown) and shown[index] not in picked:
                picked.append(shown[index])
    return (picked or shown)[:6]


def _brief(
    topic: str,
    answers: list[str],
    language: str,
    fmt: str,
    slides_count: int,
    style_name: str | None,
    brand: str | None,
    references: list[str],
    proposal: dict[str, Any] | None = None,
) -> str:
    proposed = proposal if isinstance(proposal, dict) else {}
    style_block = ""
    if proposed:
        style_block = "Proposed style:\n" + json.dumps({
            "name": proposed.get("name"),
            "direction": proposed.get("direction"),
            "variation": proposed.get("variation"),
            "palette": proposed.get("palette"),
            "fonts": proposed.get("fonts"),
            "motifs": proposed.get("motifs"),
        }, ensure_ascii=False) + "\n"
    return (
        f"Format: {fmt}\nLanguage: {language}\nSlides: {slides_count}\n"
        f"Brand: {brand or '-'}\nStyle hint: {style_name or '-'}\n"
        f"{style_block}"
        f"Brief form: {brief_form(topic)}\n"
        f"Pinterest mood images attached: {len(references)}\n"
        f"Brief:\n{topic}\n"
        f"Answers:\n" + ("\n".join(answers) if answers else "- none")
    )


def _with_images(brief_text: str, references: list[str]) -> str | list[dict[str, Any]]:
    if not references:
        return brief_text + "\nNo Pinterest mood images were found. Build the deck from the proposed style and keep that structure across every slide, including the last slide."
    return [
        {"type": "text", "text": brief_text + "\nPinterest mood images are attached in order, starting at index 0. Use them as mood, not as a layout to copy."},
        *[{"type": "image_url", "image_url": {"url": url}} for url in references],
    ]


def _normalize_choice(
    raw: dict[str, Any],
    fmt: str,
    slides_count: int,
    topic: str,
    language: str = "ru",
    style_name: str | None = None,
    proposal: dict[str, Any] | None = None,
) -> dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    proposed = proposal if isinstance(proposal, dict) else {}
    variation = _carousel_variation(
        data.get("variation") or proposed.get("variation"),
        fmt,
        topic,
        style_name or str(proposed.get("name") or ""),
    )
    slides_in = data.get("slides") if isinstance(data.get("slides"), list) else []
    slides = []
    for index in range(slides_count):
        source = slides_in[index] if index < len(slides_in) and isinstance(slides_in[index], dict) else {}
        slide = compose.without_extra_copy(compose.normalize_slide(source, index, fmt))
        if not slide.get("groups"):
            slide = compose.without_extra_copy(compose.normalize_slide(_fallback_structure(index, slides_count, fmt, variation), index, fmt))
        slides.append(slide)
    palette = data.get("palette") if isinstance(data.get("palette"), dict) else {}
    if not palette.get("bg") and isinstance(proposed.get("palette"), dict):
        palette = proposed.get("palette") or {}
    fonts_in = data.get("fonts") if isinstance(data.get("fonts"), dict) else {}
    if not fonts_in and isinstance(proposed.get("fonts"), dict):
        fonts_in = proposed.get("fonts") or {}
    fonts = fit(language, fonts_in)
    motifs = [str(item).strip() for item in (data.get("motifs") or proposed.get("motifs") or []) if str(item).strip()][:6]
    return {
        "title": str(data.get("title") or topic[:80]).strip()[:80],
        "direction": str(data.get("direction") or proposed.get("direction") or "").strip()[:240],
        "style": str(proposed.get("name") or style_name or "proposed").strip()[:80],
        "variation": variation,
        "palette": compose.structure_palette(palette),
        "fonts": fonts,
        "motifs": motifs,
        "slides": slides,
    }


def _carousel_variation(raw: object, fmt: str, topic: str, style_name: str | None) -> str:
    if fmt != "carousel":
        return ""
    for value in (raw, style_name):
        name = str(value or "").strip().casefold()
        aliases = {
            "split": "split",
            "сплит": "split",
            "stylistic": "stylistic",
            "стильный": "stylistic",
            "стилистика": "stylistic",
            "minimalism": "minimalism",
            "minimal": "minimalism",
            "минимализм": "minimalism",
        }
        if name in aliases:
            return aliases[name]
        for key, mapped in aliases.items():
            if key in name:
                return mapped
    blob = f"{topic} {style_name or ''}".casefold()
    if any(word in blob for word in ("минимал", "minimal", "saas", "финанс", "юрист", "банк", "отчет", "отчёт")):
        return "minimalism"
    if any(word in blob for word in ("мод", "fashion", "красот", "бренд", "постер", "арт", "дизайн", "style")):
        return "stylistic"
    if any(word in blob for word in ("путеше", "travel", "еда", "food", "товар", "product", "интерьер")):
        return "split"
    return _CAROUSEL_VARIATIONS[sum(ord(char) for char in topic) % 3]


def _fallback_structure(index: int, slides_count: int, fmt: str, variation: str = "") -> dict[str, Any]:
    del index, slides_count
    if fmt == "presentation":
        groups = [
            {"id": "heading", "box": {"x": 0.06, "y": 0.10, "w": 0.42, "h": 0.32}, "items": [{"kind": "heading", "text": ""}]},
            {"id": "body", "box": {"x": 0.06, "y": 0.46, "w": 0.40, "h": 0.28}, "items": [{"kind": "body", "text": ""}]},
            {"id": "image", "box": {"x": 0.52, "y": 0.08, "w": 0.42, "h": 0.84}, "items": [{"kind": "image", "prompt": "photograph of the topic"}]},
        ]
        return {"groups": groups}
    if variation == "minimalism":
        groups = [
            {"id": "heading", "box": {"x": 0.10, "y": 0.16, "w": 0.80, "h": 0.24}, "items": [{"kind": "heading", "text": ""}]},
            {"id": "body", "box": {"x": 0.10, "y": 0.44, "w": 0.62, "h": 0.18}, "items": [{"kind": "body", "text": ""}]},
            {"id": "image", "box": {"x": 0.10, "y": 0.70, "w": 0.36, "h": 0.20}, "items": [{"kind": "image", "prompt": "photograph of the topic"}]},
        ]
    elif variation == "stylistic":
        groups = [
            {"id": "heading", "box": {"x": 0.06, "y": 0.06, "w": 0.88, "h": 0.26}, "items": [{"kind": "heading", "text": ""}]},
            {"id": "image", "box": {"x": 0.18, "y": 0.34, "w": 0.74, "h": 0.42}, "items": [{"kind": "image", "prompt": "photograph of the topic"}]},
            {"id": "body", "box": {"x": 0.06, "y": 0.80, "w": 0.70, "h": 0.14}, "items": [{"kind": "body", "text": ""}]},
        ]
    else:
        groups = [
            {"id": "heading", "box": {"x": 0.06, "y": 0.12, "w": 0.42, "h": 0.30}, "items": [{"kind": "heading", "text": ""}]},
            {"id": "body", "box": {"x": 0.06, "y": 0.46, "w": 0.40, "h": 0.28}, "items": [{"kind": "body", "text": ""}]},
            {"id": "image", "box": {"x": 0.52, "y": 0.08, "w": 0.42, "h": 0.84}, "items": [{"kind": "image", "prompt": "photograph of the topic"}]},
        ]
    return {"groups": groups}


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
            written_text = str(update.get("text") or "").strip()
            kind = str(next_item.get("kind") or "")
            if kind == "chart":
                series = compose.chart_series(update.get("series") or next_item.get("series"))
                next_item["series"] = series
                if update.get("chartType"):
                    next_item["chartType"] = compose.chart_type(update.get("chartType"))
            elif kind == "table":
                columns, rows = compose.table_data(
                    update.get("columns") or next_item.get("columns"),
                    update.get("rows") or next_item.get("rows"),
                )
                next_item["columns"] = columns
                next_item["rows"] = rows
            elif kind == "card":
                written_about = str(update.get("about") or "").strip()
                if written_text and not orchestrate.is_meta_copy(written_text):
                    next_item["text"] = written_text
                if written_about and not orchestrate.is_meta_copy(written_about):
                    next_item["about"] = written_about
            elif kind not in {"image", "illustration"} and written_text and not orchestrate.is_meta_copy(written_text):
                next_item["text"] = written_text
            elif kind not in {"image", "illustration"} and orchestrate.is_meta_copy(next_item.get("text")):
                next_item["text"] = ""
            items.append(next_item)
        groups.append({**group, "items": items})
    if orchestrate.is_meta_copy(heading):
        heading = ""
    if orchestrate.is_meta_copy(about):
        about = ""
    slide = compose.without_extra_copy(compose.normalize_slide({**planned, "heading": heading, "about": about, "groups": groups}, index, fmt))
    if not slide.get("heading"):
        slide["heading"] = topic[:80]
    return compose.without_extra_copy(slide)

_BRIEF_GUIDE = re.compile(r"(?i)\b(гайд|guide|how to|как сделать|tutorial|инструкц|шаг(?:и|ов)?|roadmap)\b")
_BRIEF_SOURCE = re.compile(r"(?i)\b(источник|источники|sources?|ссылк|литератур|references?)\b")
_BRIEF_CODE = re.compile(r"(?i)\b(код|code|python|javascript|typescript|rust|sql|api|функци|function)\b")
_BRIEF_COMPARE = re.compile(r"(?i)\b(сравн\w*|versus|vs|против|до и после|before and after)\b")
_BRIEF_DATA = re.compile(r"(?i)\b(метрик\w*|статист\w*|график\w*|диаграмм\w*|таблиц\w*|отчет\w*|отчёт\w*|продаж\w*|процент\w*|chart|table|data|kpi)\b")


def brief_form(topic: str) -> str:
    blob = str(topic or "")
    if _BRIEF_CODE.search(blob):
        return "code"
    if _BRIEF_SOURCE.search(blob):
        return "sources"
    if _BRIEF_GUIDE.search(blob):
        return "guide"
    if _BRIEF_COMPARE.search(blob):
        return "compare"
    if _BRIEF_DATA.search(blob):
        return "data"
    return "story"


def _copy_slot(item: dict[str, Any]) -> dict[str, Any]:
    slot = {"kind": item.get("kind"), "prompt": item.get("prompt"), "text": item.get("text")}
    kind = str(item.get("kind") or "")
    if kind == "chart":
        slot["chartType"] = item.get("chartType") or "bar"
        slot["series"] = item.get("series") or []
    elif kind == "table":
        slot["columns"] = item.get("columns") or []
        slot["rows"] = item.get("rows") or []
    elif kind == "card":
        slot["about"] = item.get("about") or ""
    return slot


def fill_objects(
    slides: list[dict[str, Any]],
    *,
    topic: str,
    fmt: str,
    assets: list[str] | None = None,
) -> list[dict[str, Any]]:
    pending_assets = [item for item in (assets or []) if item]
    used: set[str] = set()
    jobs: list[tuple[int, int, int]] = []
    out = _clone(slides)
    asset_cursor = 0
    for slide_index, slide in enumerate(out):
        for group_index, group in enumerate(slide.get("groups") or []):
            for item_index, item in enumerate(group.get("items") or []):
                if item.get("kind") not in {"image", "illustration"}:
                    continue
                src = str(item.get("src") or "").strip()
                if src:
                    used.add(src)
                    continue
                if item.get("kind") == "image" and asset_cursor < len(pending_assets):
                    item["src"] = pending_assets[asset_cursor]
                    used.add(pending_assets[asset_cursor])
                    asset_cursor += 1
                    continue
                jobs.append((slide_index, group_index, item_index))
    if not jobs:
        return [_stamp(slide, index, fmt) for index, slide in enumerate(out)]

    lock = threading.Lock()
    search_jobs = _photo_search_jobs(out, jobs)

    def one(job: tuple[int, int, int]) -> tuple[int, int, int, str]:
        slide_index, group_index, item_index = job
        item = out[slide_index]["groups"][group_index]["items"][item_index]
        heading = str(out[slide_index].get("heading") or "")
        prompt = str(item.get("prompt") or heading or topic).strip() or topic
        illustration = item.get("kind") == "illustration"
        prefer_search = illustration or job in search_jobs
        url = _search_one(topic, heading, prompt, used, lock, illustration=illustration) if prefer_search else ""
        if not url:
            url = _generate_one(prompt, fmt, topic, illustration=illustration)
        if not url and not illustration and not prefer_search:
            url = _search_one(topic, heading, prompt, used, lock)
        if url and illustration:
            url = compose.cutout_background(url) or url
        if url and not illustration and compose.image_too_dark(url):
            retry = _generate_one(
                f"{prompt}. Well lit, clearly visible {heading or topic}",
                fmt,
                topic,
                illustration=False,
            )
            if retry and not compose.image_too_dark(retry):
                url = retry
        if url:
            with lock:
                used.add(url)
        return slide_index, group_index, item_index, url

    workers = min(6, max(1, len(jobs)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        filled = list(pool.map(one, jobs))
    for slide_index, group_index, item_index, url in filled:
        if not url:
            continue
        out[slide_index]["groups"][group_index]["items"][item_index]["src"] = url
    return [_stamp(slide, index, fmt) for index, slide in enumerate(out)]


def _clone(slides: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {**slide, "groups": [{**group, "items": [dict(item) for item in group.get("items") or []]} for group in slide.get("groups") or []]}
        for slide in slides
    ]


def _stamp(slide: dict[str, Any], index: int, fmt: str) -> dict[str, Any]:
    normalized = compose.normalize_slide(slide, index, fmt)
    for group in normalized.get("groups") or []:
        for item in group.get("items") or []:
            if item.get("kind") != "illustration" or not item.get("src"):
                continue
            item["src"] = compose.cutout_background(str(item["src"])) or item["src"]
    media_items = [item for group in normalized.get("groups") or [] for item in group.get("items") or [] if item.get("kind") in {"image", "illustration"}]
    photo = next((item for item in media_items if item.get("kind") == "image" and item.get("src")), None)
    fallback = next((item for item in media_items if item.get("src")), None)
    chosen = photo or fallback
    image = (chosen or {}).get("src") or ""
    prompt = next((item.get("prompt") for item in media_items if item.get("kind") == "image"), "") or next((item.get("prompt") for item in media_items), "")
    normalized["imageUrl"] = image or ""
    normalized["imagePrompt"] = prompt or ""
    return normalized


def _photo_search_jobs(
    slides: list[dict[str, Any]],
    jobs: list[tuple[int, int, int]],
) -> set[tuple[int, int, int]]:
    photo_jobs: list[tuple[int, int, int]] = []
    for job in jobs:
        slide_index, group_index, item_index = job
        item = slides[slide_index]["groups"][group_index]["items"][item_index]
        if item.get("kind") == "image":
            photo_jobs.append(job)
    if not photo_jobs:
        return set()
    order = list(photo_jobs)
    random.shuffle(order)
    take = (len(order) + 1) // 2
    return set(order[:take])


def _search_one(
    topic: str,
    heading: str,
    prompt: str,
    used: set[str],
    lock: threading.Lock,
    *,
    illustration: bool = False,
) -> str:
    token = config.optional_env("ARENA_TOKEN")
    if not token:
        return ""
    with lock:
        exclude = set(used)
    try:
        if illustration:
            found = search.search_arena_for_illustrations(
                topic,
                6,
                bearer_token=token,
                heading=heading,
                prompt=prompt,
                exclude_urls=exclude,
            )
        else:
            found = search.search_arena_for_images(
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
        with lock:
            if url in used:
                continue
            used.add(url)
            return url
    return ""


def _generate_one(prompt: str, fmt: str, topic: str, *, illustration: bool = False) -> str:
    if illustration:
        scene = (
            f"{prompt or topic}. Isolated Pinterest Style filler object: arrow, doodle, sticker, or small illustration. "
            "One object only, flat solid plain background, no shadow plate, no text, no letters, no words, no captions, no logos, no watermarks."
        )[:1800]
        aspect = "1:1"
    else:
        scene = (
            f"{prompt or topic}. Isolated object or photograph for a designed slide. "
            "Show the real subject, well lit and fully visible. No text, no letters, no words, no captions, no logos, no watermarks."
        )[:1800]
        aspect = compose.aspect_for(fmt)
    try:
        result = media.generate_image(
            scene,
            model=config.image_for(fmt),
            aspect_ratio=aspect,
            resolution="1K",
        )
    except Exception:
        return ""
    images = result.get("images") or []
    first = images[0] if images and isinstance(images[0], dict) else {}
    url = str(first.get("url") or "")
    if not url and first.get("b64_json"):
        url = "data:image/png;base64," + str(first.get("b64_json"))
    return url

_MAX_SLIDES = 12


def collect_style_references(
    *,
    style_name: str | None,
    references: list[str],
) -> tuple[str, list[str], str]:
    hint = str(style_name or "").strip()
    found = [item for item in references if item][:12]
    return hint, found, ""


def analyze(payload: dict[str, Any]) -> dict[str, Any]:
    prepared = brief.prepare(payload)
    style, references, notes = collect_style_references(
        style_name=str(prepared.payload.get("style_name") or "").strip() or None,
        references=prepared.references,
    )
    result = brief.analyze(
        prepared.topic,
        language=prepared.language,
        answers=prepared.answers,
        context=prepared.topic,
        fmt=prepared.fmt,
        assets=prepared.assets,
        style_rules=notes or None,
    )
    locked_brief = dict(result.get("brief") or {})
    if style:
        locked_brief["style"] = style
    if references:
        locked_brief["references"] = references
    result["brief"] = locked_brief
    result["language"] = prepared.language
    result["format"] = prepared.fmt
    result["extracted"] = prepared.payload.get("extracted")
    result["sources"] = prepared.payload.get("sources")
    result["suggested_formats"] = prepared.payload.get("suggested_formats")
    return result


def produce(payload: dict[str, Any]) -> dict[str, Any]:
    prepared = brief.prepare(payload)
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


def _visual(prepared: brief.Prepared, fmt: str) -> dict[str, Any]:
    payload = prepared.payload
    locked = brief.lock(prepared.topic, slides_count=int(payload.get("slides_count") or 0) or None)
    count = _slide_count(fmt, {**payload, "answers": prepared.answers}, locked)
    brand = str(payload.get("brand") or "").strip() or None
    style_name = str(payload.get("style_name") or "").strip() or None
    show_numbers = brief.parse_numbering(prepared.answers) is True
    proposal = propose_style(
        topic=prepared.topic,
        fmt=fmt,
        language=prepared.language,
        style_hint=style_name,
    )
    references = find_references(
        topic=prepared.topic,
        fmt=fmt,
        style_hint=str(proposal.get("name") or style_name or "") or None,
        references=prepared.references,
        queries=proposal.get("queries") if isinstance(proposal.get("queries"), list) else None,
    )
    design = choose_design(
        topic=prepared.topic,
        answers=prepared.answers,
        language=prepared.language,
        fmt=fmt,
        slides_count=count,
        style_name=str(proposal.get("name") or style_name or "") or None,
        brand=brand,
        references=references,
        proposal=proposal,
    )
    design = write_copy(
        design,
        topic=prepared.topic,
        answers=prepared.answers,
        language=prepared.language,
        fmt=fmt,
        brand=brand,
    )
    design["fonts"] = fit(prepared.language, design.get("fonts"))
    design["slides"] = _pad_slides(design["slides"], count, fmt, prepared.topic)
    design["slides"] = _lock_copy(design["slides"], locked, fmt)
    design["slides"] = orchestrate.run(
        design["slides"],
        fmt=fmt,
        language=prepared.language,
        topic=prepared.topic,
        locked=locked,
    )
    design["slides"] = orchestrate.shape_for_brief(design["slides"], prepared.topic, fmt)
    design["slides"] = fill_objects(
        design["slides"],
        topic=prepared.topic,
        fmt=fmt,
        assets=prepared.assets,
    )
    design["slides"] = _lock_copy(design["slides"], locked, fmt)
    meta = {
        "title": design.get("title") or prepared.topic[:80],
        "language": prepared.language,
        "showNumbers": show_numbers,
        "palette": design["palette"],
        "fonts": design["fonts"],
        "layer_direction": design.get("layer_direction") or "",
        "format": fmt,
        "style": design.get("style") or "proposed",
        "variation": design.get("variation") or "",
        "direction": design.get("direction") or "",
        "from_reference": bool(design.get("references")),
        "reference": design.get("reference") or "",
        "motifs": design.get("motifs") or [],
        "photo_filter": "",
        "model": "reference",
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
            "model": "reference",
            "images": [{"url": slide.get("imageUrl"), "prompt": slide.get("imagePrompt")} for slide in slides if slide.get("imageUrl")],
        },
        "brief": {"answers": prepared.answers},
    }


def _text(prepared: brief.Prepared) -> dict[str, Any]:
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


def _ad(prepared: brief.Prepared) -> dict[str, Any]:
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
        model=config.image_for("ad"),
        aspect_ratio="1:1",
        resolution="1K",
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


def _image(prepared: brief.Prepared) -> dict[str, Any]:
    plan = llm.chat_json(
        system=(
            "Write one image prompt. Return JSON only: "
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
        model=config.for_task("image"),
        aspect_ratio=str(prepared.payload.get("aspect_ratio") or "3:4"),
        resolution="1K",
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


def _video(prepared: brief.Prepared) -> dict[str, Any]:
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
        model=config.for_task("video"),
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
        out.append(compose.normalize_slide({"heading": topic[:80]}, index, fmt))
    return out[:count]


def _slide_count(fmt: str, payload: dict[str, Any], locked: dict[str, Any]) -> int:
    if fmt == "reel":
        return 4
    wanted = (
        brief.parse_slides_count(payload.get("answers") if isinstance(payload.get("answers"), list) else None)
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
            groups = [{"id": "copy", "box": compose.default_box(), "items": []}]
        groups[0]["items"] = [{"kind": kind, "text": text, "size": 112 if kind == "heading" and fmt == "presentation" else 72 if kind == "heading" else 36 if fmt == "presentation" else 32, "align": "left", "weight": "bold" if kind == "heading" else "normal", "font": "display" if kind == "heading" else "body", "prompt": "", "src": "", "about": "", "color": ""}, *groups[0].get("items", [])]
    return compose.normalize_slide({**slide, "groups": groups}, index, fmt)


def _photo_prompt(prompt: str, topic: str) -> str:
    subject = prompt.strip() or topic
    return (
        f"{subject}. Photograph or clean visual that matches this meaning: {topic}. "
        "Show the real subject of the slide, not a metaphor. "
        "Leave a quiet area for a headline. "
        "No text, no letters, no words, no captions, no logos, no watermarks."
    )[:1800]


def _refs(prepared: brief.Prepared) -> list[str]:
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

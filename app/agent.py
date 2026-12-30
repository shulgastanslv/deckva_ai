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
)
_LATIN = _CYRILLIC + ("Fraunces", "DM Sans", "Outfit")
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

_FONT_SYSTEM = """You choose fonts for a Pinterest Style deck.
Return JSON only: {"display":"","body":""}
Rules:
- Both fonts must come from the allowed list.
- Display is for headings. Body is for paragraphs.
- The pair must fit the request language and stay readable.
- Prefer a Pinterest editorial pairing: expressive display, calm body.
"""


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


def choose(
    *,
    language: str,
    current: object = None,
    direction: str = "",
    topic: str = "",
) -> dict[str, str]:
    fallback = fit(language, current)
    names = allowed(language)
    try:
        raw = llm.chat_json(
            system=_FONT_SYSTEM + "\nAllowed fonts: " + ", ".join(names),
            user=(
                f"Language: {brief.language_name(language)} ({language})\n"
                f"Direction: {direction or 'Pinterest Style'}\n"
                f"Topic: {topic}\n"
                f"Current fonts: {fallback}"
            ),
            temperature=0.3,
            timeout=40,
            title="font-language",
            model=config.for_task("analyze"),
        )
    except Exception:
        return fallback
    return fit(language, raw if isinstance(raw, dict) else fallback)


_QUERY_SYSTEM = """You write search queries for designer and style references, not stock photos.
Return JSON only: {"queries":["","","","",""]}
Rules:
- Each query looks for designed layouts: editorial spreads, studio posters, magazine pages, carousel systems, or presentation boards.
- Prefer designer, graphic design, editorial layout, typography, and Are.na layout language, plus the topic and format.
- You may include Pinterest Style when the brief asks for that look.
- Search designed work. Do not search for random photography, app screenshots, or memes.
"""

_DIRECTOR_SYSTEM = """You design in Pinterest Style. Choose one Pinterest Style reference for mood, then invent the slide structures yourself.
Return JSON only:
{
  "reference_index": 0,
  "title": "",
  "direction": "",
  "palette": {"bg":"","text":"","secondary":"","accent":""},
  "fonts": {"display":"Manrope","body":"Manrope"},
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
- Stay in a designed editorial style: layered objects, tactile crops, collage or magazine layouts, human slide rhythm.
- Look at the attached designer references. Pick the reference that best fits THIS topic. Do not pick a generic template.
- Rebuild the same structure as the chosen reference: the same zones, crop rhythm, type placement, and layering.
- Adapt that structure to this topic. Do not paste the reference image as a slide, and do not copy its words.
- You decide how every slide looks, but the deck must keep the reference structure instead of a stock carousel recipe.
- Do not default to a full-bleed photo with a heading on top. Use that only if this topic truly needs it, and never on most slides.
- Mix structures across the deck: type-led slides, split photo and copy, offset crops, stacked photos, asymmetric margins, overlapping objects, quiet text slides.
- Invent a distinct composition for every slide. Neighboring slides must not share the same structure.
- The same deck brief generated again must be free to look different. Do not reuse one safe arrangement.
- Do not use named layout templates. Place every group yourself with exact boxes.
- Every group must have its own box. Do not omit boxes.
- Separate every object: photo, cutout, ui card, frame, tape, shape, texture. One image item per media group.
- Image prompts are English object searches, not full-slide scenes, and must not ask for letters.
- Each photo must show the subject of that slide heading, stay well lit, and keep the object readable.
- Keep photos inside the slide with a clear margin. Do not crop the subject at the canvas edge.
- Use kind illustration for stickers, tape, stamps, doodles, clay, and other isolated objects. Use kind image for photographs.
- Isolated objects must be prompted as one object on a flat plain background, with no letters.
- An illustration must name a concrete object from the slide heading or topic. Circles, blobs, squiggles, and abstract marks are not allowed.
- Boxes are fractions of the canvas, from 0 to 1. Keep text on the background, not on top of a photo. Keep text readable.
- For each photo set rounded true or false. Round inset crops and collage pieces. Keep large editorial crops square.
- If the brief is a guide, give each middle slide one step: heading plus a short readable list or paragraph.
- If the brief asks for sources, reserve a slide with a readable source list. Keep real source names from the brief.
- If the brief is about code, put the code in its own kind code group. Do not mix code into a body paragraph.
- Put each heading and each body once. Do not repeat the same sentence in two groups.
- Use large type. Presentation headings should be 88 to 120. Carousel headings should be 64 to 84. Body should be at least 32 on presentations and 28 on carousels.
- Give heading and body groups enough height for that type. Heading boxes need at least 0.18 height. Body and list boxes need at least 0.16 height. Do not shrink copy to fit a tiny box.
- If a heading promises N days, steps, or rules, reserve one readable list or paragraph for those N points. Do not scatter tiny unlabeled labels.
- Body text must use the palette text color, not a pale tint of the background.
- Do not place cards, panels, plates, or rectangles behind text, captions, labels, or page numbers. Text sits directly on the slide background or photo.
- Do not add slide numbers, page counters, isolated numbers, or marks like 01, 02, 01 / 04. Numbering is added separately.
- Do not place small decorative illustrations on a text-only slide. Put a small object only next to a photo, and never repeat the same mascot on later slides.
- The illustration must belong to the slide topic. Do not add a generic circle, blob, or unrelated mascot.
- Fonts only from the allowed list.
- Choose a palette mood for this deck: minimal, vivid, pastel, dark, or editorial. The system assigns the final colors from real 2026 cases: Pantone Cloud Dancer, the Pinterest Palette, Transformative Teal, and the NYFW and LFW season colors.
- Keep the Threads and Pinterest style: paper or ink ground, one readable text color, and one accent. Do not invent neon cyan, candy pink, electric blue, or random AI gradients.
- Do not reuse the same pale Cool Blue background on every deck. Vary the mood with the topic and the reference.
- Do not default to generic cream. Cloud Dancer is the 2026 paper white.
- Do not write the final marketing copy. Leave every text field empty. Never write slide instructions, placeholders, or lines that describe what the slide should do.
- A carousel is a vertical social card. A presentation is 16:9. Keep one visual system across the whole deck.
- On a carousel, leave a free pocket for a short Pinterest mark: an arrow, a word in (), a word in [], or a // note. The system may add that mark.
- Motifs are recurring objects or marks that stretch the theme across slides: a bar, a frame, a paperclip, a crop style.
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
- Each slide finishes one complete thought. Spread the brief across slides. Do not dump every fact on slide 1.
- Slide 1 is a hook. Middle slides carry one idea each.
- For a carousel the last slide is a CTA. For a presentation the last slide is thanks.
- Thanks is only the heading. The last body must say something concrete about the topic.
- Write only words the audience should read. Ignore placeholder or instructional text from the design plan. Never describe the slide role.
- If a heading promises N days, steps, or rules, write those N readable labeled points.
- Use only facts from the brief. Do not invent prices, ratings, discounts, or statistics.
- If the user pasted slide text, keep that wording.
- Headings stay short. Body is one paragraph or a real short list of 2 to 7 items.
- Write like a person. No em dashes, en dashes, quotation marks, or filler lists.
- Keep code in kind code. Keep a guide as steps. Keep sources as a readable list of names from the brief.
- Carousel marks may use →, (), [], or //. Do not put those marks inside the heading.
- Every sentence must be complete and grammatical. Do not smash two thoughts into one broken line.
- Write each heading and each body once. Do not repeat the same sentence in another group.
"""


def find_references(
    *,
    topic: str,
    fmt: str,
    style_hint: str | None,
    references: list[str],
) -> list[str]:
    found = [item for item in references if item][:12]
    token = config.optional_env("ARENA_TOKEN")
    queries = _design_queries(topic, fmt, style_hint)
    if token:
        try:
            searched = search.search_style_references(queries, 12, bearer_token=token)
        except Exception:
            searched = []
        for url in searched:
            if url not in found:
                found.append(url)
    random.shuffle(found)
    return found[:12]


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
    shown = [item for item in references if item][:6]
    brief_text = _brief(topic, answers, language, fmt, slides_count, style_name, brand, shown)
    raw = _ask_director(brief_text, shown, language)
    if not _ready(raw, slides_count):
        retry = _ask_director(brief_text + "\n" + _director_retry_note(raw, slides_count), shown, language)
        if _better_design(retry, raw, slides_count):
            raw = retry
    design = _normalize_choice(raw, fmt, slides_count, topic, language, style_name)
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
            temperature=0.9,
            timeout=90,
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


def _ready(raw: dict[str, Any], slides_count: int) -> bool:
    slides = (raw.get("slides") or [])[:slides_count]
    return _complete(raw, slides_count) and design_is_varied(slides) and layout_is_readable(slides)


def _director_retry_note(raw: dict[str, Any], slides_count: int) -> str:
    if not _complete(raw, slides_count):
        return "Previous answer was incomplete. Return a full palette, fonts, and every slide with groups and boxes."
    slides = (raw.get("slides") or [])[:slides_count]
    if not layout_is_readable(slides):
        return (
            "Previous copy boxes were too small to stay readable. Give heading and body groups enough height. "
            "Do not scatter tiny unlabeled labels. If a heading promises several days or steps, keep those points in one readable list."
        )
    return (
        "Previous slide structures were too similar. Invent a new composition for every slide. "
        "Do not repeat a full-bleed photo with a heading on top. Neighboring slides must look different."
    )


def _better_design(candidate: dict[str, Any], current: dict[str, Any], slides_count: int) -> bool:
    if _ready(candidate, slides_count):
        return True
    if not _complete(candidate, slides_count):
        return False
    if not _complete(current, slides_count):
        return True
    candidate_slides = (candidate.get("slides") or [])[:slides_count]
    current_slides = (current.get("slides") or [])[:slides_count]
    if layout_is_readable(candidate_slides) and not layout_is_readable(current_slides):
        return True
    return _unique_structures(candidate_slides, slides_count) > _unique_structures(current_slides, slides_count)


def layout_is_readable(slides: list[dict[str, Any]]) -> bool:
    if not slides:
        return False
    for slide in slides:
        if not isinstance(slide, dict):
            return False
        groups = [group for group in (slide.get("groups") or []) if isinstance(group, dict)]
        micro = 0
        for group in groups:
            box = group.get("box") if isinstance(group.get("box"), dict) else {}
            try:
                height = float(box.get("h") or 0)
                width = float(box.get("w") or 0)
            except (TypeError, ValueError):
                return False
            kinds = [
                str(item.get("kind") or "")
                for item in (group.get("items") or [])
                if isinstance(item, dict)
            ]
            if "heading" in kinds and height and height < 0.12:
                return False
            if any(kind in {"body", "list", "quote"} for kind in kinds) and height and height < 0.10:
                return False
            if any(kind in {"caption", "label"} for kind in kinds) and height and height < 0.10:
                micro += 1
        if micro >= 3:
            return False
    return True


def design_is_varied(slides: list[dict[str, Any]]) -> bool:
    prints = [_structure_key(slide) for slide in slides if isinstance(slide, dict)]
    if len(prints) < 2:
        return True
    if any(left == right for left, right in zip(prints, prints[1:])):
        return False
    needed = max(2, (len(prints) + 1) // 2)
    return len(set(prints)) >= needed


def _unique_structures(slides: list[Any], slides_count: int) -> int:
    prints = [_structure_key(slide) for slide in slides[:slides_count] if isinstance(slide, dict)]
    return len(set(prints))


def _structure_key(slide: dict[str, Any]) -> str:
    parts: list[str] = []
    groups = slide.get("groups") if isinstance(slide.get("groups"), list) else []
    ranked = []
    for group in groups:
        if not isinstance(group, dict):
            continue
        box = group.get("box") if isinstance(group.get("box"), dict) else {}
        kinds = "+".join(sorted(
            str(item.get("kind") or "")
            for item in (group.get("items") or [])
            if isinstance(item, dict) and item.get("kind")
        )) or "group"
        ranked.append((
            round(float(box.get("y") or 0), 2),
            round(float(box.get("x") or 0), 2),
            kinds,
            _quantize_box(box),
        ))
    ranked.sort()
    for _y, _x, kinds, box in ranked:
        parts.append(f"{kinds}:{box}")
    return "|".join(parts) or "empty"


def _quantize_box(box: dict[str, Any]) -> str:
    values = []
    for key in ("x", "y", "w", "h"):
        try:
            raw = float(box.get(key) or 0)
        except (TypeError, ValueError):
            raw = 0.0
        values.append(str(int(max(0.0, min(1.0, raw)) * 4)))
    return ",".join(values)


def _design_queries(topic: str, fmt: str, style_hint: str | None) -> list[str]:
    fallback = search.build_design_queries(topic, fmt, style_hint)
    try:
        raw = llm.chat_json(
            system=_QUERY_SYSTEM,
            user=f"Topic: {topic}\nFormat: {fmt}\nStyle hint: {style_hint or '-'}",
            temperature=0.4,
            timeout=40,
            title="design-reference-queries",
            model=config.for_task("analyze"),
        )
    except Exception:
        return fallback
    queries = [str(item).strip() for item in (raw.get("queries") or []) if str(item).strip()]
    merged = list(dict.fromkeys([*queries, *fallback]))
    return merged[:8] or fallback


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
        f"Brand: {brand or '-'}\nStyle: designer editorial\nStyle hint: {style_name or '-'}\n"
        f"Brief form: {brief_form(topic)}\n"
        f"References attached: {len(references)}\n"
        f"Brief:\n{topic}\n"
        f"Answers:\n" + ("\n".join(answers) if answers else "- none")
    )


def _with_images(brief_text: str, references: list[str]) -> str | list[dict[str, Any]]:
    if not references:
        return brief_text + "\nNo reference images were found. Invent a designer editorial system from the topic. Place every object yourself."
    return [
        {"type": "text", "text": brief_text + "\nPick one attached designer reference by index, starting at 0. Rebuild the same structure: zones, crop rhythm, type placement, and layering. Adapt it to this topic."},
        *[{"type": "image_url", "image_url": {"url": url}} for url in references],
    ]


def _normalize_choice(raw: dict[str, Any], fmt: str, slides_count: int, topic: str, language: str = "ru", style_name: str | None = None) -> dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    slides_in = data.get("slides") if isinstance(data.get("slides"), list) else []
    slides = []
    for index in range(slides_count):
        source = slides_in[index] if index < len(slides_in) and isinstance(slides_in[index], dict) else {}
        slide = compose.stabilize_slide(compose.normalize_slide(source, index, fmt), fmt)
        slides.append(slide)
    palette = data.get("palette") if isinstance(data.get("palette"), dict) else {}
    fonts = fit(language, data.get("fonts") if isinstance(data.get("fonts"), dict) else {})
    motifs = [str(item).strip() for item in (data.get("motifs") or []) if str(item).strip()][:6]
    return {
        "title": str(data.get("title") or topic[:80]).strip()[:80],
        "direction": str(data.get("direction") or "").strip()[:240],
        "style": "pinterest",
        "palette": compose.unique_palette(
            palette,
            topic=topic,
            style=" ".join(part for part in (str(style_name or ""), str(data.get("direction") or "")) if part),
        ),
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
            written_text = str(update.get("text") or "").strip()
            if next_item.get("kind") not in {"image", "illustration"} and written_text and not orchestrate.is_meta_copy(written_text):
                next_item["text"] = written_text
            elif next_item.get("kind") not in {"image", "illustration"} and orchestrate.is_meta_copy(next_item.get("text")):
                next_item["text"] = ""
            items.append(next_item)
        groups.append({**group, "items": items})
    if orchestrate.is_meta_copy(heading):
        heading = ""
    if orchestrate.is_meta_copy(about):
        about = ""
    slide = compose.normalize_slide({**planned, "heading": heading, "about": about, "groups": groups}, index, fmt)
    if heading:
        slide["heading"] = heading
    if about:
        slide["about"] = about
    if not slide.get("heading"):
        slide["heading"] = topic[:80]
    return slide

_BRIEF_GUIDE = re.compile(r"(?i)\b(гайд|guide|how to|как сделать|tutorial|инструкц|шаг(?:и|ов)?|roadmap)\b")
_BRIEF_SOURCE = re.compile(r"(?i)\b(источник|источники|sources?|ссылк|литератур|references?)\b")
_BRIEF_CODE = re.compile(r"(?i)\b(код|code|python|javascript|typescript|rust|sql|api|функци|function)\b")
_MAX_DECK = 3


def brief_form(topic: str) -> str:
    blob = str(topic or "")
    if _BRIEF_CODE.search(blob):
        return "code"
    if _BRIEF_SOURCE.search(blob):
        return "sources"
    if _BRIEF_GUIDE.search(blob):
        return "guide"
    return "story"
_KINDS = {"arrow", "doodle", "sticker", "illustration", "detail"}
_GRID = 24
_MIN_FREE = 0.86
_MAX_OCCUPIED = 0.78
_TEXT_KINDS = {"kicker", "heading", "body", "list", "caption", "metric", "label", "cta", "quote", "code", "card", "mark"}
_POCKETS = (
    {"x": 0.04, "y": 0.04, "w": 0.16, "h": 0.13},
    {"x": 0.80, "y": 0.04, "w": 0.16, "h": 0.13},
    {"x": 0.04, "y": 0.42, "w": 0.14, "h": 0.12},
    {"x": 0.82, "y": 0.42, "w": 0.14, "h": 0.12},
    {"x": 0.04, "y": 0.82, "w": 0.16, "h": 0.12},
    {"x": 0.80, "y": 0.82, "w": 0.16, "h": 0.12},
)

_GENERIC_ILLUSTRATION = {
    "circle", "blob", "squiggle", "scribble", "doodle", "abstract", "geometric", "shape",
    "dot", "spot", "decoration", "ornament", "sparkle", "mark", "sticker", "filler",
    "random", "small", "yellow", "orange", "red", "blue", "green", "black", "white",
}
_PROMPT_WORD = re.compile(r"[A-Za-zА-Яа-яЁё]{3,}")

_FILLER_SYSTEM = """You write prompts for small Pinterest Style objects that the layout system already approved.
Return JSON only:
{
  "slides": [{
    "index": 0,
    "items": [{"kind":"sticker","prompt":""}]
  }]
}
Rules:
- Write an item only for a slot listed in the request. If the object would be random decoration, return an empty items list for that slide.
- The object must name a concrete subject from that slide heading or the topic. Circles, blobs, squiggles, and abstract marks are not allowed.
- The object must support the photo on that slide. Do not add a mascot to a text-only slide, and do not repeat a prompt already used on another slide.
- kind must be one of the allowed kinds for that slot.
- prompt is English, one isolated object on a flat plain background, and must not ask for letters or captions.
- Do not invent boxes. The layout system places the object.
- Do not add slide numbers or page counters.
"""


def plan_illustrations(
    slides: list[dict[str, Any]],
    *,
    topic: str,
    language: str,
    fmt: str,
    motifs: list[str] | None = None,
) -> list[dict[str, Any]]:
    cleaned = [strip_unfit_illustrations(slide, index=index, fmt=fmt, topic=topic) for index, slide in enumerate(slides)]
    cleaned = drop_repeat_illustrations(cleaned, fmt=fmt)
    slots = filler_slots(cleaned, fmt=fmt)
    if not slots:
        return cleaned
    planned = _from_model(cleaned, slots=slots, topic=topic, language=language, fmt=fmt, motifs=motifs or [])
    return drop_repeat_illustrations(_apply(cleaned, planned or [], slots, fmt, topic=topic), fmt=fmt)


def filler_slots(slides: list[dict[str, Any]], *, fmt: str) -> list[dict[str, Any]]:
    slots: list[dict[str, Any]] = []
    last = -2
    total = len(slides)
    for index, slide in enumerate(slides):
        current = compose.normalize_slide(slide, index, fmt)
        if _illustration_groups(current):
            continue
        slot = filler_slot(current, index=index, total=total, fmt=fmt)
        if not slot:
            continue
        if index == last + 1 and float(slot.get("free") or 0) < 0.35:
            continue
        slots.append(slot)
        last = index
        if len(slots) >= _MAX_DECK:
            break
    return slots


def filler_slot(slide: dict[str, Any], *, index: int, total: int, fmt: str) -> dict[str, Any] | None:
    current = compose.normalize_slide(slide, index, fmt)
    if _illustration_groups(current):
        return None
    if not _photo_boxes(current):
        return None
    occupied = _occupied_ratio(current)
    free = 1.0 - occupied
    if occupied >= _MAX_OCCUPIED or free < 0.22:
        return None
    pocket = _best_pocket(current)
    if not pocket:
        return None
    photos = _photo_boxes(current)
    kinds = ["sticker", "doodle", "detail"]
    if len(photos) >= 2 and _near_photo(pocket, photos):
        kinds = ["arrow", "sticker", "detail"]
    return {
        "index": index,
        "box": pocket,
        "kinds": kinds,
        "free": round(free, 3),
        "heading": str(current.get("heading") or ""),
        "photos": len(photos),
        "role": "cover" if index == 0 else "close" if index == total - 1 else "middle",
    }


def filler_fits(slide: dict[str, Any], box: dict[str, Any], *, ignore_id: str = "") -> bool:
    target = compose.box_of(box, (0.74, 0.08, 0.18, 0.12))
    if _text_overlap(slide, target, ignore_id=ignore_id):
        return False
    return _free_ratio(slide, target, ignore_id=ignore_id) >= _MIN_FREE


def illustration_prompt_ok(prompt: str, *, topic: str = "", heading: str = "", about: str = "") -> bool:
    words = [item.casefold() for item in _PROMPT_WORD.findall(str(prompt or ""))]
    concrete = [item for item in words if item not in _GENERIC_ILLUSTRATION]
    if not concrete:
        return False
    subject = [
        item.casefold()
        for item in _PROMPT_WORD.findall(f"{topic} {heading} {about}")
        if item.isascii() and item.casefold() not in _GENERIC_ILLUSTRATION
    ]
    if not subject:
        return True
    blob = " ".join(concrete)
    return any(item in blob or blob in item for item in subject if len(item) >= 3)


def strip_unfit_illustrations(slide: dict[str, Any], *, index: int, fmt: str, topic: str = "") -> dict[str, Any]:
    current = compose.normalize_slide(slide, index, fmt)
    photos = _photo_boxes(current)
    heading = str(current.get("heading") or "")
    about = str(current.get("about") or "")
    kept = []
    for group in current.get("groups") or []:
        if not _is_illustration_group(group):
            kept.append(group)
            continue
        if not photos:
            continue
        prompt = next((str(item.get("prompt") or "") for item in group.get("items") or [] if item.get("prompt")), "")
        if not illustration_prompt_ok(prompt, topic=topic, heading=heading, about=about):
            continue
        if filler_fits(current, group.get("box") or {}, ignore_id=str(group.get("id") or "")):
            kept.append(group)
    current["groups"] = kept
    return compose.normalize_slide(current, index, fmt)


def drop_repeat_illustrations(slides: list[dict[str, Any]], *, fmt: str) -> list[dict[str, Any]]:
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for index, slide in enumerate(slides):
        current = compose.normalize_slide(slide, index, fmt)
        kept = []
        for group in current.get("groups") or []:
            if not _is_illustration_group(group):
                kept.append(group)
                continue
            prompt = ""
            for item in group.get("items") or []:
                prompt = str(item.get("prompt") or "").strip().casefold()
                if prompt:
                    break
            if prompt and prompt in seen:
                continue
            if prompt:
                seen.add(prompt)
            kept.append(group)
        current["groups"] = kept
        out.append(compose.normalize_slide(current, index, fmt))
    return out


def _from_model(
    slides: list[dict[str, Any]],
    *,
    slots: list[dict[str, Any]],
    topic: str,
    language: str,
    fmt: str,
    motifs: list[str],
) -> list[dict[str, Any]] | None:
    payload = []
    by_index = {int(slot["index"]): slot for slot in slots}
    for index, slide in enumerate(slides):
        slot = by_index.get(index)
        if not slot:
            continue
        payload.append({
            "index": index,
            "heading": slide.get("heading"),
            "about": slide.get("about"),
            "role": slot.get("role"),
            "allowed_kinds": slot.get("kinds"),
            "pocket": slot.get("box"),
        })
    try:
        raw = llm.chat_json(
            system=_FILLER_SYSTEM,
            user=(
                f"Format: {fmt}\nLanguage: {language}\nTopic: {topic}\n"
                f"Motifs: {', '.join(motifs) or '-'}\n"
                f"Approved slots: {json.dumps(payload, ensure_ascii=False)}"
            ),
            temperature=0.35,
            timeout=60,
            title="illustration-plan",
            model=config.for_task("copy"),
        )
    except Exception:
        return None
    items = raw.get("slides") if isinstance(raw.get("slides"), list) else None
    return items if items is not None else None


def _apply(
    slides: list[dict[str, Any]],
    planned: list[dict[str, Any]],
    slots: list[dict[str, Any]],
    fmt: str,
    *,
    topic: str = "",
) -> list[dict[str, Any]]:
    by_plan: dict[int, dict[str, Any]] = {}
    for offset, item in enumerate(planned):
        if not isinstance(item, dict):
            continue
        try:
            index = int(item.get("index")) if item.get("index") is not None else offset
        except (TypeError, ValueError):
            index = offset
        by_plan[index] = item
    by_slot = {int(slot["index"]): slot for slot in slots}
    out = []
    for index, slide in enumerate(slides):
        current = compose.normalize_slide(slide, index, fmt)
        slot = by_slot.get(index)
        extra = by_plan.get(index) or {}
        raw_items = extra.get("items") if isinstance(extra.get("items"), list) else []
        raw = raw_items[0] if slot and raw_items and isinstance(raw_items[0], dict) else None
        if slot and raw:
            allowed = {str(kind) for kind in slot.get("kinds") or []}
            kind = str(raw.get("kind") or "illustration").strip().lower()
            prompt = str(raw.get("prompt") or "").strip()
            box = slot.get("box") if isinstance(slot.get("box"), dict) else None
            if prompt and box and filler_fits(current, box) and illustration_prompt_ok(
                prompt,
                topic=topic,
                heading=str(current.get("heading") or ""),
                about=str(current.get("about") or ""),
            ):
                if kind not in allowed:
                    kind = next(iter(allowed), "illustration")
                groups = list(current.get("groups") or [])
                groups.append({
                    "id": "illustration-1",
                    "box": box,
                    "items": [{
                        "kind": "illustration",
                        "prompt": prompt[:800],
                        "src": str(raw.get("src") or "").strip(),
                        "angle": raw.get("angle") or 0,
                        "role": kind if kind in _KINDS else "illustration",
                    }],
                })
                current["groups"] = groups
        out.append(compose.normalize_slide(current, index, fmt))
    return out


def _illustration_groups(slide: dict[str, Any]) -> list[dict[str, Any]]:
    return [group for group in slide.get("groups") or [] if _is_illustration_group(group)]


def _is_illustration_group(group: dict[str, Any]) -> bool:
    items = [item for item in group.get("items") or [] if isinstance(item, dict)]
    return bool(items) and all(item.get("kind") == "illustration" for item in items)


def _photo_boxes(slide: dict[str, Any]) -> list[dict[str, float]]:
    boxes = []
    for group in slide.get("groups") or []:
        if any(item.get("kind") == "image" for item in group.get("items") or []):
            boxes.append(compose.box_of(group.get("box"), (0.08, 0.16, 0.84, 0.68)))
    return boxes


def _best_pocket(slide: dict[str, Any]) -> dict[str, float] | None:
    best: dict[str, float] | None = None
    best_free = 0.0
    for pocket in _POCKETS:
        if not filler_fits(slide, pocket):
            continue
        free = _free_ratio(slide, pocket)
        if free > best_free:
            best = dict(pocket)
            best_free = free
    return best


def _near_photo(pocket: dict[str, float], photos: list[dict[str, float]]) -> bool:
    px = pocket["x"] + pocket["w"] / 2
    py = pocket["y"] + pocket["h"] / 2
    for photo in photos:
        if photo["x"] - 0.08 <= px <= photo["x"] + photo["w"] + 0.08 and photo["y"] - 0.08 <= py <= photo["y"] + photo["h"] + 0.08:
            return True
    return False


def _occupied_ratio(slide: dict[str, Any]) -> float:
    grid = _grid(slide)
    marked = sum(1 for row in grid for cell in row if cell)
    return marked / float(_GRID * _GRID)


def _free_ratio(slide: dict[str, Any], box: dict[str, Any], *, ignore_id: str = "") -> float:
    grid = _grid(slide, ignore_id=ignore_id)
    cells = _box_cells(box)
    if not cells:
        return 0.0
    free = sum(1 for x, y in cells if not grid[y][x])
    return free / float(len(cells))


def _text_overlap(slide: dict[str, Any], box: dict[str, Any], *, ignore_id: str = "") -> bool:
    target = set(_box_cells(box))
    for group in slide.get("groups") or []:
        if ignore_id and str(group.get("id") or "") == ignore_id:
            continue
        if not any(item.get("kind") in _TEXT_KINDS for item in group.get("items") or []):
            continue
        if target.intersection(_box_cells(compose.box_of(group.get("box"), (0.08, 0.16, 0.84, 0.68)))):
            return True
    return False


def _grid(slide: dict[str, Any], *, ignore_id: str = "") -> list[list[bool]]:
    grid = [[False] * _GRID for _ in range(_GRID)]
    for group in slide.get("groups") or []:
        if ignore_id and str(group.get("id") or "") == ignore_id:
            continue
        items = group.get("items") or []
        occupy = any(
            item.get("kind") in _TEXT_KINDS
            or item.get("kind") in {"image", "illustration"}
            or (item.get("kind") == "shape" and _box_area(group.get("box")) >= 0.03)
            for item in items
        )
        if not occupy:
            continue
        pad = 0.012 if any(item.get("kind") in _TEXT_KINDS for item in items) else 0.006
        box = compose.box_of(group.get("box"), (0.08, 0.16, 0.84, 0.68))
        padded = {
            "x": max(0.0, box["x"] - pad),
            "y": max(0.0, box["y"] - pad),
            "w": min(1.0, box["w"] + pad * 2),
            "h": min(1.0, box["h"] + pad * 2),
        }
        for x, y in _box_cells(padded):
            grid[y][x] = True
    return grid


def _box_cells(box: dict[str, Any]) -> list[tuple[int, int]]:
    data = compose.box_of(box, (0.0, 0.0, 0.16, 0.12))
    x0 = max(0, min(_GRID - 1, int(data["x"] * _GRID)))
    y0 = max(0, min(_GRID - 1, int(data["y"] * _GRID)))
    x1 = max(x0 + 1, min(_GRID, int((data["x"] + data["w"]) * _GRID + 0.999)))
    y1 = max(y0 + 1, min(_GRID, int((data["y"] + data["h"]) * _GRID + 0.999)))
    return [(x, y) for y in range(y0, y1) for x in range(x0, x1)]


def _box_area(box: object) -> float:
    data = compose.box_of(box, (0.0, 0.0, 0.1, 0.1))
    return float(data["w"]) * float(data["h"])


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
    topic: str,
    style_name: str | None,
    answers: list[str],
    fmt: str,
    references: list[str],
    search_now: bool = False,
) -> tuple[str, list[str], str]:
    hint = str(style_name or "").strip()
    found = [item for item in references if item][:12]
    if search_now:
        found = find_references(topic=topic, fmt=fmt, style_hint=hint or None, references=found)
    return hint, found, ""


def analyze(payload: dict[str, Any]) -> dict[str, Any]:
    prepared = brief.prepare(payload)
    style, references, notes = collect_style_references(
        topic=prepared.topic,
        style_name=str(prepared.payload.get("style_name") or "").strip() or None,
        answers=prepared.answers,
        fmt=prepared.fmt,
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
    style, references, _style_notes = collect_style_references(
        topic=prepared.topic,
        style_name=style_name,
        answers=prepared.answers,
        fmt=fmt,
        references=prepared.references,
        search_now=True,
    )
    design = choose_design(
        topic=prepared.topic,
        answers=prepared.answers,
        language=prepared.language,
        fmt=fmt,
        slides_count=count,
        style_name=style or style_name,
        brand=brand,
        references=references,
    )
    design = write_copy(
        design,
        topic=prepared.topic,
        answers=prepared.answers,
        language=prepared.language,
        fmt=fmt,
        brand=brand,
    )
    design["fonts"] = choose(
        language=prepared.language,
        current=design.get("fonts"),
        direction=str(design.get("direction") or "Pinterest Style"),
        topic=prepared.topic,
    )
    design["slides"] = _pad_slides(design["slides"], count, fmt, prepared.topic)
    design["slides"] = _lock_copy(design["slides"], locked, fmt)
    design["slides"] = orchestrate.run(
        design["slides"],
        fmt=fmt,
        language=prepared.language,
        topic=prepared.topic,
        locked=locked,
    )
    design["slides"] = [compose.stabilize_slide(slide, fmt) for slide in design["slides"]]
    design["slides"] = orchestrate.shape_for_brief(design["slides"], prepared.topic, fmt)
    design["slides"] = plan_illustrations(
        design["slides"],
        topic=prepared.topic,
        language=prepared.language,
        fmt=fmt,
        motifs=[],
    )
    design["slides"] = compose.add_carousel_marks(design["slides"], fmt)
    design["slides"] = fill_objects(
        design["slides"],
        topic=prepared.topic,
        fmt=fmt,
        assets=prepared.assets,
    )
    design["slides"] = compose.humanize_slides(design["slides"], fmt)
    design["slides"] = _lock_copy(design["slides"], locked, fmt)
    meta = {
        "title": design.get("title") or prepared.topic[:80],
        "language": prepared.language,
        "showNumbers": show_numbers,
        "palette": design["palette"],
        "fonts": design["fonts"],
        "layer_direction": design.get("layer_direction") or "",
        "format": fmt,
        "style": "pinterest",
        "direction": design.get("direction") or "",
        "from_reference": True,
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

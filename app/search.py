"""Are.na: простой поиск картинок и возврат публичных URL."""
from __future__ import annotations

import json
import logging
import random
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from urllib.parse import quote, urlsplit

import requests
from fastapi import HTTPException

ARENA_SEARCH_URL = "https://api.are.na/v3/search"
PINTEREST_SEARCH_URL = "https://www.pinterest.com/resource/BaseSearchResource/get/"
_PINTEREST_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json, text/javascript, */*, q=0.01",
    "X-Requested-With": "XMLHttpRequest",
    "x-pinterest-pws-handler": "www/index.js",
    "Referer": "https://www.pinterest.com/",
}
PHOTO_FILTERS: tuple[dict[str, str], ...] = (
    {"id": "black_white", "query": "black and white photography"},
    {"id": "style", "query": "style photography"},
    {"id": "aesthetic", "query": "aesthetic photo"},
    {"id": "street", "query": "street photography"},
    {"id": "editorial", "query": "editorial photography"},
    {"id": "film", "query": "35mm film photo"},
    {"id": "analog", "query": "analog photography"},
    {"id": "fashion", "query": "fashion editorial"},
    {"id": "portrait", "query": "portrait photography"},
    {"id": "architecture", "query": "architecture photography"},
    {"id": "interior", "query": "interior photography"},
    {"id": "nature", "query": "nature photography"},
    {"id": "still_life", "query": "still life photography"},
    {"id": "night", "query": "night photography"},
    {"id": "grain", "query": "film grain photo"},
    {"id": "minimal", "query": "minimal photography"},
    {"id": "brutal", "query": "raw photography"},
    {"id": "luxury", "query": "luxury still life"},
    {"id": "food", "query": "food photography"},
    {"id": "travel", "query": "travel photography"},
)
PHOTO_KINDS = tuple(item["id"] for item in PHOTO_FILTERS)
_FILTER_BY_ID = {item["id"]: item for item in PHOTO_FILTERS}
_LOG = logging.getLogger(__name__)

_GRAPHIC = re.compile(
    r"\b(?:typography|typeface|lettering|poster|flyer|infographic|screenshot|screen shot|"
    r"quote|meme|mockup|template|logo|branding|watermark|collage|book cover|album cover|"
    r"graphic design|web design|illustration|painting|drawing|render|vector|"
    r"book page|scan|scanned|document|pdf|manuscript|comments|comment thread|tweet|chat ui|"
    r"плакат|афиша|цитата|скриншот|логотип|типографика|иллюстрация|открытка|"
    r"страница книги|скан|документ|комментар)\b",
    re.I,
)
_STOP = set(
    "a an the and or of for to in on with from at by under is are as this that "
    "beautiful stunning amazing vibes aesthetic wallpaper generic concept art ai 3d "
    "background image picture images photos photo text words typography design logo "
    "poster illustration screenshot mockup render related slide topic "
    "для или на из с под как про по это и в фото картинка картинки текст надписи".split()
)


def normalize_photo_kind(value: object) -> str:
    raw = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "black_and_white": "black_white", "bw": "black_white", "monochrome": "black_white",
        "чб": "black_white", "черно_белое": "black_white", "чёрно_белое": "black_white",
        "эстетик": "aesthetic", "vibe": "aesthetic", "mood": "aesthetic",
        "стрит": "street", "стиль": "style", "fashion_photo": "fashion",
        "stilllife": "still_life", "film_grain": "grain", "35mm": "film",
    }
    kind = aliases.get(raw, raw)
    return kind if kind in PHOTO_KINDS else "aesthetic"


def filter_query(value: object = None) -> str:
    kind = normalize_photo_kind(value) if str(value or "").strip() else ""
    if not kind:
        return ""
    return _FILTER_BY_ID[kind]["query"]


def _terms(value: str) -> list[str]:
    positive = re.split(r"\b(?:no|without|avoid|excluding|без|исключая)\b", value.casefold(), maxsplit=1)[0]
    words = re.findall(r"[^\W_]+", positive)
    return list(dict.fromkeys(w for w in words if w not in _STOP and len(w) > 1 and not w.isdigit()))


def build_arena_queries(
    topic: str, *, photo_kind: str | None = None, heading: str | None = None,
    image_prompt: str | None = None, queries: list[str] | None = None, limit: int = 3,
) -> list[str]:
    """Keep concrete scene queries and always add a broader fallback term."""
    clean: list[str] = []
    kind = normalize_photo_kind(photo_kind) if photo_kind else ""
    suffix = filter_query(photo_kind)
    for raw in queries or []:
        if not isinstance(raw, str):
            continue
        terms = _terms(raw)
        if terms and kind and terms[-1] in {kind, "it"}:
            terms.pop()
        if terms:
            clean.append(" ".join(terms[:4]))
    scene = _terms(image_prompt or "") or _terms(topic) or _terms(heading or "")
    if scene and not clean:
        clean.append(" ".join(scene[:3]))
    if not clean:
        fallback = _terms(topic) or _terms(heading or "") or _terms(image_prompt or "")
        if fallback:
            clean.append(" ".join(fallback[:2]))
        elif topic.strip():
            clean.append(topic.strip()[:48])
    if not clean:
        return [suffix or "photo"]
    subject = [t for t in clean[0].split() if t != "photography"]
    if subject:
        clean.append(subject[0])
        clean.append(" ".join(subject[:2]))
    if suffix:
        clean = [f"{query} {suffix}".strip() for query in clean]
    return list(dict.fromkeys(q for q in clean if 2 <= len(q) <= 96))[:max(0, limit)]


@dataclass(frozen=True)


class _Candidate:
    url: str
    score: float


def _url(value: object) -> str:
    if isinstance(value, dict):
        value = value.get("src_2x") or value.get("src") or value.get("url")
    if not isinstance(value, str):
        return ""
    try:
        parsed = urlsplit(value.strip())
    except ValueError:
        return ""
    return value.strip() if parsed.scheme == "https" and parsed.netloc else ""


def _image_url(image: dict) -> str:
    return (
        _url(image.get("large"))
        or _url(image.get("src"))
        or _url(image.get("medium"))
        or _url(image.get("original"))
        or _url(image.get("square"))
    )


def _candidate(block: dict, position: int, query_rank: int, *, loose: bool = False, allow_ui: bool = False, allow_design: bool = False) -> _Candidate | None:
    image = block.get("image")
    if not isinstance(image, dict):
        return None
    block_type = str(block.get("type") or "Image")
    if block_type not in {"Image", ""} and not loose:
        return None
    if block.get("visibility") not in (None, "public", "orphan"):
        return None
    if block.get("state") == "failed":
        return None
    content_type = str(image.get("content_type") or "")
    if content_type and not content_type.startswith("image/"):
        return None
    title = " ".join(str(v or "") for v in (block.get("title"), image.get("filename"), image.get("alt_text")))
    graphic = _GRAPHIC.search(title.replace("_", " ").replace("-", " "))
    if graphic and not allow_design and not (allow_ui and graphic.group(0).casefold() in {"screenshot", "screen shot", "скриншот"}):
        return None
    url = _image_url(image)
    if not url:
        return None
    try:
        w, h = int(image.get("width") or 0), int(image.get("height") or 0)
    except (TypeError, ValueError):
        w, h = 0, 0
    if not loose and w and h and (min(w, h) < 200 or max(w, h) < 280):
        return None
    score = 10 / (query_rank + 2) + 6 / (position + 3)
    if min(w, h) >= 720:
        score += 1
    return _Candidate(url, score)


def _fetch_page(query: str, page: int, bearer_token: str, per_page: int) -> list[dict] | None:
    try:
        response = requests.get(
            ARENA_SEARCH_URL,
            headers={"Authorization": f"Bearer {bearer_token}"},
            params={"query": query, "type": "Image", "per": min(100, max(24, per_page)), "page": page},
            timeout=(4, 12),
        )
        response.raise_for_status()
        payload = response.json()
        blocks = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(blocks, list):
            return None
    except (requests.RequestException, TypeError, ValueError):
        return None
    return [block for block in blocks if isinstance(block, dict)]


def _collect(
    phrases: list[str],
    *,
    bearer_token: str,
    count: int,
    per_page: int,
    max_pages: int,
    max_workers: int,
    exclude_urls: set[str] | None,
    loose: bool,
    allow_ui: bool,
    allow_design: bool = False,
    page: int = 1,
) -> tuple[list[str], bool]:
    if not phrases:
        return [], False
    start = max(1, int(page or 1))
    tasks = [(query_rank, query, start + offset) for query_rank, query in enumerate(phrases) for offset in range(max_pages)]
    failed_all = True
    pool_by_url: dict[str, _Candidate] = {}
    with ThreadPoolExecutor(max_workers=max(1, min(max_workers, 8))) as pool:
        pages = list(pool.map(lambda task: _fetch_page(task[1], task[2], bearer_token, per_page), tasks))
    for (query_rank, _query, _page), blocks in zip(tasks, pages):
        if blocks is None:
            continue
        failed_all = False
        for position, block in enumerate(blocks):
            candidate = _candidate(block, position, query_rank, loose=loose, allow_ui=allow_ui, allow_design=allow_design)
            if not candidate:
                continue
            if exclude_urls and candidate.url in exclude_urls:
                continue
            previous = pool_by_url.get(candidate.url)
            if previous is None or candidate.score > previous.score:
                pool_by_url[candidate.url] = candidate
    ranked = sorted(pool_by_url.values(), key=lambda item: item.score, reverse=True)
    return [item.url for item in ranked[:count]], failed_all


def search_arena_for_images(
    topic: str, count: int = 1, *, bearer_token: str, queries: list[str] | None = None,
    photo_kind: str | None = None, heading: str | None = None, image_prompt: str | None = None,
    per_page: int = 24, max_pages_per_query: int = 2, max_workers: int = 8,
    debug: bool = False, exclude_urls: set[str] | None = None,
    reference_images: list[str] | None = None,
    allow_ui: bool = False,
) -> list[str]:
    del reference_images
    if count <= 0:
        return []
    phrases = build_arena_queries(
        topic, queries=queries, photo_kind=photo_kind, heading=heading, image_prompt=image_prompt,
        limit=6,
    )
    pages = min(max(max_pages_per_query, 1), 3)
    urls, failed_all = _collect(
        phrases,
        bearer_token=bearer_token,
        count=count,
        per_page=per_page,
        max_pages=pages,
        max_workers=max_workers,
        exclude_urls=exclude_urls,
        loose=False,
        allow_ui=allow_ui,
    )
    fallbacks = []
    subject = _terms(image_prompt or "") or _terms(topic) or _terms(heading or "")
    suffix = filter_query(photo_kind)
    if subject:
        fallbacks.append(f"{subject[0]} {suffix}".strip())
    if suffix:
        fallbacks.append(suffix)
    fallbacks.extend(["photo", "*"])
    for query in fallbacks:
        if len(urls) >= count:
            break
        extra, extra_failed = _collect(
            [query],
            bearer_token=bearer_token,
            count=count,
            per_page=max(per_page, 48),
            max_pages=1,
            max_workers=max_workers,
            exclude_urls={*(exclude_urls or set()), *urls},
            loose=True,
            allow_ui=allow_ui,
        )
        failed_all = failed_all and extra_failed
        for url in extra:
            if url not in urls:
                urls.append(url)
            if len(urls) >= count:
                break
    if not urls and failed_all:
        raise HTTPException(status_code=502, detail="Are.na не вернула результаты поиска.")
    if debug:
        _LOG.info("Are.na: selected=%d", len(urls))
    return urls[:count]


def topic_subject(topic: str) -> str:
    terms = _terms(topic)
    return " ".join(terms[:4]) or (topic.strip()[:48] if topic.strip() else "design")


def build_design_queries(topic: str, fmt: str, style_hint: str | None = None) -> list[str]:
    subject = topic_subject(topic)
    hint = str(style_hint or "").strip()
    kind = "presentation slides" if fmt == "presentation" else "instagram carousel"
    queries = [
        f"pinterest designer {kind} {subject} layout",
        f"pinterest graphic design {subject} magazine spread",
        f"pinterest {subject} poster layout",
        f"pinterest typographic {subject} {kind}",
        f"pinterest {kind} split layout {subject}",
        f"pinterest {kind} stylistic design {subject}",
        f"pinterest {kind} minimalism layout {subject}",
    ]
    if hint:
        queries.insert(0, f"pinterest {hint} {kind} {subject}")
        queries.insert(1, f"pinterest graphic design {hint} {fmt} layout")
    return list(dict.fromkeys(query.strip()[:96] for query in queries if query.strip()))[:8]


def build_illustration_queries(topic: str, *, heading: str | None = None, prompt: str | None = None) -> list[str]:
    subject = _terms(prompt or "") or _terms(heading or "") or _terms(topic)
    if not subject:
        return []
    core = " ".join(subject[:3])
    queries = [
        f"{core} illustration",
        f"{core} drawing",
        f"{core} sticker",
        f"{subject[0]} object illustration",
    ]
    return list(dict.fromkeys(query.strip()[:96] for query in queries if query.strip()))[:4]


def search_arena_for_illustrations(
    topic: str,
    count: int = 1,
    *,
    bearer_token: str,
    heading: str | None = None,
    prompt: str | None = None,
    exclude_urls: set[str] | None = None,
) -> list[str]:
    if count <= 0:
        return []
    phrases = build_illustration_queries(topic, heading=heading, prompt=prompt)
    if not phrases:
        return []
    urls, _failed = _collect(
        phrases,
        bearer_token=bearer_token,
        count=count,
        per_page=24,
        max_pages=2,
        max_workers=4,
        exclude_urls=exclude_urls,
        loose=True,
        allow_ui=False,
        allow_design=True,
    )
    return urls[:count]


def _pinterest_image(pin: dict) -> str:
    images = pin.get("images") if isinstance(pin.get("images"), dict) else {}
    for key in ("orig", "736x", "564x", "474x"):
        item = images.get(key)
        url = _url(item.get("url") if isinstance(item, dict) else item)
        if url:
            return url
    return ""


def _fetch_pinterest_query(query: str) -> list[str]:
    phrase = query.strip()
    if not phrase:
        return []
    try:
        response = requests.get(
            PINTEREST_SEARCH_URL,
            headers=_PINTEREST_HEADERS,
            params={
                "source_url": f"/search/pins/?q={quote(phrase)}",
                "data": json.dumps(
                    {"options": {"query": phrase, "scope": "pins", "page_size": 25}, "context": {}},
                    separators=(",", ":"),
                ),
                "_": int(time.time() * 1000),
            },
            timeout=(4, 12),
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, TypeError, ValueError):
        return []
    data = ((payload.get("resource_response") or {}) if isinstance(payload, dict) else {}).get("data")
    results = data.get("results") if isinstance(data, dict) else data
    if not isinstance(results, list):
        return []
    urls: list[str] = []
    for pin in results:
        if not isinstance(pin, dict) or str(pin.get("type") or "pin") not in {"pin", ""}:
            continue
        url = _pinterest_image(pin)
        if url and url not in urls:
            urls.append(url)
    return urls


def search_pinterest_references(queries: list[str], count: int) -> list[str]:
    phrases = [query.strip() for query in queries if isinstance(query, str) and query.strip()]
    if not phrases or count <= 0:
        return []
    pool: list[str] = []
    with ThreadPoolExecutor(max_workers=min(4, len(phrases[:6]))) as workers:
        pages = list(workers.map(_fetch_pinterest_query, phrases[:6]))
    for urls in pages:
        for url in urls:
            if url not in pool:
                pool.append(url)
    random.shuffle(pool)
    return pool[:count]


def search_style_references(
    queries: list[str],
    count: int,
    *,
    bearer_token: str,
    page: int | None = None,
) -> list[str]:
    phrases = [query.strip() for query in queries if isinstance(query, str) and query.strip()]
    if not phrases or count <= 0:
        return []
    start = max(1, int(page or random.randint(1, 3)))
    pool_size = max(count * 3, count)
    urls, _failed = _collect(
        phrases[:8],
        bearer_token=bearer_token,
        count=pool_size,
        per_page=24,
        max_pages=2,
        max_workers=6,
        exclude_urls=None,
        loose=True,
        allow_ui=False,
        allow_design=True,
        page=start,
    )
    if not urls and start != 1:
        urls, _failed = _collect(
            phrases[:8],
            bearer_token=bearer_token,
            count=pool_size,
            per_page=24,
            max_pages=1,
            max_workers=6,
            exclude_urls=None,
            loose=True,
            allow_ui=False,
            allow_design=True,
            page=1,
        )
    pool = list(urls[:pool_size])
    random.shuffle(pool)
    return pool[:count]

"""Поиск кадров Are.na строго по теме и типу фото."""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor

import requests
from requests.adapters import HTTPAdapter

ARENA_SEARCH_URL = "https://api.are.na/v3/search"

PHOTO_KINDS = (
    "people",
    "animals",
    "style",
    "abstract",
    "it",
    "aesthetic",
)

# Короткие английские якоря: Are.na ищет по ним заметно точнее, чем по длинным промптам.
PHOTO_KIND_CUES: dict[str, list[str]] = {
    "people": [
        "portrait person",
        "people candid",
        "human figure photo",
        "face natural light",
    ],
    "animals": [
        "animal wildlife",
        "pet portrait",
        "bird closeup",
        "mammal nature",
    ],
    "style": [
        "fashion editorial",
        "outfit street style",
        "clothing detail",
        "runway look",
    ],
    "abstract": [
        "abstract texture",
        "geometry form",
        "color field",
        "minimal shape",
    ],
    "it": [
        "laptop desk",
        "code screen",
        "technology workspace",
        "circuit hardware",
    ],
    "aesthetic": [
        "aesthetic still life",
        "moody light",
        "film photo atmosphere",
        "soft interior",
    ],
}

# Слова-мусор: если query сам по себе такой — результат почти всегда «бред».
_NOISE = re.compile(
    r"\b(beautiful|stunning|amazing|epic|vibes?|concept|illustration|"
    r"3d|render|ai art|wallpaper|background only)\b",
    re.I,
)
_TOKEN = re.compile(r"[a-z0-9]+", re.I)


def normalize_photo_kind(value: object) -> str:
    raw = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "person": "people",
        "human": "people",
        "humans": "people",
        "portrait": "people",
        "animal": "animals",
        "wildlife": "animals",
        "pet": "animals",
        "fashion": "style",
        "outfit": "style",
        "abstraction": "abstract",
        "texture": "abstract",
        "tech": "it",
        "technology": "it",
        "coding": "it",
        "software": "it",
        "vibe": "aesthetic",
        "mood": "aesthetic",
        "lifestyle": "aesthetic",
    }
    kind = aliases.get(raw, raw)
    return kind if kind in PHOTO_KINDS else "aesthetic"


def _topic_tokens(topic: str, limit: int = 6) -> list[str]:
    stop = {
        "the",
        "a",
        "an",
        "and",
        "or",
        "of",
        "for",
        "to",
        "in",
        "on",
        "with",
        "from",
        "photo",
        "image",
        "picture",
        "editorial",
        "natural",
        "light",
        "no",
        "text",
        "кадр",
        "фото",
    }
    out: list[str] = []
    seen: set[str] = set()
    for token in _TOKEN.findall(topic or ""):
        low = token.lower()
        if len(low) < 3 or low in stop or low in seen:
            continue
        seen.add(low)
        out.append(low)
        if len(out) >= limit:
            break
    return out


def build_arena_queries(
    topic: str,
    *,
    photo_kind: str | None = None,
    heading: str | None = None,
    image_prompt: str | None = None,
    limit: int = 4,
) -> list[str]:
    """Строгие короткие запросы: тема + тип кадра. Без AI-слопа."""
    kind = normalize_photo_kind(photo_kind)
    cues = PHOTO_KIND_CUES[kind]
    seeds = _topic_tokens(" ".join(part for part in (topic, heading, image_prompt) if part))
    topic_core = " ".join(seeds[:4]).strip() or (topic or "").strip()[:48] or kind

    queries: list[str] = []
    for cue in cues:
        q = _NOISE.sub(" ", f"{topic_core} {cue}").strip()
        q = re.sub(r"\s+", " ", q)
        if len(q) >= 4 and q not in queries:
            queries.append(q)
        if len(queries) >= limit:
            break

    if not queries:
        queries = [f"{kind} photo"]
    return queries[:limit]


def _build_session(bearer_token: str, pool_size: int) -> requests.Session:
    session = requests.Session()
    session.headers.update({"Authorization": f"Bearer {bearer_token}"})
    adapter = HTTPAdapter(pool_connections=pool_size, pool_maxsize=pool_size)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


def search_arena_for_images(
    topic: str,
    count: int = 1,
    *,
    bearer_token: str,
    queries: list[str] | None = None,
    photo_kind: str | None = None,
    heading: str | None = None,
    image_prompt: str | None = None,
    per_page: int = 24,
    max_pages_per_query: int = 1,
    max_workers: int = 8,
    debug: bool = False,
) -> list[str]:
    if count <= 0:
        return []

    q_list = [q.strip() for q in (queries or []) if isinstance(q, str) and q.strip()]
    if not q_list:
        q_list = build_arena_queries(
            topic or image_prompt or heading or "editorial",
            photo_kind=photo_kind,
            heading=heading,
            image_prompt=image_prompt,
        )
    # Чистим слоп, если модель всё же прислала длинный prompt как query.
    cleaned: list[str] = []
    for raw in q_list:
        q = _NOISE.sub(" ", raw)
        q = re.sub(r"\s+", " ", q).strip()
        if len(q) > 72:
            q = " ".join(_topic_tokens(q, limit=5))
        if len(q) >= 3 and q not in cleaned:
            cleaned.append(q)
    q_list = cleaned or build_arena_queries(topic or "photo", photo_kind=photo_kind)

    tasks = [(q, p) for q in q_list for p in range(1, max_pages_per_query + 1)]

    with _build_session(bearer_token, pool_size=max_workers) as session:

        def fetch_page(q: str, page: int) -> list[str]:
            try:
                resp = session.get(
                    ARENA_SEARCH_URL,
                    params={"query": q, "type": "Image", "per": per_page, "page": page},
                    timeout=20,
                )
                resp.raise_for_status()
                data = resp.json()
            except Exception:
                return []

            urls: list[str] = []
            for block in data.get("data", []):
                if block.get("type") != "Image":
                    continue
                image = block.get("image") if isinstance(block.get("image"), dict) else {}
                for key in ("large", "display", "src", "original", "thumb"):
                    candidate = image.get(key)
                    if isinstance(candidate, dict):
                        candidate = candidate.get("url") or candidate.get("src")
                    if isinstance(candidate, str) and candidate.strip().startswith(("http://", "https://")):
                        urls.append(candidate.strip())
                        break
            return urls

        urls: list[str] = []
        seen: set[str] = set()

        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = [pool.submit(fetch_page, q, p) for q, p in tasks]

            for fut in futures:
                if len(urls) >= count:
                    for f in futures:
                        f.cancel()
                    break
                for url in fut.result():
                    if not isinstance(url, str) or url in seen:
                        continue
                    seen.add(url)
                    urls.append(url)
                    if len(urls) >= count:
                        break

    return urls

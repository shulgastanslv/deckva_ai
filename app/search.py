import asyncio
from typing import Any, Dict, List

import requests

ARENA_SEARCH_URL = "https://api.are.na/v3/search"


def search_arena_images(
    query: str,
    bearer_token: str,
    per_page: int = 100,
    page: int = 1,
    *,
    debug: bool = False,
) -> Dict[str, Any]:
    
    headers = {
        "Authorization": f"Bearer {bearer_token}",
        "Content-Type": "application/json",
    }
    params = {
        "query": query,
        "type": "Image",
        "per": per_page,
        "page": page,
    }
    response = requests.get(
        ARENA_SEARCH_URL, headers=headers, params=params, timeout=30
    )
    if debug:
        print("URL:", response.url)
        print("Status:", response.status_code)
        print("Body:", response.text[:500])
    response.raise_for_status()
    return response.json()


def extract_image_urls(raw_response: Dict[str, Any]) -> List[str]:
    """Достаёт прямые URL картинок из ответа v3 (src → srcset)."""
    urls: List[str] = []
    for block in raw_response.get("data", []):
        if block.get("type") != "Image":
            continue

        image = block.get("image") or {}
        url = image.get("src")

        if not url and image.get("srcset"):
            candidates = [
                part.strip().split(" ")[0]
                for part in image["srcset"].split(",")
                if part.strip()
            ]
            url = candidates[-1] if candidates else None

        if url:
            urls.append(url)
    return urls


async def search_arena_for_images(
    topic: str,
    count: int,
    *,
    bearer_token: str,
    per_page: int = 100,
    max_pages_per_query: int = 5,
    debug: bool = False,
) -> List[str]:
    """
    Ищет картинки в Are.na по теме и возвращает до `count` URL.
    Сначала пробует всю фразу, потом — каждое слово отдельно.
    """
    topic = (topic or "").strip()
    if not topic or count <= 0:
        return []

    queries: List[str] = [topic]
    seen_q = {topic.lower()}
    for kw in topic.split():
        low = kw.lower()
        if low not in seen_q and len(kw) >= 2:
            queries.append(kw)
            seen_q.add(low)

    urls: List[str] = []
    seen_urls: set[str] = set()

    for q in queries:
        if len(urls) >= count:
            break

        for page in range(1, max_pages_per_query + 1):
            try:
                raw = await asyncio.to_thread(
                    search_arena_images,
                    q,
                    bearer_token,
                    per_page,
                    page,
                    debug=debug,
                )
            except Exception:
                # один кривой запрос не должен валить генерацию
                break

            page_urls = extract_image_urls(raw)
            if not page_urls:
                break

            for u in page_urls:
                if u in seen_urls:
                    continue
                seen_urls.add(u)
                urls.append(u)
                if len(urls) >= count:
                    break

            if not (raw.get("meta") or {}).get("has_more_pages"):
                break

    return urls[:count]
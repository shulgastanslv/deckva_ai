import requests

ARENA_SEARCH_URL = "https://api.are.na/v3/search"


def search_arena_for_images(
    topic: str,
    count: int = 1,
    *,
    bearer_token: str,
    queries: list[str] | None = None,
    per_page: int = 30,
    max_pages_per_query: int = 1,
    debug: bool = False,
) -> list[str]:
    """
    Простой поиск картинок в Are.na.
    Пробует queries (или topic), возвращает первые count URL.
    """
    if not topic or count <= 0:
        return []

    headers = {"Authorization": f"Bearer {bearer_token}"}
    q_list = queries or [topic]

    urls: list[str] = []
    seen: set[str] = set()

    for q in q_list:
        if len(urls) >= count:
            break

        try:
            resp = requests.get(
                ARENA_SEARCH_URL,
                headers=headers,
                params={"query": q, "type": "Image", "per": per_page, "page": 1},
                timeout=15,
            )
            if debug:
                print("URL:", resp.url)
                print("Status:", resp.status_code)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            if debug:
                print("search error:", e)
            continue

        for block in data.get("data", []):
            if block.get("type") != "Image":
                continue
            image = block.get("image") or {}
            url = image.get("src")
            if not url:
                continue
            if url in seen:
                continue
            seen.add(url)
            urls.append(url)
            if len(urls) >= count:
                break

    return urls
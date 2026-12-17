import requests
from concurrent.futures import ThreadPoolExecutor
from requests.adapters import HTTPAdapter
import journal

ARENA_SEARCH_URL = "https://api.are.na/v3/search"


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
    per_page: int = 30,
    max_pages_per_query: int = 1,
    max_workers: int = 8,
    debug: bool = False,
) -> list[str]:
    if not topic or count <= 0:
        return []

    q_list = queries or [topic]
    tasks = [(q, p) for q in q_list for p in range(1, max_pages_per_query + 1)]

    with _build_session(bearer_token, pool_size=max_workers) as session:

        def fetch_page(q: str, page: int) -> list[str]:
            try:
                resp = session.get(
                    ARENA_SEARCH_URL,
                    params={"query": q, "type": "Image", "per": per_page, "page": page},
                )
                if debug:
                    print("URL:", resp.url, "Status:", resp.status_code)
                resp.raise_for_status()
                data = resp.json()
            except Exception as e:
                journal.warning(
                    "arena_page_failed",
                    stage="search.arena",
                    query=q,
                    page=page,
                    cause=f"{type(e).__name__}: {e}",
                )
                if debug:
                    print(f"search error q={q!r} page={page}: {e}")
                return []

            urls = []
            for block in data.get("data", []):
                if block.get("type") != "Image":
                    continue
                url = (block.get("image") or {}).get("src")
                if url:
                    urls.append(url)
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
                    if url in seen:
                        continue
                    seen.add(url)
                    urls.append(url)
                    if len(urls) >= count:
                        break

    return urls
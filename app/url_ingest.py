"""Fetch a public article URL and turn it into an editable carousel outline."""

from __future__ import annotations

import html
import re
from typing import Any
from urllib.parse import urlparse

import httpx

from app.catalog import resolve_model_id
from app.llm import chat_json

MAX_HTML_BYTES = 1_500_000
MAX_TEXT_CHARS = 12_000
FETCH_TIMEOUT = 25.0
USER_AGENT = (
    "Mozilla/5.0 (compatible; DeckvaBot/1.0; +https://deckva.com; article-outline)"
)

OUTLINE_SYSTEM = """You turn an article into a swipeable social carousel outline.
Return ONLY valid JSON (no markdown):
{
  "topic": "short carousel topic (max 120 chars)",
  "title": "working title",
  "summary": "1-2 sentence summary",
  "slides": [
    { "role": "cover|point|cta", "heading": "slide headline", "body": "1-2 sentences" }
  ],
  "caption": "feed caption draft",
  "hashtags": ["tag1", "tag2"],
  "cta": "one clear call to action"
}

Rules:
- Language = language of the article (or requested language).
- Exactly the requested slide count.
- First slide role=cover (hook). Last slide role=cta.
- Middle slides: one concrete idea each from the article — no fluff.
- headings are punchy; body is specific (numbers, names, steps from the text).
- hashtags: 3–8 items without # prefix.
- Do not invent facts that are not in the article."""


def _looks_like_url(value: str) -> bool:
    try:
        parsed = urlparse(value.strip())
    except Exception:
        return False
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _strip_tags(raw: str) -> str:
    text = re.sub(r"(?is)<(script|style|noscript|svg|iframe)[^>]*>.*?</\1>", " ", raw)
    text = re.sub(r"(?is)<!--.*?-->", " ", text)
    text = re.sub(r"(?is)<br\s*/?>", "\n", text)
    text = re.sub(r"(?is)</p>", "\n\n", text)
    text = re.sub(r"(?is)</h[1-6]>", "\n\n", text)
    text = re.sub(r"(?is)<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def _title_from_html(raw: str) -> str:
    match = re.search(r"(?is)<title[^>]*>(.*?)</title>", raw)
    if match:
        return html.unescape(re.sub(r"\s+", " ", match.group(1))).strip()[:200]
    match = re.search(r'(?is)<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)', raw)
    if match:
        return html.unescape(match.group(1)).strip()[:200]
    return ""


async def fetch_article_text(url: str) -> dict[str, str]:
    cleaned = (url or "").strip()
    if not _looks_like_url(cleaned):
        raise RuntimeError("Нужна публичная ссылка http(s)")

    async with httpx.AsyncClient(
        follow_redirects=True,
        timeout=FETCH_TIMEOUT,
        headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
    ) as client:
        response = await client.get(cleaned)
        response.raise_for_status()
        final_url = str(response.url)
        content_type = (response.headers.get("content-type") or "").lower()
        if "html" not in content_type and "text" not in content_type and content_type:
            raise RuntimeError("Ссылка не похожа на статью (нужен HTML)")
        raw = response.content[:MAX_HTML_BYTES].decode(response.encoding or "utf-8", errors="ignore")

    title = _title_from_html(raw)
    text = _strip_tags(raw)
    if len(text) < 80:
        raise RuntimeError("Не удалось вытащить текст со страницы")
    return {
        "url": final_url,
        "title": title or cleaned,
        "text": text[:MAX_TEXT_CHARS],
    }


def _normalize_outline(raw: dict[str, Any], *, slides_count: int, fallback_topic: str) -> dict[str, Any]:
    slides_raw = raw.get("slides") if isinstance(raw.get("slides"), list) else []
    slides: list[dict[str, str]] = []
    for i in range(slides_count):
        item = slides_raw[i] if i < len(slides_raw) and isinstance(slides_raw[i], dict) else {}
        if i == 0:
            role = "cover"
        elif i == slides_count - 1:
            role = "cta"
        else:
            role = str(item.get("role") or "point")
            if role not in {"cover", "point", "cta"}:
                role = "point"
        heading = str(item.get("heading") or item.get("title") or "").strip()
        body = str(item.get("body") or item.get("text") or "").strip()
        if not heading:
            heading = f"Slide {i + 1}"
        slides.append({"role": role, "heading": heading[:160], "body": body[:500]})

    hashtags_raw = raw.get("hashtags") if isinstance(raw.get("hashtags"), list) else []
    hashtags: list[str] = []
    for tag in hashtags_raw:
        if not isinstance(tag, str):
            continue
        cleaned = tag.strip().lstrip("#").replace(" ", "")
        if cleaned and cleaned not in hashtags:
            hashtags.append(cleaned[:40])
        if len(hashtags) >= 10:
            break

    topic = str(raw.get("topic") or fallback_topic).strip()[:200] or fallback_topic[:200]
    return {
        "topic": topic,
        "title": str(raw.get("title") or topic).strip()[:160] or topic,
        "summary": str(raw.get("summary") or "").strip()[:500],
        "slides": slides,
        "caption": str(raw.get("caption") or "").strip()[:2200],
        "hashtags": hashtags,
        "cta": str(raw.get("cta") or "").strip()[:240],
        "seedText": outline_to_seed(
            {
                "title": str(raw.get("title") or topic).strip(),
                "summary": str(raw.get("summary") or "").strip(),
                "slides": slides,
            }
        ),
    }


def outline_to_seed(outline: dict[str, Any]) -> str:
    lines: list[str] = []
    title = str(outline.get("title") or "").strip()
    summary = str(outline.get("summary") or "").strip()
    if title:
        lines.append(f"Title: {title}")
    if summary:
        lines.append(f"Summary: {summary}")
    slides = outline.get("slides") if isinstance(outline.get("slides"), list) else []
    for i, slide in enumerate(slides, start=1):
        if not isinstance(slide, dict):
            continue
        heading = str(slide.get("heading") or "").strip()
        body = str(slide.get("body") or "").strip()
        role = str(slide.get("role") or "point").strip()
        chunk = f"{i}. [{role}] {heading}"
        if body:
            chunk += f" — {body}"
        lines.append(chunk)
    return "\n".join(lines)[:8000]


async def build_outline_from_url(
    *,
    url: str,
    language: str,
    slides_count: int,
    model_id: str | None = None,
) -> dict[str, Any]:
    article = await fetch_article_text(url)
    n = max(1, min(20, int(slides_count)))
    mid = resolve_model_id(model_id)
    user = (
        f"Language: {language}\n"
        f"Slide count: exactly {n}\n"
        f"Source URL: {article['url']}\n"
        f"Page title: {article['title']}\n\n"
        f"Article text:\n{article['text']}"
    )
    try:
        raw = await chat_json(
            system=OUTLINE_SYSTEM,
            user=user,
            model_id=mid,
            temperature=0.4,
            max_tokens=3500,
        )
    except Exception as exc:
        raise RuntimeError(f"Не удалось собрать план статьи: {exc}") from exc

    outline = _normalize_outline(raw, slides_count=n, fallback_topic=article["title"])
    outline["sourceUrl"] = article["url"]
    outline["sourceTitle"] = article["title"]
    outline["modelId"] = mid
    return outline

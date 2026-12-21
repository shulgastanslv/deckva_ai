"""Fetch official tool logos as transparent SVG for carousel slides."""
from __future__ import annotations

import base64
import ipaddress
import logging
import re
import socket
from html.parser import HTMLParser
from io import BytesIO
from urllib.parse import quote, urljoin, urlsplit

import requests

_LOG = logging.getLogger(__name__)
_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
_MAX_BYTES = 1_500_000
_TIMEOUT = (3, 8)
_ICON_REL = re.compile(r"apple-touch-icon|icon|shortcut|mask-icon", re.I)
_FAKE_HOSTS = {
    "example.com", "example.org", "example.net", "localhost", "127.0.0.1",
}
_SLUG_ALIASES = {
    "developer.mozilla.org": ("mdnwebdocs", "mozilla"),
    "mozilla.org": ("mozilla", "mdnwebdocs"),
    "nodejs.org": ("nodedotjs", "nodejs"),
    "react.dev": ("react",),
    "vuejs.org": ("vuedotjs", "vue"),
    "nextjs.org": ("nextdotjs",),
    "nuxt.com": ("nuxt", "nuxtdotjs"),
    "tailwindcss.com": ("tailwindcss",),
    "stackoverflow.com": ("stackoverflow",),
    "npmjs.com": ("npm",),
    "pypi.org": ("pypi",),
    "docker.com": ("docker",),
    "kubernetes.io": ("kubernetes",),
    "gitlab.com": ("gitlab",),
    "bitbucket.org": ("bitbucket",),
    "figma.com": ("figma",),
    "github.com": ("github",),
    "gitlab.io": ("gitlab",),
    "visualstudio.com": ("visualstudio",),
    "code.visualstudio.com": ("visualstudiocode",),
    "cursor.com": ("cursor",),
    "openai.com": ("openai",),
    "anthropic.com": ("anthropic",),
    "vercel.com": ("vercel",),
    "netlify.com": ("netlify",),
    "cloudflare.com": ("cloudflare",),
    "aws.amazon.com": ("amazonaws",),
    "rust-lang.org": ("rust",),
    "go.dev": ("go",),
    "python.org": ("python",),
    "typescriptlang.org": ("typescript",),
    "javascript.com": ("javascript",),
}
_UNSAFE_SVG = re.compile(r"<script|on\w+\s*=|javascript:|foreignObject", re.I)
_BG_RECT = re.compile(
    r"<rect\b[^>]*(?:width|height)\s*=\s*['\"]?(?:100%|\d{2,4})[^>]*/?>",
    re.I,
)


class _IconParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[tuple[int, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        data = {key.lower(): (value or "") for key, value in attrs}
        href = ""
        score = 0
        if tag == "link" and _ICON_REL.search(data.get("rel", "")):
            href = data.get("href", "").strip()
            score = 180
        elif tag in {"img", "source"}:
            href = (data.get("src") or data.get("srcset") or "").split()[0].strip()
            score = 90
        if not href:
            return
        kind = f"{data.get('type', '')} {href}".lower()
        if ".svg" not in kind and "svg" not in kind:
            return
        if "logo" in href.lower() or "mark" in href.lower() or "icon" in href.lower():
            score += 80
        self.hrefs.append((score, href))


def _public_https(url: str) -> bool:
    parsed = urlsplit(url)
    host = (parsed.hostname or "").strip(".").lower()
    if parsed.scheme != "https" or not host or "." not in host:
        return False
    if host in _FAKE_HOSTS or host.endswith(".example") or host.endswith(".invalid"):
        return False
    try:
        infos = socket.getaddrinfo(host, 443)
    except OSError:
        return False
    for info in infos:
        try:
            ip = ipaddress.ip_address(info[4][0])
        except ValueError:
            return False
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False
    return True


def _download(url: str) -> bytes | None:
    if not _public_https(url):
        return None
    try:
        response = requests.get(
            url,
            timeout=_TIMEOUT,
            allow_redirects=True,
            stream=True,
            headers={"User-Agent": _UA, "Accept": "image/svg+xml,image/*,text/html;q=0.8"},
        )
    except requests.RequestException:
        return None
    try:
        if response.status_code >= 400:
            return None
        final = str(response.url or url)
        if not _public_https(final):
            return None
        buf = BytesIO()
        for chunk in response.iter_content(65536):
            buf.write(chunk)
            if buf.tell() > _MAX_BYTES:
                return None
        return buf.getvalue()
    finally:
        response.close()


def _svg_text(payload: bytes) -> str | None:
    text = payload.decode("utf-8", errors="ignore").strip()
    start = text.lower().find("<svg")
    end = text.lower().rfind("</svg>")
    if start < 0 or end < 0:
        return None
    svg = text[start:end + 6]
    if _UNSAFE_SVG.search(svg):
        return None
    svg = _BG_RECT.sub("", svg, count=1)
    if "xmlns=" not in svg:
        svg = svg.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    return svg


def _recolor_monochrome(svg: str, color: str | None) -> str:
    fills = {
        item.lower()
        for item in re.findall(r"""fill\s*=\s*['"]([^'"]+)['"]""", svg)
        if item.lower() not in {"none", "transparent"}
    }
    if len(fills) > 1:
        return svg
    ink = f"#{_hex_color(color)}"
    if fills:
        return re.sub(r"""fill\s*=\s*['"](?!none|transparent)[^'"]+['"]""", f'fill="{ink}"', svg)
    return svg.replace("<svg", f'<svg fill="{ink}"', 1)


def _as_svg_data_url(payload: bytes, color: str | None = None) -> str | None:
    svg = _svg_text(payload)
    if not svg:
        return None
    svg = _recolor_monochrome(svg, color)
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def _page_svg_urls(page_url: str, html: bytes) -> list[str]:
    parser = _IconParser()
    try:
        parser.feed(html.decode("utf-8", errors="ignore"))
    except Exception:  # noqa: BLE001
        return []
    ranked = sorted(parser.hrefs, key=lambda item: item[0], reverse=True)
    urls: list[str] = []
    for _, href in ranked:
        absolute = urljoin(page_url, href)
        if absolute.startswith("http://"):
            absolute = "https://" + absolute[len("http://"):]
        if absolute not in urls:
            urls.append(absolute)
    return urls


def _slugs(host: str) -> list[str]:
    clean = host.removeprefix("www.")
    if clean in _SLUG_ALIASES:
        return list(_SLUG_ALIASES[clean])
    parts = [part for part in clean.split(".") if part and part not in {"www", "www2"}]
    slugs: list[str] = []
    if len(parts) >= 2:
        slugs.append(parts[-2])
    if parts:
        slugs.append(parts[0])
    return list(dict.fromkeys(slug.replace("-", "") for slug in slugs if slug))


def _hex_color(value: str | None) -> str:
    raw = str(value or "").strip().lstrip("#")
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    if len(raw) == 6 and all(ch in "0123456789abcdefABCDEF" for ch in raw):
        return raw.upper()
    return "F3F6F8"


def _library_svg_urls(host: str, color: str | None) -> list[str]:
    ink = _hex_color(color)
    urls: list[str] = []
    for slug in _slugs(host):
        urls.extend((
            f"https://cdn.jsdelivr.net/gh/gilbarbara/logos@main/logos/{quote(slug)}-icon.svg",
            f"https://cdn.jsdelivr.net/gh/gilbarbara/logos@main/logos/{quote(slug)}.svg",
            f"https://cdn.simpleicons.org/{quote(slug)}/{ink}",
        ))
    return urls


def fetch_logo(page_url: str, *, color: str | None = None) -> str | None:
    """Return an SVG data URL for the tool mark, or None if nothing usable was found."""
    raw = str(page_url or "").strip()
    if not raw:
        return None
    if not re.match(r"^https?://", raw, re.I):
        raw = "https://" + raw.lstrip("/")
    parsed = urlsplit(raw)
    host = (parsed.hostname or "").strip(".").lower()
    page = f"https://{host}{parsed.path or ''}".rstrip("/") or f"https://{host}"
    if not host or not _public_https(f"https://{host}/"):
        return None

    candidates: list[str] = []
    html = _download(page if parsed.path else f"https://{host}/")
    looks_html = bool(html) and (
        html.lstrip()[:1] in {b"<", b"\xef"} or b"<html" in html[:800].lower() or b"<link" in html[:2000].lower()
    )
    if looks_html:
        candidates.extend(_page_svg_urls(page if parsed.path else f"https://{host}/", html))
    candidates.extend((
        f"https://{host}/logo.svg",
        *_library_svg_urls(host, color),
        f"https://{host}/favicon.svg",
        f"https://{host}/icon.svg",
    ))

    seen: set[str] = set()
    for url in candidates:
        if url in seen:
            continue
        seen.add(url)
        payload = _download(url)
        if not payload:
            continue
        data_url = _as_svg_data_url(payload, color)
        if data_url:
            return data_url
    _LOG.warning("SVG-логотип не найден: %s", host)
    return None

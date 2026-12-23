"""Read PDF and Word files into plain text, headings, and table rows."""
from __future__ import annotations

import io
from typing import Any

from docx import Document
from fastapi import HTTPException
from pypdf import PdfReader

_MAX_PAGES = 30
_MAX_BYTES = 8_000_000
_PDF = "application/pdf"
_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
_DOC = "application/msword"


def extract(name: str, raw: bytes, mime: str = "") -> dict[str, Any]:
    if len(raw) > _MAX_BYTES:
        raise HTTPException(status_code=400, detail=f"Файл {name} слишком большой.")
    kind = _kind(name, raw, mime)
    if kind == "pdf":
        return _pdf(raw, name)
    if kind == "docx":
        return _docx(raw, name)
    if kind == "doc":
        raise HTTPException(
            status_code=400,
            detail="Старый формат .doc не читается. Сохраните файл как .docx или PDF.",
        )
    raise HTTPException(status_code=400, detail=f"Файл {name} не похож на документ.")


def looks_like_document(name: str, mime: str = "", raw: bytes = b"") -> bool:
    return _kind(name, raw, mime) in {"pdf", "docx", "doc"}


def _kind(name: str, raw: bytes, mime: str) -> str:
    low = name.casefold()
    kind = (mime or "").casefold()
    if raw.startswith(b"%PDF") or low.endswith(".pdf") or kind == _PDF:
        return "pdf"
    if low.endswith(".docx") or kind == _DOCX or (raw.startswith(b"PK") and b"word/document.xml" in raw):
        return "docx"
    if raw.startswith(b"\xd0\xcf\x11\xe0") or low.endswith(".doc") or kind == _DOC:
        return "doc"
    return ""


def _pdf(raw: bytes, name: str) -> dict[str, Any]:
    if not raw.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail=f"Не удалось открыть PDF {name}.")
    try:
        reader = PdfReader(io.BytesIO(raw))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Не удалось открыть PDF {name}.") from exc
    pages: list[str] = []
    for page in reader.pages[:_MAX_PAGES]:
        text = (page.extract_text() or "").strip()
        if text:
            pages.append(text)
    joined = "\n\n".join(pages).strip()
    if not joined:
        raise HTTPException(
            status_code=400,
            detail=f"В PDF {name} нет текстового слоя. Нужен PDF с текстом, не скан.",
        )
    lines = _lines(joined)
    return {
        "kind": "pdf",
        "text": joined,
        "pages": len(reader.pages),
        "headings": _headings(lines),
        "tables": [],
    }


def _docx(raw: bytes, name: str) -> dict[str, Any]:
    try:
        document = Document(io.BytesIO(raw))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Не удалось открыть Word-файл {name}.") from exc
    headings: list[str] = []
    parts: list[str] = []
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        parts.append(text)
        style = str(getattr(paragraph.style, "name", "") or "")
        if style.casefold().startswith("heading") or style.casefold() == "title":
            headings.append(text[:180])
    tables: list[str] = []
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                line = " | ".join(cells)
                tables.append(line[:240])
                parts.append(line)
    joined = "\n".join(parts).strip()
    if not joined:
        raise HTTPException(status_code=400, detail=f"В файле {name} нет текста.")
    if not headings:
        headings = _headings(parts)
    return {
        "kind": "docx",
        "text": joined,
        "pages": None,
        "headings": headings[:12],
        "tables": tables[:20],
    }


def _lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def _headings(lines: list[str]) -> list[str]:
    found: list[str] = []
    for line in lines:
        if len(line) > 90 or line.endswith((".", "!", "?")):
            continue
        if line[:1].isupper() or line.isupper():
            found.append(line[:180])
        if len(found) >= 8:
            break
    return found

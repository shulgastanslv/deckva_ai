"""Read attached files and turn them into facts for the design brief."""
from __future__ import annotations

import base64
import csv
import io
import json
import re
from typing import Any

from fastapi import HTTPException

import documents

_DATA_URL = re.compile(r"^data:([^;,]+)?(?:;charset=[^;,]+)?;base64,(.+)$", re.IGNORECASE | re.DOTALL)
_MAX_FILES = 6
_MAX_CHARS = 20_000


def _decode_data_url(value: str) -> tuple[str, bytes]:
    match = _DATA_URL.match(value.strip())
    if not match:
        raise HTTPException(status_code=400, detail="Файл нужно передать текстом или data-URL.")
    mime = (match.group(1) or "text/plain").lower()
    try:
        raw = base64.b64decode(match.group(2), validate=False)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=400, detail="Не удалось прочитать файл.") from exc
    return mime, raw


def _as_text(name: str, raw: bytes) -> str:
    for encoding in ("utf-8", "utf-16", "cp1251"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise HTTPException(status_code=400, detail=f"Файл {name} не похож на текст или таблицу.")


def _summarize_csv(text: str) -> dict[str, Any]:
    sample = text[:4000]
    dialect = csv.Sniffer().sniff(sample, delimiters=",;\t") if sample.strip() else csv.excel
    rows = list(csv.reader(io.StringIO(text), dialect))
    rows = [row for row in rows if any(str(cell).strip() for cell in row)]
    header = rows[0] if rows else []
    body = rows[1:8]
    facts = []
    for row in body:
        pairs = [f"{header[i]}: {row[i]}" for i in range(min(len(header), len(row))) if str(row[i]).strip()]
        if pairs:
            facts.append("; ".join(pairs)[:240])
    return {
        "kind": "table",
        "columns": header[:12],
        "rows": max(0, len(rows) - 1),
        "facts": facts,
        "preview": "\n".join(facts)[:1500],
    }


def _summarize_json(text: str) -> dict[str, Any]:
    data = json.loads(text)
    facts: list[str] = []
    if isinstance(data, dict):
        for key, value in list(data.items())[:12]:
            facts.append(f"{key}: {value}"[:240])
    elif isinstance(data, list):
        for item in data[:8]:
            facts.append(str(item)[:240])
    else:
        facts.append(str(data)[:240])
    return {"kind": "json", "facts": facts, "preview": "\n".join(facts)[:1500]}


def _summarize_document(kind: str, text: str, extracted: dict[str, Any] | None) -> dict[str, Any]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    headings = [str(item) for item in (extracted or {}).get("headings") or [] if str(item).strip()]
    tables = [str(item) for item in (extracted or {}).get("tables") or [] if str(item).strip()]
    facts: list[str] = []
    for item in [*headings, *tables, *lines]:
        if item not in facts:
            facts.append(item[:240])
        if len(facts) >= 12:
            break
    return {
        "kind": kind,
        "pages": (extracted or {}).get("pages"),
        "headings": headings[:12],
        "facts": facts,
        "preview": "\n".join(lines[:20])[:1500],
    }


def read_one(item: dict[str, Any]) -> dict[str, Any]:
    name = str(item.get("name") or "file.txt").strip() or "file.txt"
    text = str(item.get("text") or "").strip()
    data_url = str(item.get("dataUrl") or item.get("data_url") or "").strip()
    extracted: dict[str, Any] | None = None
    if not text and data_url:
        mime, raw = _decode_data_url(data_url)
        if mime.startswith("image/"):
            raise HTTPException(status_code=400, detail="Картинки передавайте в assets, не в files.")
        if documents.looks_like_document(name, mime, raw):
            extracted = documents.extract(name, raw, mime)
            text = str(extracted.get("text") or "")
        else:
            text = _as_text(name, raw)
    if not text:
        raise HTTPException(status_code=400, detail=f"В файле {name} нет текста.")
    if len(text) > _MAX_CHARS:
        text = text[:_MAX_CHARS]
    low = name.casefold()
    try:
        if low.endswith(".csv") or low.endswith(".tsv"):
            summary = _summarize_csv(text)
        elif low.endswith(".json"):
            summary = _summarize_json(text)
        elif extracted or low.endswith((".pdf", ".docx", ".doc")):
            kind = str((extracted or {}).get("kind") or ("pdf" if low.endswith(".pdf") else "docx"))
            summary = _summarize_document(kind, text, extracted)
        else:
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            summary = {"kind": "text", "facts": lines[:12], "preview": "\n".join(lines[:20])[:1500]}
    except (csv.Error, json.JSONDecodeError, ValueError):
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        summary = {"kind": "text", "facts": lines[:12], "preview": text[:1500]}
    return {"name": name, "text": text, **summary}


def read_files(files: list[Any] | None) -> dict[str, Any]:
    items = []
    for raw in files or []:
        if isinstance(raw, dict):
            items.append(read_one(raw))
        if len(items) >= _MAX_FILES:
            break
    facts: list[str] = []
    for item in items:
        facts.extend(str(fact) for fact in item.get("facts") or [])
    blob = "\n".join(f"{item['name']}: {item.get('preview') or ''}" for item in items)
    return {
        "files": [
            {
                "name": item["name"],
                "kind": item.get("kind"),
                "rows": item.get("rows"),
                "columns": item.get("columns"),
                "pages": item.get("pages"),
                "headings": item.get("headings") or [],
            }
            for item in items
        ],
        "facts": facts[:24],
        "brief": blob[:4000],
        "text": "\n\n".join(item["text"] for item in items)[:_MAX_CHARS],
    }


def suggest_formats(digest: dict[str, Any], prompt: str = "") -> list[dict[str, str]]:
    kinds = {str(item.get("kind")) for item in digest.get("files") or []}
    rows = sum(int(item.get("rows") or 0) for item in digest.get("files") or [])
    low = (prompt or "").casefold()
    suggestions = []
    if kinds & {"table", "pdf", "docx"} or rows >= 3 or any(word in low for word in ("отчет", "отчёт", "метрик", "data")):
        suggestions.append({"format": "presentation", "reason": "В файле есть таблица или несколько фактов, их удобно разложить по слайдам."})
    if any(word in low for word in ("реклам", "оффер", "скидк", "ad")) or "json" in kinds:
        suggestions.append({"format": "ad", "reason": "Короткий оффер или структурированные поля хорошо ложатся в креатив."})
    suggestions.append({"format": "carousel", "reason": "Факты из файла можно разнести по карточкам карусели."})
    seen = set()
    out = []
    for item in suggestions:
        if item["format"] not in seen:
            seen.add(item["format"])
            out.append(item)
    return out

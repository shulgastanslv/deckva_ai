"""Prepare one agent request: files, language, parameters, and format."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException

import brief
import files as files_mod
import guard
import intent
import language as language_mod
import params as params_mod


@dataclass(frozen=True)
class Prepared:
    topic: str
    answers: list[str]
    assets: list[str]
    references: list[str]
    language: str
    fmt: str
    payload: dict[str, Any]

    @property
    def has_file_facts(self) -> bool:
        return bool((self.payload.get("sources") or {}).get("facts"))

    def can_generate_now(self, raw_answers: Any) -> bool:
        if raw_answers:
            return False
        return self.has_file_facts or brief.can_skip_questions(self.topic, self.answers, self.assets)


def prepare(payload: dict[str, Any]) -> Prepared:
    topic = str(payload.get("prompt") or payload.get("topic") or "").strip()
    if not topic:
        raise HTTPException(status_code=400, detail="Нужен текст запроса.")
    answers = _strings(payload.get("answers"))
    assets = _strings(payload.get("assets"))[:8]
    references = _strings(payload.get("references"))[:8]
    digest = files_mod.read_files(payload.get("files") if isinstance(payload.get("files"), list) else [])
    if digest.get("text"):
        guard.enforce(str(digest["text"])[:2000], language=str(payload.get("language") or "ru"))
    language = language_mod.resolve_language(
        " ".join([topic, *answers, str(digest.get("text") or "")[:500]]),
        str(payload.get("language") or "") or None,
    )
    guard.enforce(topic, language=language)
    merged = params_mod.merge(payload, params_mod.extract(" ".join([topic, *answers])))
    merged["sources"] = digest
    merged["suggested_formats"] = files_mod.suggest_formats(digest, topic) if digest.get("files") else []
    fmt = intent.guess_format(topic, str(merged.get("format") or "auto"))
    if fmt == "carousel" and str(payload.get("format") or "auto") in {"", "auto"} and merged["suggested_formats"]:
        named = intent.guess_format(topic, "auto")
        if named == "carousel" and not any(word in topic.casefold() for word in ("карусел", "carousel")):
            fmt = str(merged["suggested_formats"][0]["format"])
    answers = _strings(merged.get("answers") or answers)
    if digest.get("brief"):
        answers.append("File facts:\n" + str(digest["brief"]))
        topic = topic + "\n\nFacts from files:\n" + str(digest["brief"])
    return Prepared(topic, answers, assets, references, language, fmt, merged)


def _strings(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item.strip() for item in value if isinstance(item, str) and item.strip()]

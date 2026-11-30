"""Контракт плагина CORA.

Новый плагин — пакет ``app/cora/plugins/<name>/`` (или модуль ``<name>.py``).
В ``__init__.py`` вызови ``register(MyPlugin())``. Реестр подхватит его сам.

События:
- ``carousel.built`` — успешный билд карусели. payload = ``CarouselBuilt``.

``activation = "auto"`` — плагин запускается на каждый билд.
``activation = "manual"`` — только если id есть в ``plugins`` запроса или в ``CORA_PLUGINS``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Literal

CAROUSEL_BUILT = "carousel.built"


@dataclass
class CarouselBuilt:
    """Готовая карусель после assemble. Плагин не должен мутировать carousel."""

    cora_run_id: str
    user_id: str
    topic: str
    language: str
    title: str
    aspect_ratio: str
    width: int
    height: int
    carousel: dict[str, Any]
    skill_id: str | None = None
    options: dict[str, Any] = field(default_factory=dict)


class CoraPlugin(ABC):
    id: str
    title: str
    description: str
    events: tuple[str, ...] = (CAROUSEL_BUILT,)
    activation: Literal["auto", "manual"] = "manual"

    def is_auto(self) -> bool:
        """Запускать на билд, даже если запрос не назвал плагин."""
        return self.activation == "auto"

    @abstractmethod
    async def handle(self, event: str, payload: Any) -> dict[str, Any]:
        """Вернуть JSON-словарь. Он попадёт в ``pluginResults`` рядом с ``id`` и ``ok``."""

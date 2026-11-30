"""Плагины CORA. Подхватываются из пакетов в этой папке."""

from app.cora.plugins.base import CAROUSEL_BUILT, CarouselBuilt, CoraPlugin
from app.cora.plugins.registry import dispatch, list_plugins, register

__all__ = [
    "CAROUSEL_BUILT",
    "CarouselBuilt",
    "CoraPlugin",
    "dispatch",
    "list_plugins",
    "register",
]

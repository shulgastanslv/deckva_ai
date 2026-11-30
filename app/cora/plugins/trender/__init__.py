"""tRender — тестовый рендер карусели."""

from typing import Any

from app.cora.plugins.base import CAROUSEL_BUILT, CoraPlugin
from app.cora.plugins.registry import register

try:
    from app.cora.plugins.trender.plugin import TRenderPlugin
except Exception as exc:  # noqa: BLE001 — нет Pillow и т.п. не должен ронять CORA
    _IMPORT_ERROR = f"{type(exc).__name__}: {exc}"

    class TRenderPlugin(CoraPlugin):  # type: ignore[no-redef]
        id = "tRender"
        title = "tRender"
        description = "Тестовый рендер карусели недоступен."
        events = (CAROUSEL_BUILT,)
        activation = "auto"

        async def handle(self, event: str, payload: Any) -> dict[str, Any]:
            raise RuntimeError(f"tRender не загрузился: {_IMPORT_ERROR}")

register(TRenderPlugin())

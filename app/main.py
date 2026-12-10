from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from app.catalog import list_models
from app.cora import get_run, list_runs_for_user, run_cora_fast
from app.cora.edit import edit_carousel
from app.cora.plugins import list_plugins
from app.errors import format_exception
from app.fonts import TYPE_SCALES, list_fonts
from app.llm import complete as gateway_complete
from app.llm import health
from app.schemas import (
    CoraEditRequest,
    CoraRunRequest,
    CoraRunResponse,
    GatewayCompleteRequest,
    OutlineRequest,
    OutlineResponse,
)
from app.url_ingest import build_outline_from_url

app = FastAPI(
    title="Deckva AI — CORA",
    description=(
        "CORA Fast + OpenRouter gateway. "
        "Единый путь генерации: POST /cora/run. Без Ollama / BYOK. "
        "Дневной лимит генераций — на Next.js сервере."
    ),
    version="0.9.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _http_for_cora_error(msg: str) -> int:
    if "не даёт доступ" in msg or "отключена" in msg or "Неизвестная модель" in msg:
        return 403
    return 503


def _error_response(status_code: int, detail: dict) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"detail": detail})


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    detail = exc.detail
    if isinstance(detail, dict) and "message" in detail:
        body = detail
    else:
        message = detail if isinstance(detail, str) else str(detail)
        body = format_exception(exc, code="http_error", message=message)
        # Prefer the HTTP message; drop this handler's own frames noise.
        body["message"] = message
        body.pop("stack", None)
        body.pop("frames", None)
        if isinstance(detail, dict):
            body = {**body, **detail}
    return _error_response(exc.status_code, body)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    parts: list[str] = []
    for err in exc.errors():
        loc = ".".join(str(p) for p in err.get("loc", ()) if p != "body")
        msg = str(err.get("msg") or "Invalid value")
        parts.append(f"{loc}: {msg}" if loc else msg)
    message = "; ".join(parts) if parts else "Request validation failed"
    return _error_response(
        422,
        format_exception(exc, code="validation_error", message=message),
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception):
    return _error_response(
        500,
        format_exception(exc, code="internal_error", message=f"Internal error: {exc}"),
    )


@app.get("/health")
async def healthcheck():
    return {
        "service": "ok",
        "version": app.version,
        "llmProvider": "openrouter",
        "gateway": await health(),
    }


@app.get("/models")
async def models():
    rows = list_models()
    return {
        "models": [
            {
                "modelId": m.model_id,
                "displayName": m.display_name,
                "tier": m.tier,
                "openRouterSlug": m.open_router_slug,
                "enabled": m.enabled,
                "creditCost": m.credit_cost,
            }
            for m in rows
        ],
    }


@app.get("/fonts")
async def fonts():
    """Каталог из 20 шрифтов; ИИ выбирает family + typeScale при генерации."""
    return {
        "fonts": list_fonts(),
        "typeScales": sorted(TYPE_SCALES.keys()),
    }


@app.get("/cora/plugins")
async def cora_plugins():
    """Установленные плагины. Новый плагин — пакет в app/cora/plugins/<id>/."""
    return {"plugins": list_plugins()}


@app.post("/cora/outline", response_model=OutlineResponse)
async def cora_outline(req: OutlineRequest) -> OutlineResponse:
    """Fetch a public article URL and return an editable slide outline."""
    try:
        data = await build_outline_from_url(
            url=req.url,
            language=req.language,
            slides_count=req.slides_count,
            model_id=req.model_id,
        )
        return OutlineResponse(**data)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=_http_for_cora_error(str(exc)),
            detail=format_exception(exc, code="outline_failed", message=str(exc)),
        ) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=500,
            detail=format_exception(
                exc,
                code="outline_failed",
                message=f"Outline failed: {exc}",
            ),
        ) from exc


@app.post("/cora/run", response_model=CoraRunResponse)
async def cora_run(req: CoraRunRequest) -> CoraRunResponse:
    try:
        return await run_cora_fast(req)
    except RuntimeError as exc:
        msg = str(exc)
        phase = None
        if msg.startswith("CORA failed (") and "):" in msg:
            phase = msg.split("(", 1)[1].split(")", 1)[0].strip() or None
        raise HTTPException(
            status_code=_http_for_cora_error(msg),
            detail=format_exception(
                exc,
                code="cora_failed",
                phase=phase,
                message=msg,
            ),
        ) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=500,
            detail=format_exception(
                exc,
                code="cora_failed",
                message=f"CORA failed: {exc}",
            ),
        ) from exc


@app.get("/cora/runs/{cora_run_id}")
async def cora_get(cora_run_id: str):
    row = get_run(cora_run_id)
    if not row:
        raise HTTPException(
            status_code=404,
            detail=format_exception(
                RuntimeError("CORA run not found"),
                code="not_found",
                message="CORA run not found",
            ),
        )
    return row


@app.get("/cora/runs")
async def cora_list(userId: str = Query(..., min_length=1), limit: int = Query(20, ge=1, le=100)):
    return {"userId": userId, "runs": list_runs_for_user(userId, limit=limit)}


@app.post("/cora/edit")
async def cora_edit(req: CoraEditRequest):
    """Apply an editor prompt to copy, colors, and typography. Photos and layout stay."""
    try:
        return await edit_carousel(
            instruction=req.instruction,
            language=req.language,
            document=req.document,
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=_http_for_cora_error(str(exc)),
            detail=format_exception(exc, code="cora_edit_failed", message=str(exc)),
        ) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=500,
            detail=format_exception(
                exc,
                code="cora_edit_failed",
                message=f"CORA edit failed: {exc}",
            ),
        ) from exc


@app.post("/internal/ai/complete")
async def internal_complete(req: GatewayCompleteRequest):
    try:
        return await gateway_complete(
            model_id=req.model_id,
            messages=req.messages,
            response_format=req.response_format,
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail=format_exception(exc, code="gateway_failed", message=str(exc)),
        ) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=500,
            detail=format_exception(
                exc,
                code="gateway_failed",
                message=f"Gateway failed: {exc}",
            ),
        ) from exc

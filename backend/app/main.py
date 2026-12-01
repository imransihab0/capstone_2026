"""Agrisense HTTP API.

SE-331 Software Engineering Design Capstone — Daffodil International University,
Department of Software Engineering, Group 17.

One FastAPI application serves both the JSON API and the static client, so the
whole project runs from a single command at a defense with no reverse proxy and
no build step.

The agent turn is streamed as NDJSON (``application/x-ndjson``, one JSON object
per line) rather than returned whole. That is deliberate: the farmer sees
progress on a slow connection, and the examiner sees every tool call and its
latency as it happens instead of being handed a finished answer to take on
trust.
"""

from __future__ import annotations

import json
import time
from typing import Any, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config, convex_client, dashboard_store, db, state
from .agent import gemini
from .agent import tools as agent_tools
from .agent.graph import run_agent_graph
from .agent.loop import run_agent

app = FastAPI(
    title="Agrisense API",
    version="2026.1",
    description=(
        "Agentic AI platform for crop planning and fair-price agricultural trade. "
        "SE-331 Capstone, Daffodil International University, Group 17."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def timing_and_cache_headers(request, call_next):
    """Stamp server latency on every response, and never cache the client.

    A stale cached ``app.js`` is the single most common way a demo "breaks"
    after a fix, so the static client is explicitly un-cacheable.
    """
    started = time.time()
    response = await call_next(request)
    response.headers["X-Response-Time-Ms"] = f"{(time.time() - started) * 1000:.1f}"
    path = request.url.path
    if path == "/" or path.endswith((".js", ".css", ".html")):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response


db.init_db()


# --------------------------------------------------------------------------
# Agent
# --------------------------------------------------------------------------
class ChatRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=128)
    message: str = Field("", max_length=8000)
    image_data_url: Optional[str] = None


@app.post("/api/chat", tags=["Agent"])
def chat(request: ChatRequest):
    """Run one agent turn, streaming its trace as NDJSON."""

    def stream():
        runner = run_agent_graph if state.is_graph_engine() else run_agent
        try:
            for event in runner(
                request.session_id, request.message, request.image_data_url
            ):
                yield json.dumps(event, ensure_ascii=False, default=str) + "\n"
        except Exception as exc:  # noqa: BLE001 — the client must learn why
            yield json.dumps(
                {
                    "type": "error",
                    "text": (
                        "The agent stopped with an internal error rather than "
                        "returning an unverified answer."
                    ),
                    "detail": f"{type(exc).__name__}: {exc}",
                },
                ensure_ascii=False,
            ) + "\n"

    return StreamingResponse(
        stream(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@app.get("/api/profile/{session_id}", tags=["Agent"])
def get_profile(session_id: str):
    """The farm profile the agent remembers for this session."""
    return db.get_profile(session_id)


@app.get("/api/history/{session_id}", tags=["Agent"])
def get_history(session_id: str, limit: int = 50):
    """Replay the conversation after a page reload."""
    return {"messages": db.get_history(session_id, limit=min(max(limit, 1), 200))}


@app.get("/api/trace/{session_id}", tags=["Agent"])
def get_trace(session_id: str, limit: int = 60):
    """The audit trail: every tool call made for this session, with latency."""
    return {"traces": db.get_traces(session_id, limit=min(max(limit, 1), 200))}


@app.get("/api/plan/{session_id}", tags=["Agent"])
def get_plan(session_id: str):
    """The persisted season plan, if one has been generated."""
    plan = db.get_plan(session_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="No season plan saved for this session")
    return plan


@app.post("/api/reset/{session_id}", tags=["Agent"])
def reset(session_id: str):
    """Right to be forgotten: wipe everything stored for one session."""
    db.reset_session(session_id)
    try:
        dashboard_store.delete_dashboard(session_id)
    except _DASHBOARD_ERRORS as exc:
        raise _dashboard_http_exception(exc) from None
    return {"ok": True, "session_id": session_id}


# --------------------------------------------------------------------------
# Engine selection
# --------------------------------------------------------------------------
@app.get("/api/model", tags=["Engine"])
def get_model():
    """The engine menu: Gemini models plus the deterministic Agent Graph."""
    return state.options()


class ModelRequest(BaseModel):
    model: str


@app.post("/api/model", tags=["Engine"])
def set_model(request: ModelRequest):
    """Switch reasoning engine live, with no restart."""
    result = state.set_model(request.model)
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error", "Unknown model"))
    return result


@app.get("/api/tools", tags=["Engine"])
def list_tools():
    """The agent's complete whitelist — invariant #2, made inspectable."""
    return {
        "count": len(agent_tools.TOOL_SPECS),
        "write_tools": sorted(agent_tools.WRITE_TOOLS),
        "tools": [
            {
                "name": spec["name"],
                "description": spec.get("description", ""),
                "parameters": sorted(
                    ((spec.get("parameters") or {}).get("properties") or {}).keys()
                ),
                "mutates_state": spec["name"] in agent_tools.WRITE_TOOLS,
            }
            for spec in agent_tools.TOOL_SPECS
        ],
    }


# --------------------------------------------------------------------------
# Catalogs and alerts
# --------------------------------------------------------------------------
@app.get("/api/inputs", tags=["Market"])
def inputs(category: Optional[str] = None, item: Optional[str] = None):
    """Seeded input catalog, for the client's order builder."""
    from .tools import market

    return market.get_input_prices(category=category, item=item)


@app.get("/api/market", tags=["Market"])
def market_prices(crop: Optional[str] = None):
    """Seeded crop output prices."""
    from .tools import market

    return market.get_market_prices(crop=crop)


@app.get("/api/market/offers", tags=["Market"])
def market_offers(item: str, limit: int = 12):
    """Stored seller offers for one input, cheapest true unit price first.

    Reads the Convex marketplace directly rather than asking the agent, so the
    client's price table is a second, independent view of the same normalised
    figures the agent quotes. If Convex is unavailable the response says so;
    it never falls back to unnormalised list prices, which would silently
    reverse the ranking the whole feature exists to provide.
    """
    if not config.CONVEX_ENABLED:
        return {
            "item": item,
            "offers": [],
            "reason": "Convex is not configured, so no seller offers are stored.",
        }
    try:
        offers = convex_client.query(
            "market:listingsByType",
            {"productType": item, "limit": min(max(int(limit), 1), 50)},
        )
    except convex_client.ConvexError as exc:
        raise HTTPException(status_code=502, detail=f"Marketplace unavailable: {exc}") from None
    return {"item": item, "offers": offers or []}


@app.get("/api/crops", tags=["Market"])
def crops():
    """The supported crop catalog that drives planning and costing."""
    from .tools import finance

    return finance.list_crops()


@app.get("/api/alerts/{session_id}", tags=["Agent"])
def alerts_endpoint(session_id: str):
    """Weather alerts against the saved plan — polled by the client, no LLM turn."""
    from .tools import alerts

    return alerts.get_session_alerts(session_id)


# --------------------------------------------------------------------------
# Health
# --------------------------------------------------------------------------
@app.get("/api/health", tags=["Monitoring"])
def health():
    """Honest, per-dependency status.

    Every layer reports separately and nothing is hidden behind an overall
    "ok": a demo that silently runs on fallbacks while claiming full health is
    exactly what this endpoint exists to prevent.
    """
    from .rag.store import kb_status
    from .tools import mlservice

    convex = convex_client.health()
    store_status = db.status()
    knowledge = kb_status()
    ml = mlservice.health()

    return {
        "service": "agrisense-api",
        "version": app.version,
        "project": "SE-331 Capstone — DIU Group 17",
        "intelligence": {
            "provider": state.provider(),
            "model": state.current_model(),
            "engine": "deterministic-graph" if state.is_graph_engine() else "react-loop",
            "api_key_configured": gemini.is_configured(),
            # A configured key is not a working key. `last_call` reports what
            # actually happened the last time the API was called, so the status
            # pill cannot claim health the service has not demonstrated.
            "last_call": gemini.last_outcome(),
        },
        "database": {
            "primary": store_status["primary"],
            "active_store": store_status["active_store"],
            "convex_connected": convex["connected"],
            "convex_url": convex.get("url"),
            "convex_tables": convex.get("tables", {}),
            "degraded": store_status["degraded"],
            "fallback_count": store_status["fallback_count"],
            "last_error": store_status["last_error"],
            "sqlite_mirror": config.DB_PATH,
        },
        "knowledge_base": knowledge,
        "ml_inference": ml,
        "tools_whitelisted": len(agent_tools.TOOL_SPECS),
        "ready": bool(gemini.is_configured() and knowledge.get("chunks")),
    }


# --------------------------------------------------------------------------
# Dashboard state (reactive, Convex-backed)
# --------------------------------------------------------------------------
_DASHBOARD_ERRORS = (
    ValueError,
    dashboard_store.DashboardNotFoundError,
    dashboard_store.DashboardConfigError,
    dashboard_store.DashboardStoreError,
)


def _dashboard_http_exception(exc: Exception) -> HTTPException:
    if isinstance(exc, ValueError):
        return HTTPException(status_code=422, detail=str(exc))
    if isinstance(exc, dashboard_store.DashboardNotFoundError):
        return HTTPException(status_code=404, detail="Dashboard state or task not found")
    if isinstance(exc, dashboard_store.DashboardConfigError):
        return HTTPException(
            status_code=503,
            detail="Dashboard storage is not configured (set CONVEX_URL and CONVEX_DEPLOY_KEY)",
        )
    return HTTPException(status_code=502, detail="Dashboard storage is unavailable")


class DashboardRequest(BaseModel):
    farm: dict
    crops: list[dict]
    plots: list[dict]
    tasks: list[dict]

    model_config = {"extra": "forbid"}


class DashboardTaskRequest(BaseModel):
    title: dict
    plotId: Optional[str] = None
    status: str
    dueAt: Optional[str] = None
    createdBy: str

    model_config = {"extra": "forbid"}


class DashboardTaskPatch(BaseModel):
    title: Optional[dict] = None
    plotId: Optional[str] = None
    status: Optional[str] = None
    dueAt: Optional[str] = None
    createdBy: Optional[str] = None

    model_config = {"extra": "forbid"}


def _dump(model: BaseModel, **kwargs) -> dict[str, Any]:
    return model.model_dump(**kwargs)


@app.post("/api/dashboard/{session_id}/bootstrap", tags=["Dashboard"])
def bootstrap_dashboard(session_id: str, request: DashboardRequest):
    try:
        return dashboard_store.bootstrap_dashboard(session_id, _dump(request))
    except _DASHBOARD_ERRORS as exc:
        raise _dashboard_http_exception(exc) from None


@app.get("/api/dashboard/{session_id}", tags=["Dashboard"])
def get_dashboard(session_id: str):
    try:
        return dashboard_store.get_dashboard(session_id)
    except _DASHBOARD_ERRORS as exc:
        raise _dashboard_http_exception(exc) from None


@app.post("/api/dashboard/{session_id}/tasks", status_code=201, tags=["Dashboard"])
def create_dashboard_task(session_id: str, request: DashboardTaskRequest):
    try:
        return dashboard_store.create_dashboard_task(
            session_id, _dump(request, exclude_unset=True)
        )
    except _DASHBOARD_ERRORS as exc:
        raise _dashboard_http_exception(exc) from None


@app.patch("/api/dashboard/{session_id}/tasks/{task_id}", tags=["Dashboard"])
def update_dashboard_task(session_id: str, task_id: str, request: DashboardTaskPatch):
    try:
        return dashboard_store.update_dashboard_task(
            session_id, task_id, _dump(request, exclude_unset=True)
        )
    except _DASHBOARD_ERRORS as exc:
        raise _dashboard_http_exception(exc) from None


# --------------------------------------------------------------------------
# Static client — mounted last so it never shadows an API route
# --------------------------------------------------------------------------
if config.FRONTEND_DIR.is_dir():
    app.mount(
        "/", StaticFiles(directory=str(config.FRONTEND_DIR), html=True), name="client"
    )

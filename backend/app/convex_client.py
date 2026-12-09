"""Thin, typed client for the Convex HTTP API.

Agrisense keeps its application state in Convex (the capstone's Data Layer).
The Python agent backend is a *server-side* Convex client: it authenticates
with a deploy key and calls named query/mutation functions declared in
``convex/*.ts``. It never talks to the database directly, so Convex's argument
validators remain the single schema gate for every write.

Two endpoints do all the work:

    POST {CONVEX_URL}/api/query     {"path": "farms:get", "args": {...}}
    POST {CONVEX_URL}/api/mutation  {"path": "farms:save", "args": {...}}

Both answer ``{"status": "success", "value": ...}`` or
``{"status": "error", "errorMessage": ...}``.
"""

from __future__ import annotations

import threading
from typing import Any

import httpx

from . import config

#: Shared connection pool. Convex calls happen on every chat turn, so reusing
#: TCP + TLS connections measurably cuts turn latency.
_client_lock = threading.Lock()
_http: httpx.Client | None = None

_TIMEOUT = httpx.Timeout(connect=5.0, read=15.0, write=15.0, pool=5.0)


class ConvexError(RuntimeError):
    """Any failure talking to Convex — transport, auth, or function error."""


class ConvexNotConfigured(ConvexError):
    """CONVEX_URL / CONVEX_DEPLOY_KEY are absent, so there is nothing to call."""


def _session() -> httpx.Client:
    global _http
    with _client_lock:
        if _http is None:
            _http = httpx.Client(
                base_url=config.CONVEX_URL,
                timeout=_TIMEOUT,
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "Authorization": f"Convex {config.CONVEX_DEPLOY_KEY}",
                },
                limits=httpx.Limits(max_keepalive_connections=8, max_connections=16),
            )
        return _http


def is_enabled() -> bool:
    """True when a live Convex deployment is configured."""
    return config.CONVEX_ENABLED


def _call(operation: str, path: str, args: dict[str, Any] | None) -> Any:
    if not config.CONVEX_ENABLED:
        raise ConvexNotConfigured(
            "Convex is not configured — set CONVEX_URL and CONVEX_DEPLOY_KEY in .env.local"
        )
    try:
        response = _session().post(
            f"/api/{operation}",
            json={"path": path, "args": args or {}, "format": "json"},
        )
    except httpx.HTTPError as exc:
        raise ConvexError(f"Convex {operation} {path} transport failed: {exc}") from None

    if response.status_code == 401:
        raise ConvexError(
            f"Convex rejected the deploy key (401) on {operation} {path} — "
            "regenerate CONVEX_DEPLOY_KEY in the Convex dashboard"
        )
    if response.status_code >= 400:
        raise ConvexError(
            f"Convex {operation} {path} returned HTTP {response.status_code}: "
            f"{response.text[:300]}"
        )

    try:
        payload = response.json()
    except ValueError:
        raise ConvexError(f"Convex {operation} {path} returned a non-JSON body") from None

    if not isinstance(payload, dict):
        raise ConvexError(f"Convex {operation} {path} returned an unexpected body")
    if payload.get("status") != "success":
        raise ConvexError(
            f"Convex {operation} {path} failed: "
            f"{payload.get('errorMessage') or payload.get('errorData') or 'unknown error'}"
        )
    return payload.get("value")


def query(path: str, args: dict[str, Any] | None = None) -> Any:
    """Run a Convex query function, e.g. ``query("farms:get", {"sessionId": sid})``."""
    return _call("query", path, args)


def mutation(path: str, args: dict[str, Any] | None = None) -> Any:
    """Run a Convex mutation function, e.g. ``mutation("farms:save", {...})``."""
    return _call("mutation", path, args)


def health() -> dict[str, Any]:
    """Round-trip a cheap query so ``/api/health`` can prove the DB is live.

    Returns a dict the health endpoint and the UI status pill both render, and
    never raises — a database that is down must not take the app down with it.
    """
    if not config.CONVEX_ENABLED:
        return {
            "connected": False,
            "configured": False,
            "reason": "CONVEX_URL / CONVEX_DEPLOY_KEY not set",
            "url": None,
        }
    try:
        value = query("health:ping", {})
    except ConvexError as exc:
        return {
            "connected": False,
            "configured": True,
            "reason": str(exc),
            "url": config.CONVEX_URL,
        }
    stats = value if isinstance(value, dict) else {}
    return {
        "connected": True,
        "configured": True,
        "url": config.CONVEX_URL,
        "deployment": stats.get("deployment"),
        "tables": stats.get("tables", {}),
        "serverTime": stats.get("serverTime"),
    }


def reset_pool() -> None:
    """Drop the pooled connection (used by tests and after a config change)."""
    global _http
    with _client_lock:
        if _http is not None:
            _http.close()
            _http = None

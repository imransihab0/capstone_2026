"""Agrisense persistence layer.

The capstone's Data Layer is **Convex** — a reactive document store whose
argument validators (``convex/schema.ts``) are the single schema gate for every
write. This module is the only place the rest of the backend touches
persistence, and it presents one stable API regardless of where the bytes land:

* **Convex (primary).** Used whenever ``CONVEX_URL`` + ``CONVEX_DEPLOY_KEY``
  are configured. Writes are reactive, so the dashboard updates live.
* **SQLite (fallback mirror).** Used when Convex is unconfigured *or* a call
  fails. Rural connectivity is a first-class constraint for this project: a
  dropped uplink must degrade the demo, never end it.

Degradation is never silent. Every fallback is recorded in :data:`_status` and
surfaced by ``/api/health`` and the client's status pill, so a viva examiner can
always see which store answered a given request.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from typing import Any

from . import config, convex_client
from .convex_client import ConvexError

# --------------------------------------------------------------------------
# Observable backend status (read by /api/health)
# --------------------------------------------------------------------------
_status_lock = threading.Lock()
_status: dict[str, Any] = {
    "primary": "convex" if config.CONVEX_ENABLED else "sqlite",
    "convex_configured": config.CONVEX_ENABLED,
    "degraded": False,
    "last_error": None,
    "last_error_at": None,
    "fallback_count": 0,
}


def _note_degraded(operation: str, exc: Exception) -> None:
    with _status_lock:
        _status["degraded"] = True
        _status["last_error"] = f"{operation}: {exc}"
        _status["last_error_at"] = time.time()
        _status["fallback_count"] += 1


def _note_healthy() -> None:
    with _status_lock:
        if _status["degraded"]:
            _status["degraded"] = False
            _status["last_error"] = None


def status() -> dict[str, Any]:
    """Snapshot of which store is answering, for ``/api/health``."""
    with _status_lock:
        snapshot = dict(_status)
    snapshot["active_store"] = (
        "convex" if config.CONVEX_ENABLED and not snapshot["degraded"] else "sqlite"
    )
    return snapshot


def _convex(operation: str, kind: str, path: str, args: dict[str, Any]) -> tuple[bool, Any]:
    """Attempt a Convex call. Returns ``(ok, value)``; never raises."""
    if not config.CONVEX_ENABLED:
        return False, None
    try:
        value = (
            convex_client.query(path, args)
            if kind == "query"
            else convex_client.mutation(path, args)
        )
    except ConvexError as exc:
        _note_degraded(operation, exc)
        return False, None
    _note_healthy()
    return True, value


# --------------------------------------------------------------------------
# SQLite mirror
# --------------------------------------------------------------------------
def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(config.DB_PATH, timeout=10.0)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    return c


def init_db() -> None:
    """Create the local mirror tables. Safe to call repeatedly."""
    with _conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS farms (
                session_id TEXT PRIMARY KEY,
                profile    TEXT NOT NULL,
                updated_at REAL NOT NULL
            )"""
        )
        c.execute(
            """CREATE TABLE IF NOT EXISTS messages (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role       TEXT NOT NULL,
                content    TEXT NOT NULL,
                ts         REAL NOT NULL
            )"""
        )
        c.execute("CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id)")
        c.execute(
            """CREATE TABLE IF NOT EXISTS plans (
                session_id TEXT PRIMARY KEY,
                plan       TEXT NOT NULL,
                updated_at REAL NOT NULL
            )"""
        )
        c.execute(
            """CREATE TABLE IF NOT EXISTS traces (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                turn_id    TEXT NOT NULL,
                node       TEXT NOT NULL,
                tool       TEXT NOT NULL,
                params     TEXT NOT NULL,
                result     TEXT NOT NULL,
                latency_ms REAL NOT NULL,
                outcome    TEXT NOT NULL,
                ts         REAL NOT NULL
            )"""
        )
        c.execute("CREATE INDEX IF NOT EXISTS idx_traces_session ON traces(session_id, id)")


# --------------------------------------------------------------------------
# Farm profile (the agent's persistent memory)
# --------------------------------------------------------------------------
#: Fields the profile may hold, mirroring the `profileFields` validator in
#: ``convex/farms.ts``.
#:
#: Filtering here rather than letting Convex reject the write is deliberate: a
#: model that invents a field name ("plot_shape") would otherwise fail the
#: whole mutation and silently drop the farmer's real facts into the SQLite
#: fallback. Unknown keys are dropped; known ones still land in Convex.
PROFILE_FIELDS = frozenset({
    "location",
    "district",
    "upazila",
    "latitude",
    "longitude",
    "farm_size_acres",
    "area_stated_as",
    "soil_type",
    "soil_ph",
    "water_availability",
    "budget_bdt",
    "target_season",
    "target_crop",
    "chosen_crop",
    "phone",
    "notes",
})

#: Numeric profile fields, coerced before they reach Convex's validator.
_NUMERIC_PROFILE_FIELDS = frozenset({
    "latitude", "longitude", "farm_size_acres", "soil_ph", "budget_bdt",
})


def _coerce_profile(updates: dict) -> dict:
    """Keep known fields, coerce their types, and drop anything unusable."""
    clean: dict[str, Any] = {}
    for key, value in (updates or {}).items():
        if key not in PROFILE_FIELDS or value in (None, "", [], {}):
            continue
        if key in _NUMERIC_PROFILE_FIELDS:
            try:
                clean[key] = float(value)
            except (TypeError, ValueError):
                continue  # a non-numeric budget is not a budget
        else:
            clean[key] = value if isinstance(value, str) else str(value)
    return clean
def get_profile(session_id: str) -> dict:
    ok, value = _convex("get_profile", "query", "farms:getProfile", {"sessionId": session_id})
    if ok:
        return value or {}
    with _conn() as c:
        row = c.execute(
            "SELECT profile FROM farms WHERE session_id=?", (session_id,)
        ).fetchone()
    return json.loads(row["profile"]) if row else {}


def save_profile(session_id: str, updates: dict) -> dict:
    """Merge non-empty fields into the stored profile and return the result."""
    clean = _coerce_profile(updates)
    if not clean:
        return get_profile(session_id)
    ok, value = _convex(
        "save_profile",
        "mutation",
        "farms:saveProfile",
        {"sessionId": session_id, "updates": clean},
    )
    if ok and isinstance(value, dict):
        _mirror_profile(session_id, value)
        return value

    profile = get_profile(session_id)
    profile.update(clean)
    _mirror_profile(session_id, profile)
    return profile


def _mirror_profile(session_id: str, profile: dict) -> None:
    with _conn() as c:
        c.execute(
            "INSERT INTO farms(session_id, profile, updated_at) VALUES(?,?,?) "
            "ON CONFLICT(session_id) DO UPDATE SET profile=excluded.profile, "
            "updated_at=excluded.updated_at",
            (session_id, json.dumps(profile, ensure_ascii=False), time.time()),
        )


# --------------------------------------------------------------------------
# Conversation history
# --------------------------------------------------------------------------
def add_message(session_id: str, role: str, content: str) -> None:
    _convex(
        "add_message",
        "mutation",
        "messages:add",
        {"sessionId": session_id, "role": role, "content": content},
    )
    with _conn() as c:
        c.execute(
            "INSERT INTO messages(session_id, role, content, ts) VALUES(?,?,?,?)",
            (session_id, role, content, time.time()),
        )


def get_history(session_id: str, limit: int = 30) -> list[dict]:
    """Oldest-first message window for the LLM context."""
    ok, value = _convex(
        "get_history",
        "query",
        "messages:list",
        {"sessionId": session_id, "limit": int(limit)},
    )
    if ok and isinstance(value, list):
        return [
            {"role": m["role"], "content": m["content"]}
            for m in value
            if isinstance(m, dict) and m.get("role") and m.get("content")
        ]
    with _conn() as c:
        rows = c.execute(
            "SELECT role, content FROM messages WHERE session_id=? ORDER BY id DESC LIMIT ?",
            (session_id, int(limit)),
        ).fetchall()
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


# --------------------------------------------------------------------------
# Season plan (persisted so the alert watcher can score it against the forecast)
# --------------------------------------------------------------------------
def save_plan(session_id: str, plan: dict) -> None:
    _convex("save_plan", "mutation", "plans:save", {"sessionId": session_id, "plan": plan})
    with _conn() as c:
        c.execute(
            "INSERT INTO plans(session_id, plan, updated_at) VALUES(?,?,?) "
            "ON CONFLICT(session_id) DO UPDATE SET plan=excluded.plan, "
            "updated_at=excluded.updated_at",
            (session_id, json.dumps(plan, ensure_ascii=False), time.time()),
        )


def get_plan(session_id: str) -> dict | None:
    ok, value = _convex("get_plan", "query", "plans:get", {"sessionId": session_id})
    if ok:
        return value or None
    with _conn() as c:
        row = c.execute("SELECT plan FROM plans WHERE session_id=?", (session_id,)).fetchone()
    return json.loads(row["plan"]) if row else None


# --------------------------------------------------------------------------
# Agent trace (every tool call, for the live trace panel and the audit log)
# --------------------------------------------------------------------------
def log_trace(
    session_id: str,
    turn_id: str,
    node: str,
    tool: str,
    params: Any,
    result: Any,
    latency_ms: float,
    outcome: str,
) -> None:
    """Append one tool invocation to the audit trail.

    Capstone invariant #3 (traceable ground truth): every number the farmer is
    shown can be traced back to the tool call that produced it.
    """
    params_json = _safe_json(params)
    result_json = _safe_json(result)
    _convex(
        "log_trace",
        "mutation",
        "traces:log",
        {
            "sessionId": session_id,
            "turnId": turn_id,
            "node": node,
            "tool": tool,
            "params": params_json,
            "result": result_json[:8000],
            "latencyMs": round(float(latency_ms), 2),
            "outcome": outcome,
        },
    )
    with _conn() as c:
        c.execute(
            "INSERT INTO traces(session_id, turn_id, node, tool, params, result, "
            "latency_ms, outcome, ts) VALUES(?,?,?,?,?,?,?,?,?)",
            (
                session_id,
                turn_id,
                node,
                tool,
                params_json,
                result_json[:8000],
                round(float(latency_ms), 2),
                outcome,
                time.time(),
            ),
        )


def get_traces(session_id: str, limit: int = 60) -> list[dict]:
    ok, value = _convex(
        "get_traces", "query", "traces:list", {"sessionId": session_id, "limit": int(limit)}
    )
    if ok and isinstance(value, list):
        return value
    with _conn() as c:
        rows = c.execute(
            "SELECT turn_id, node, tool, params, result, latency_ms, outcome, ts "
            "FROM traces WHERE session_id=? ORDER BY id DESC LIMIT ?",
            (session_id, int(limit)),
        ).fetchall()
    return [
        {
            "turnId": r["turn_id"],
            "node": r["node"],
            "tool": r["tool"],
            "params": r["params"],
            "result": r["result"],
            "latencyMs": r["latency_ms"],
            "outcome": r["outcome"],
            "timestamp": r["ts"] * 1000,
        }
        for r in reversed(rows)
    ]


def _safe_json(value: Any) -> str:
    try:
        return json.dumps(value, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        return json.dumps({"unserializable": str(type(value))})


# --------------------------------------------------------------------------
# Right to be forgotten
# --------------------------------------------------------------------------
def reset_session(session_id: str) -> None:
    """Permanently delete everything stored for one session, in both stores."""
    _convex("reset_session", "mutation", "farms:resetSession", {"sessionId": session_id})
    with _conn() as c:
        for table in ("messages", "farms", "plans", "traces"):
            c.execute(f"DELETE FROM {table} WHERE session_id=?", (session_id,))

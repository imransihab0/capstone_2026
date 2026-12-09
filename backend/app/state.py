"""Runtime-switchable model selection.

The examiner can switch the reasoning engine live from the client — no restart,
no redeploy — which makes the capstone's central claim demonstrable on the spot:
the *same* question routed through the LLM and through the deterministic Agent
Graph must produce the same numbers, because the numbers never come from the
model.

The API key always comes from the environment via :mod:`config`; only the model
selection is mutable at runtime.
"""

from __future__ import annotations

import threading

from . import config

#: The deterministic Agent Graph is a first-class "model" in the menu: a fixed
#: DAG of grounding nodes where the LLM only renders the final prose and cannot
#: choose, skip, or invent a step.
GRAPH_ENGINE = "deterministic-graph"

#: Curated menu. Labels are what the UI shows; ids are Gemini model ids.
GEMINI_MODELS: list[dict[str, str]] = [
    # Alias ids ("-latest") rather than pinned versions: the 2.5 generation is
    # already refused for newly created API keys ("no longer available to new
    # users"), which silently emptied this menu. An alias keeps working when
    # Google retires a generation mid-semester.
    {
        "id": "gemini-flash-latest",
        "label": "Gemini Flash (latest) — balanced (default)",
        "note": "Fast tool-calling; the project default.",
    },
    {
        "id": "gemini-flash-lite-latest",
        "label": "Gemini Flash-Lite (latest) — fastest",
        "note": "Lowest latency, for 2G/3G field conditions.",
    },
    {
        "id": "gemini-3.5-flash",
        "label": "Gemini 3.5 Flash — newer generation",
        "note": "Pinned version; use if an alias regresses.",
    },
    {
        "id": GRAPH_ENGINE,
        "label": "Deterministic Agent Graph — zero hallucination",
        "note": "Fixed DAG: grounding nodes run in a guaranteed order.",
    },
]

_lock = threading.Lock()
_state: dict[str, str] = {
    "model": config.GEMINI_MODEL
    if config.GEMINI_MODEL in {m["id"] for m in GEMINI_MODELS}
    else "gemini-2.5-flash"
}

#: Populated lazily by :func:`discover_models` from the live Gemini API, so the
#: menu reflects what this API key can actually call rather than a hardcoded
#: guess that may have gone stale.
_discovered: list[dict[str, str]] | None = None


def provider() -> str:
    return "google-gemini"


def current_model() -> str:
    with _lock:
        return _state["model"]


def is_graph_engine() -> bool:
    """True when the deterministic DAG should drive the turn."""
    return current_model() == GRAPH_ENGINE


def llm_model() -> str:
    """The Gemini model id to call.

    Under the deterministic graph the LLM is still used — but only as a
    renderer for the final message — so resolve it to the fast default.
    """
    model = current_model()
    return config.GEMINI_MODEL if model == GRAPH_ENGINE else model


def discover_models() -> list[dict[str, str]]:
    """Ask the Gemini API which models this key may call.

    Never raises and never blocks the menu: on any failure the curated list is
    returned unchanged.
    """
    global _discovered
    if _discovered is not None:
        return _discovered
    if not config.GEMINI_API_KEY:
        _discovered = []
        return _discovered
    try:
        from google import genai
        from google.genai import types

        # Same API version as the generate path. On v1 this listing omits the
        # "-latest" aliases the menu is built from and still advertises the 2.5
        # models a new key cannot call, so the menu disagreed with reality.
        client = genai.Client(
            api_key=config.GEMINI_API_KEY,
            http_options=types.HttpOptions(api_version=config.GEMINI_API_VERSION),
        )
        available = []
        for model in client.models.list():
            actions = getattr(model, "supported_actions", None) or []
            if actions and "generateContent" not in actions:
                continue
            name = (getattr(model, "name", "") or "").removeprefix("models/")
            if name.startswith("gemini"):
                available.append(
                    {"id": name, "label": getattr(model, "display_name", None) or name}
                )
        _discovered = available
    except Exception:  # offline, bad key, SDK change — the menu still works
        _discovered = []
    return _discovered


def options() -> dict:
    """Payload for ``GET /api/model`` — what the client renders in its picker."""
    curated_ids = {m["id"] for m in GEMINI_MODELS}
    extra = [m for m in discover_models() if m["id"] not in curated_ids]
    return {
        "provider": provider(),
        "current_model": current_model(),
        "models": GEMINI_MODELS,
        "also_available": sorted(extra, key=lambda m: m["id"]),
        "graph_engine_id": GRAPH_ENGINE,
        "key_configured": bool(config.GEMINI_API_KEY),
    }


def set_model(model_id: str) -> dict:
    """Switch the active engine. Accepts a curated id or any discovered model."""
    model_id = (model_id or "").strip()
    allowed = {m["id"] for m in GEMINI_MODELS} | {m["id"] for m in discover_models()}
    if model_id not in allowed:
        return {
            "ok": False,
            "error": f"Unknown model '{model_id}'",
            "allowed": sorted(allowed),
        }
    with _lock:
        _state["model"] = model_id
    return {"ok": True, "provider": provider(), "current_model": model_id}

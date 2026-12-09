"""The agent turn: bounded tool-calling with a fully visible trace.

Agrisense is an *agent*, not a chat wrapper: within one turn it decides which
grounding tools to call, chains them toward a goal, and adapts to what comes
back. What makes that defensible rather than opaque is this module's output —
every step is emitted as an NDJSON event while it happens, so the client renders
the reasoning live and :mod:`app.db` writes the same steps to an audit trail.

Event stream (one JSON object per line):

    {"type": "status",      "text": ...}                     progress label
    {"type": "tool_call",   "tool": ..., "params": {...}}    about to run
    {"type": "tool_result", "tool": ..., "ms": n, "result": ...}
    {"type": "final",       "content": ..., "stop_reason": ...}
    {"type": "error",       "text": ...}

Exactly one terminal event (``final`` or ``error``) ends every turn.
"""

from __future__ import annotations

import time
import uuid
from typing import Any, Iterator

from .. import db, state
from . import gemini
from . import intake
from . import tools as T
from .prompts import build_system_prompt


def new_turn_id() -> str:
    return uuid.uuid4().hex[:12]


#: Terminal reasons that mean "the language model could not be reached at all",
#: as opposed to "the model answered badly". Only the former is worth retrying
#: on a different engine.
_LLM_UNAVAILABLE = frozenset({"api_error", "not_configured"})


def _fallback_to_graph(
    session_id: str, message: str, reason: str | None
) -> Iterator[dict[str, Any]]:
    """Answer with the deterministic pipeline when the LLM is unreachable.

    The graph's grounding nodes are pure Python and its synthesis node degrades
    to a direct report of the computed evidence, so a farmer still gets their
    costed plan, dated calendar and live forecast — just without the prose.
    This is the project's resilience claim actually holding rather than being
    asserted.
    """
    from .graph import run_agent_graph

    yield {
        "type": "status",
        "text": (
            "The reasoning model is unreachable — switching to the deterministic "
            "pipeline, which does not need it."
        ),
        "node": "Failover",
    }
    for event in run_agent_graph(session_id, message, record_user_message=False):
        if event["type"] == "final":
            event["engine"] = "deterministic-graph"
            event["failover_from"] = reason
        yield event


def run_agent(
    session_id: str,
    user_message: str,
    image_data_url: str | None = None,
) -> Iterator[dict[str, Any]]:
    """Run one LLM-driven agent turn, yielding trace events as they happen."""
    turn_id = new_turn_id()
    message = user_message or ""

    # --- conversational gate -------------------------------------------
    # A greeting is not a planning request. This runs before the model check
    # on purpose: "hi" deserves "hello", not an apology about an API key and
    # certainly not eleven grounding nodes and a full season plan.
    # An attached photo always means business, so it is never gated.
    if not image_data_url:
        kind = intake.classify(message)
        if kind != "farming":
            reply = intake.smalltalk_reply(kind, intake.is_bengali(message))
            db.add_message(session_id, "user", message)
            db.add_message(session_id, "assistant", reply)
            yield {
                "type": "final",
                "content": reply,
                "stop_reason": kind,
                "turn_id": turn_id,
            }
            return

    if not gemini.is_configured():
        yield {
            "type": "final",
            "content": (
                "My reasoning engine is not configured yet, so I will not answer — "
                "an unconfigured assistant that guesses is worse than one that says "
                "so. Add GEMINI_API_KEY to .env.local and restart the backend."
            ),
            "stop_reason": "not_configured",
        }
        return

    # --- optional vision pre-step -------------------------------------
    if image_data_url:
        yield {"type": "status", "text": "Inspecting the photo you sent…"}
        started = time.time()
        from ..tools import vision

        diagnosis = vision.diagnose_leaf(image_data_url, message)
        latency = round((time.time() - started) * 1000, 2)
        outcome = "error" if "error" in diagnosis else "success"
        yield {
            "type": "tool_result",
            "tool": "vision.diagnose_leaf",
            "params": {"note": message[:160]},
            "ms": latency,
            "result": diagnosis,
            "outcome": outcome,
            "node": "VisionNode",
        }
        db.log_trace(
            session_id, turn_id, "VisionNode", "vision.diagnose_leaf",
            {"note": message[:160]}, diagnosis, latency, outcome,
        )
        detail = diagnosis.get("diagnosis") or diagnosis.get("error") or "unavailable"
        message += (
            "\n\n[System: the farmer attached a photo. Vision assessment:\n"
            f"{detail}\n"
            "Acknowledge it, then ground any treatment or dose in the knowledge "
            "base before recommending anything.]"
        )

    # --- memory -------------------------------------------------------
    db.add_message(session_id, "user", message)
    profile = db.get_profile(session_id)
    system_instruction = build_system_prompt(profile)
    history = db.get_history(session_id, limit=30)

    model = state.current_model()
    yield {
        "type": "status",
        "text": f"Agent started · {state.provider()} · {model}",
        "model": model,
    }

    stop_reason = None
    for event in _drive(
        session_id=session_id,
        turn_id=turn_id,
        system_instruction=system_instruction,
        contents=gemini.history_to_contents(history),
        node="AgentLoop",
    ):
        if event["type"] == "final":
            stop_reason = event.get("stop_reason")
            # A turn that cannot reach the model has nothing to say, but the
            # deterministic pipeline does not need the model to produce the
            # plan. Rather than hand the farmer an apology, fall through to it.
            if stop_reason in _LLM_UNAVAILABLE:
                continue
        yield event

    if stop_reason in _LLM_UNAVAILABLE:
        yield from _fallback_to_graph(session_id, message, stop_reason)


def _drive(
    *,
    session_id: str,
    turn_id: str,
    system_instruction: str,
    contents: list[Any],
    node: str,
) -> Iterator[dict[str, Any]]:
    """Run the bounded Gemini tool-calling cycle, tracing and persisting it.

    Shared by the ReAct loop and the Agent Graph's synthesis node so that both
    engines produce an identically-shaped trace — which is what lets an examiner
    compare the two side by side.
    """
    def dispatch(name: str, args: dict) -> Any:
        return T.dispatch(session_id, name, args)

    final_content: str | None = None

    for event in gemini.run_turn(
        system_instruction=system_instruction,
        contents=contents,
        function_declarations=T.gemini_tools(),
        dispatch=dispatch,
    ):
        if event["type"] == "tool_result":
            db.log_trace(
                session_id,
                turn_id,
                node,
                event["tool"],
                event.get("params", {}),
                event.get("result"),
                event.get("ms", 0),
                event.get("outcome", "success"),
            )
            event.setdefault("node", node)
        elif event["type"] == "tool_call":
            event.setdefault("node", node)
        elif event["type"] == "final":
            # A turn the caller is going to discard must not be persisted.
            # When the model is unreachable the ReAct loop swallows this event
            # and re-answers from the Agent Graph, so saving the API-error text
            # here left the farmer reading an apology *and* a plan — two
            # bubbles for one question.
            if event.get("stop_reason") not in _LLM_UNAVAILABLE:
                final_content = event.get("content") or ""
            event["turn_id"] = turn_id
        yield event

    if final_content:
        db.add_message(session_id, "assistant", final_content)

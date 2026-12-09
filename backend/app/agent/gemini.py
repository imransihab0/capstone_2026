"""Google Gemini adapter: tool-calling, vision, and schema translation.

This module is the only place in Agrisense that imports the Google Gen AI SDK.
Everything above it (the agent loop, the Agent Graph) works in terms of plain
dicts, which keeps the agent logic testable without a network or an API key.

Two jobs:

1. **Schema translation.** The tool registry is declared once, in JSON-Schema
   form. Gemini accepts only a strict OpenAPI subset — uppercase type names, a
   closed set of keywords, and no empty object schemas — so
   :func:`to_function_declarations` rewrites the registry rather than forcing
   every tool author to hand-write Gemini dialect.

2. **A bounded tool-calling turn.** :func:`run_turn` drives the
   model-calls-tool-calls-model cycle, yielding a trace event for every step
   and stopping hard at ``MAX_AGENT_ITERATIONS``.
"""

from __future__ import annotations

import base64
import binascii
import json
import re
import time
from typing import Any, Callable, Iterator

from .. import config, state

#: JSON-Schema -> Gemini (OpenAPI 3.0 subset) type names.
_TYPE_MAP = {
    "object": "OBJECT",
    "string": "STRING",
    "number": "NUMBER",
    "integer": "INTEGER",
    "boolean": "BOOLEAN",
    "array": "ARRAY",
    "null": "STRING",
}

#: Keywords Gemini's Schema accepts. Anything else is dropped silently; passing
#: an unknown keyword (``additionalProperties``, ``$schema``, ``default``) makes
#: the whole request fail with a 400.
_ALLOWED_SCHEMA_KEYS = {
    "type", "format", "description", "nullable", "enum",
    "items", "properties", "required", "min_items", "max_items",
}


class GeminiNotConfigured(RuntimeError):
    """No API key, so there is nothing to call."""


#: Outcome of the most recent call to the Gemini API.
#:
#: A configured key is not the same as a working one: a key can authenticate
#: (model listing succeeds) while the project is not entitled to generate. The
#: status pill must be able to tell those apart, so the last real outcome is
#: recorded here rather than inferred from configuration.
_last_call: dict[str, Any] = {"ok": None, "error": None, "at": None, "model": None}


def record_outcome(ok: bool, model: str | None = None, error: str | None = None) -> None:
    _last_call.update({"ok": ok, "model": model, "error": error, "at": time.time()})


def last_outcome() -> dict[str, Any]:
    return dict(_last_call)


def _convert_schema(node: Any) -> dict[str, Any] | None:
    """Recursively rewrite one JSON-Schema node into Gemini's dialect."""
    if not isinstance(node, dict):
        return None

    raw_type = node.get("type", "object")
    if isinstance(raw_type, list):  # ["string", "null"] -> STRING, nullable
        non_null = [t for t in raw_type if t != "null"]
        raw_type = non_null[0] if non_null else "string"
    out: dict[str, Any] = {"type": _TYPE_MAP.get(str(raw_type).lower(), "STRING")}

    for key in ("description", "format", "nullable"):
        if key in node:
            out[key] = node[key]
    if isinstance(node.get("enum"), list) and node["enum"]:
        out["type"] = "STRING"
        out["enum"] = [str(v) for v in node["enum"]]

    if out["type"] == "OBJECT":
        properties = {}
        for name, child in (node.get("properties") or {}).items():
            converted = _convert_schema(child)
            if converted is not None:
                properties[name] = converted
        # Gemini rejects an OBJECT schema with no properties.
        if not properties:
            return None
        out["properties"] = properties
        required = [r for r in (node.get("required") or []) if r in properties]
        if required:
            out["required"] = required

    if out["type"] == "ARRAY":
        items = _convert_schema(node.get("items")) or {"type": "STRING"}
        out["items"] = items

    return {k: v for k, v in out.items() if k in _ALLOWED_SCHEMA_KEYS}


def to_function_declarations(specs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Translate the tool registry into Gemini function declarations.

    A tool that takes no arguments is declared without a ``parameters`` block;
    declaring it with an empty object is what Gemini rejects.
    """
    declarations = []
    for spec in specs:
        declaration: dict[str, Any] = {
            "name": spec["name"],
            "description": spec.get("description", ""),
        }
        parameters = _convert_schema(spec.get("parameters"))
        if parameters:
            declaration["parameters"] = parameters
        declarations.append(declaration)
    return declarations


# --------------------------------------------------------------------------
# Client
# --------------------------------------------------------------------------
_client = None


def client():
    """Lazily build the shared Gemini client."""
    global _client
    if not config.GEMINI_API_KEY:
        raise GeminiNotConfigured(
            "GEMINI_API_KEY is not set. Copy .env.example to .env.local and add a "
            "key from https://aistudio.google.com/apikey"
        )
    if _client is None:
        from google import genai
        from google.genai import types

        _client = genai.Client(
            api_key=config.GEMINI_API_KEY,
            http_options=types.HttpOptions(
                api_version=config.GEMINI_API_VERSION,
                timeout=config.GEMINI_TIMEOUT_MS,
            ),
        )
    return _client


def _types():
    from google.genai import types

    return types


def is_configured() -> bool:
    return bool(config.GEMINI_API_KEY)


# --------------------------------------------------------------------------
# Content helpers
# --------------------------------------------------------------------------
def history_to_contents(history: list[dict[str, str]]) -> list[Any]:
    """Convert stored chat history into Gemini ``Content`` objects.

    Gemini names the assistant role ``model`` and rejects an empty parts list,
    so blank turns are dropped rather than sent.
    """
    types = _types()
    contents = []
    for message in history:
        text = (message.get("content") or "").strip()
        if not text:
            continue
        role = "model" if message.get("role") in ("assistant", "model") else "user"
        contents.append(types.Content(role=role, parts=[types.Part(text=text)]))
    return contents


_DATA_URL = re.compile(r"^data:(?P<mime>[\w.+-]+/[\w.+-]+);base64,(?P<data>.+)$", re.S)


def decode_data_url(data_url: str) -> tuple[bytes, str]:
    """Split a ``data:`` URL into raw bytes and MIME type."""
    match = _DATA_URL.match((data_url or "").strip())
    if not match:
        raise ValueError("Expected a base64 data: URL (data:image/jpeg;base64,...)")
    mime = match.group("mime")
    if not mime.startswith("image/"):
        raise ValueError(f"Expected an image, got {mime}")
    try:
        return base64.b64decode(match.group("data"), validate=True), mime
    except (binascii.Error, ValueError):
        raise ValueError("Image payload is not valid base64") from None


def _part_text(part: Any) -> str:
    """Text of a response part, skipping Gemini 2.5 'thought' parts."""
    if getattr(part, "thought", False):
        return ""
    return getattr(part, "text", None) or ""


def response_text(response: Any) -> str:
    """Concatenate the visible text of a response."""
    try:
        candidates = response.candidates or []
    except AttributeError:
        return ""
    chunks = []
    for candidate in candidates:
        content = getattr(candidate, "content", None)
        for part in (getattr(content, "parts", None) or []):
            chunks.append(_part_text(part))
    return "".join(chunks).strip()


def _function_calls(response: Any) -> list[Any]:
    calls = getattr(response, "function_calls", None)
    if calls:
        return list(calls)
    found = []
    for candidate in (getattr(response, "candidates", None) or []):
        content = getattr(candidate, "content", None)
        for part in (getattr(content, "parts", None) or []):
            call = getattr(part, "function_call", None)
            if call is not None:
                found.append(call)
    return found


def _finish_reason(response: Any) -> str:
    for candidate in (getattr(response, "candidates", None) or []):
        reason = getattr(candidate, "finish_reason", None)
        if reason is not None:
            return getattr(reason, "name", None) or str(reason)
    return ""


def _wrap_tool_result(result: Any) -> dict[str, Any]:
    """Gemini requires a function response to be a JSON object.

    Tools may legitimately return a list (ranked offers) or a scalar, so
    non-objects are wrapped under ``result`` and anything unserialisable is
    stringified instead of blowing up the turn.
    """
    if isinstance(result, dict):
        payload = result
    else:
        payload = {"result": result}
    try:
        json.dumps(payload, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError):
        payload = {"result": json.dumps(payload, ensure_ascii=False, default=str)}
    return payload


# --------------------------------------------------------------------------
# A bounded tool-calling turn
# --------------------------------------------------------------------------
def run_turn(
    system_instruction: str,
    contents: list[Any],
    function_declarations: list[dict[str, Any]],
    dispatch: Callable[[str, dict], Any],
    *,
    model: str | None = None,
    max_iterations: int | None = None,
    temperature: float = 0.2,
) -> Iterator[dict[str, Any]]:
    """Drive one agent turn and yield NDJSON-ready trace events.

    Yields, in order: ``tool_call`` / ``tool_result`` pairs for every tool the
    model invokes, then exactly one terminal ``final`` event.

    The loop is hard-bounded. If the model is still calling tools when the
    budget runs out, the turn ends with an honest message instead of silently
    answering from the model's own memory — the failure mode this project
    exists to prevent.
    """
    types = _types()
    gemini = client()
    model_id = model or state.llm_model()
    budget = max_iterations or config.MAX_AGENT_ITERATIONS

    tools = [types.Tool(function_declarations=function_declarations)] if function_declarations else None
    generate_config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        tools=tools,
        temperature=temperature,
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )

    working: list[Any] = list(contents)
    started = time.time()

    for iteration in range(budget):
        if time.time() - started > config.AGENT_TURN_TIMEOUT_S:
            yield {
                "type": "final",
                "content": (
                    "This turn took longer than my time budget, so I stopped rather "
                    "than guess. Please ask again — ideally one question at a time."
                ),
                "stop_reason": "timeout",
            }
            return

        try:
            response = _generate(
                gemini, model=model_id, contents=working, config_=generate_config
            )
        except Exception as exc:  # surfaced to the UI, never silently swallowed
            record_outcome(False, model_id, f"{type(exc).__name__}: {exc}")
            yield {
                "type": "final",
                "content": _explain_api_error(exc),
                "stop_reason": "api_error",
                "error": f"{type(exc).__name__}: {exc}",
            }
            return

        record_outcome(True, model_id)

        calls = _function_calls(response)
        if not calls:
            text = response_text(response)
            if not text:
                reason = _finish_reason(response)
                text = (
                    "I could not produce an answer for that "
                    f"({reason or 'empty response'}). Please rephrase, or ask me "
                    "about your crop, land size, weather, costs or inputs."
                )
            yield {"type": "final", "content": text, "stop_reason": "stop"}
            return

        # Record the model's tool-calling turn verbatim so the next request
        # carries the exact function_call parts Gemini expects to see echoed.
        model_content = response.candidates[0].content
        working.append(model_content)

        response_parts = []
        for call in calls:
            name = getattr(call, "name", "") or ""
            args = dict(getattr(call, "args", None) or {})
            yield {"type": "tool_call", "tool": name, "params": args, "iteration": iteration}

            started_tool = time.time()
            result = dispatch(name, args)
            latency_ms = round((time.time() - started_tool) * 1000, 2)
            failed = isinstance(result, dict) and "error" in result

            yield {
                "type": "tool_result",
                "tool": name,
                "params": args,
                "ms": latency_ms,
                "result": result,
                "outcome": "error" if failed else "success",
                "iteration": iteration,
            }
            response_parts.append(
                types.Part.from_function_response(
                    name=name, response=_wrap_tool_result(result)
                )
            )

        working.append(types.Content(role="user", parts=response_parts))

    yield {
        "type": "final",
        "content": (
            "I reached my tool-call limit for this turn without finishing. I have "
            "stopped here rather than fill the gap with an unverified answer — ask "
            "me to continue and I will pick up from what I already gathered."
        ),
        "stop_reason": "max_iterations",
    }


#: Transient server-side conditions. A 503 "high demand" is Google shedding
#: load, not a fault in the request: the identical call usually succeeds a
#: second later. Without a retry one such blip killed the whole ReAct turn and
#: dropped the farmer into the evidence dump, which is what made the live demo
#: look broken while the key and model were in fact fine.
_RETRYABLE = ("503", "unavailable", "high demand", "429", "resource_exhausted", "overloaded")

#: Backoff before each retry, in seconds. Short on purpose: the turn still has
#: AGENT_TURN_TIMEOUT_S to respect, and a farmer is waiting.
_RETRY_BACKOFF = (0.8, 2.0)


#: A read timeout is deliberately NOT retryable: the attempt already consumed
#: GEMINI_TIMEOUT_MS of the turn's budget, and repeating it would spend the
#: farmer's whole wait on a service that is not answering.
_NEVER_RETRY = ("timed out", "timeout", "readtimeout", "deadline")


def _is_retryable(exc: Exception) -> bool:
    lowered = str(exc).lower()
    if any(token in lowered for token in _NEVER_RETRY):
        return False
    return any(token in lowered for token in _RETRYABLE)


def _generate(client_, *, model: str, contents: Any, config_: Any) -> Any:
    """``generate_content`` with a bounded retry on transient server errors.

    Raises the final exception if every attempt fails, so the caller's error
    handling and the honest "I stopped rather than guess" path are unchanged.
    """
    last: Exception | None = None
    for attempt in range(len(_RETRY_BACKOFF) + 1):
        try:
            return client_.models.generate_content(
                model=model, contents=contents, config=config_
            )
        except Exception as exc:  # noqa: BLE001 — classified, then re-raised
            last = exc
            if attempt >= len(_RETRY_BACKOFF) or not _is_retryable(exc):
                raise
            time.sleep(_RETRY_BACKOFF[attempt])
    raise last  # pragma: no cover — loop always returns or raises


def _explain_api_error(exc: Exception) -> str:
    """Turn an SDK exception into something a farmer or examiner can act on."""
    text = str(exc)
    lowered = text.lower()
    # Billing/entitlement is distinct from a bad key: the key authenticates
    # (model listing works) but the project is not permitted to generate. The
    # two have completely different fixes, so they get different messages.
    if "free tier is not available" in lowered or (
        "permission_denied" in lowered and "billing" in lowered
    ):
        return (
            "My AI service refused the request: this Google Cloud project is not "
            "enabled for the Gemini API, so prose generation is unavailable. "
            "Enable billing at https://aistudio.google.com/billing, or switch the "
            "engine to the Deterministic Agent Graph — it computes and reports "
            "your plan without the language model."
        )
    if "permission_denied" in lowered or "403" in text:
        return (
            "My AI service denied this request (403). The API key authenticates but "
            "is not permitted to call this model. Try another model in the engine "
            "selector, or the Deterministic Agent Graph."
        )
    if "api key" in lowered or "api_key" in lowered or "unauthenticated" in lowered or "401" in text:
        return (
            "My AI service rejected the API key, so I cannot answer right now. "
            "Check GEMINI_API_KEY in .env.local."
        )
    if "quota" in lowered or "resource_exhausted" in lowered or "429" in text:
        return (
            "My AI service is rate-limited at the moment. Please wait a few seconds "
            "and ask again — I would rather wait than invent an answer."
        )
    # A 503 and a timeout need different advice: one clears on its own in
    # seconds, the other usually means the network or the host is the problem.
    if "high demand" in lowered or "unavailable" in lowered or "503" in text or "overloaded" in lowered:
        return (
            "My AI service is busy right now and turned the request away even "
            "after I retried. Ask again in a moment, or switch the engine to the "
            "Deterministic Agent Graph — your plan is computed either way."
        )
    if "deadline" in lowered or "timeout" in lowered:
        return (
            "I could not reach my AI service just now (the connection timed out). "
            "Your saved plan and data are safe — please try again."
        )
    if "not found" in lowered and "model" in lowered:
        return (
            f"The selected model is not available to this API key ({text[:120]}). "
            "Pick a different model in the engine selector."
        )
    return (
        "I hit an error talking to my AI service, so I stopped instead of guessing. "
        f"Technical detail: {text[:200]}"
    )


# --------------------------------------------------------------------------
# Vision
# --------------------------------------------------------------------------
def diagnose_image(
    image_data_url: str, question: str, instruction: str, model: str | None = None
) -> dict[str, Any]:
    """Run one grounded multimodal call over a leaf/crop photo."""
    types = _types()
    try:
        image_bytes, mime = decode_data_url(image_data_url)
    except ValueError as exc:
        return {"error": str(exc)}
    try:
        response = client().models.generate_content(
            model=model or config.GEMINI_VISION_MODEL,
            contents=[
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_bytes(data=image_bytes, mime_type=mime),
                        types.Part(text=question or "What is wrong with this plant?"),
                    ],
                )
            ],
            config=types.GenerateContentConfig(
                system_instruction=instruction, temperature=0.1
            ),
        )
    except GeminiNotConfigured as exc:
        return {"error": str(exc)}
    except Exception as exc:
        record_outcome(False, model or config.GEMINI_VISION_MODEL, f"{type(exc).__name__}: {exc}")
        return {"error": f"{type(exc).__name__}: {exc}"}
    record_outcome(True, model or config.GEMINI_VISION_MODEL)

    text = response_text(response)
    if not text:
        return {"error": "The vision model returned no description of the image."}
    return {
        "diagnosis": text,
        "model": model or config.GEMINI_VISION_MODEL,
        "image_bytes": len(image_bytes),
        "caveat": (
            "Visual assessment only — confirm with the pest knowledge base and a "
            "local DAE officer before applying any chemical."
        ),
    }

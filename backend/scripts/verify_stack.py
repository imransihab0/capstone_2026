"""Verify every layer of the Agrisense stack, honestly.

    cd backend && .venv/bin/python -m scripts.verify_stack

Checks each dependency in turn and prints a PASS / WARN / FAIL line with the
evidence behind it. A WARN means an optional component is down and the system
degrades as designed; a FAIL means something the project claims to do does not
work.

Written for the viva: "it works on my machine" is not a defense, but a command
that names which layer answered, how fast, and with what data is.
"""

from __future__ import annotations

import sys
import time
from typing import Any, Callable

PASS, WARN, FAIL = "PASS", "WARN", "FAIL"
_GLYPH = {PASS: "✓", WARN: "!", FAIL: "×"}

results: list[tuple[str, str, str]] = []


def check(name: str, fn: Callable[[], tuple[str, str]]) -> None:
    started = time.time()
    try:
        status, detail = fn()
    except Exception as exc:  # noqa: BLE001 — a failed check is a result, not a crash
        status, detail = FAIL, f"{type(exc).__name__}: {exc}"
    elapsed = (time.time() - started) * 1000
    results.append((name, status, detail))
    print(f"  {_GLYPH[status]} {name:<34} {detail}  ({elapsed:.0f} ms)")


# --------------------------------------------------------------------------
# Layer 1 — configuration
# --------------------------------------------------------------------------
def check_config() -> tuple[str, str]:
    from app import config

    missing = []
    if not config.GEMINI_API_KEY:
        missing.append("GEMINI_API_KEY")
    if not config.CONVEX_URL:
        missing.append("CONVEX_URL")
    if not config.CONVEX_DEPLOY_KEY:
        missing.append("CONVEX_DEPLOY_KEY")
    if missing:
        return WARN, f"not set: {', '.join(missing)} (see .env.example)"
    return PASS, "GEMINI_API_KEY, CONVEX_URL and CONVEX_DEPLOY_KEY all present"


# --------------------------------------------------------------------------
# Layer 2 — database
# --------------------------------------------------------------------------
def check_convex() -> tuple[str, str]:
    from app import config, convex_client

    if not config.CONVEX_ENABLED:
        return WARN, "Convex not configured; the SQLite mirror will serve instead"
    health = convex_client.health()
    if not health["connected"]:
        return FAIL, f"not reachable: {health.get('reason')}"
    tables = health.get("tables") or {}
    counts = ", ".join(f"{k}={int(v) if isinstance(v, float) else v}" for k, v in sorted(tables.items()))
    return PASS, f"connected to {config.CONVEX_URL} ({counts})"


def check_db_roundtrip() -> tuple[str, str]:
    """Write and read back every session-scoped record type."""
    from app import db

    session = "verify-stack-probe"
    db.init_db()
    db.reset_session(session)

    saved = db.save_profile(session, {"district": "Bogura", "farm_size_acres": 0.66})
    if saved.get("district") != "Bogura":
        return FAIL, f"profile write did not round-trip: {saved}"

    db.add_message(session, "user", "verification probe")
    if not any(m["content"] == "verification probe" for m in db.get_history(session)):
        return FAIL, "message write did not round-trip"

    db.save_plan(session, {"crop": "boro_rice", "calendar": []})
    if (db.get_plan(session) or {}).get("crop") != "boro_rice":
        return FAIL, "plan write did not round-trip"

    db.log_trace(session, "probe", "VerifyNode", "probe_tool", {}, {"ok": True}, 1.0, "success")
    if not any(t["tool"] == "probe_tool" for t in db.get_traces(session)):
        return FAIL, "trace write did not round-trip"

    db.reset_session(session)
    if db.get_profile(session):
        return FAIL, "reset_session left data behind"

    status = db.status()
    if status["degraded"]:
        return WARN, f"round-trip ok but served by the fallback: {status['last_error']}"
    return PASS, f"profile, messages, plan, trace and delete all round-trip via {status['active_store']}"


# --------------------------------------------------------------------------
# Layer 3 — knowledge base
# --------------------------------------------------------------------------
def check_kb() -> tuple[str, str]:
    from app.rag.store import kb_status

    status = kb_status()
    if not status["ready"]:
        return FAIL, f"empty — run `npm run ingest` ({status.get('reason', '')})"
    return PASS, f"{status['chunks']} chunks from {status['documents']} official documents"


def check_retrieval() -> tuple[str, str]:
    """Retrieval must surface the right document, not merely return rows."""
    from app.rag.store import search_knowledge_base

    probes = [
        ("urea dose per hectare for boro rice", ("fertilizer", "frg", "rice")),
        ("brown planthopper control in rice", ("pest", "plant_protection", "rice")),
        ("potato market price in Rajshahi", ("dam_prices_rajshahi",)),
    ]
    misses = []
    for query, expected in probes:
        result = search_knowledge_base(query, top_k=3)
        if "error" in result:
            return FAIL, result["error"]
        sources = " ".join(c.get("source") or "" for c in result["retrieved_chunks"]).lower()
        if not any(token in sources for token in expected):
            misses.append(query)
    if misses:
        return WARN, f"retrieved rows but not the expected document for: {'; '.join(misses)}"
    return PASS, f"{len(probes)}/{len(probes)} probes retrieved the expected source document"


# --------------------------------------------------------------------------
# Layer 4 — deterministic engines (the invariant that matters most)
# --------------------------------------------------------------------------
def check_arithmetic() -> tuple[str, str]:
    from app.tools import fairprice, finance, landarea

    # The district bigha variation: a ~50% dose error if it is ever lost.
    bogura = landarea.normalize_to_hectares(1, "bigha", district="Bogura")
    rajshahi = landarea.normalize_to_hectares(1, "bigha", district="Rajshahi")
    if abs(bogura - 0.133546) > 1e-5:
        return FAIL, f"standard bigha wrong: {bogura} ha (expected 0.133546)"
    if abs(rajshahi / bogura - 50 / 33) > 1e-3:
        return FAIL, f"district bigha variation lost: {rajshahi} vs {bogura}"

    # Delivery must be inside the unit price, or the ranking inverts.
    bag = fairprice.normalize_listing(
        {"id": "a", "product_type": "urea", "pack_size": 50, "pack_unit": "kg", "price": 1100}
    )
    scoop = fairprice.normalize_listing(
        {
            "id": "b", "product_type": "urea", "pack_size": 1, "pack_unit": "kg",
            "price": 25, "delivery_charge": 50,
        }
    )
    if not (bag["price_per_unit"] == 22.0 and scoop["price_per_unit"] == 75.0):
        return FAIL, f"unit pricing wrong: bag={bag['price_per_unit']} scoop={scoop['price_per_unit']}"

    # The financial engine must produce a complete, self-consistent projection.
    projection = finance.compute_financials(crop="boro_rice", area_acres=0.66)
    if "error" in projection:
        return FAIL, f"financial engine: {projection['error']}"
    for field in ("total_cost_bdt", "net_profit_bdt", "roi_pct"):
        if field not in projection:
            return FAIL, f"financial engine missing {field}"

    return PASS, (
        f"bigha 33/50 variation held, delivery folded into unit price, "
        f"projection complete (net {projection['net_profit_bdt']})"
    )


# --------------------------------------------------------------------------
# Layer 5 — live external grounding
# --------------------------------------------------------------------------
def check_weather() -> tuple[str, str]:
    from app.tools import weather

    geo = weather.geocode_location("Bogura, Bangladesh")
    if "error" in geo or geo.get("latitude") is None:
        return WARN, f"geocoding unavailable (offline?): {geo}"
    forecast = weather.get_weather_forecast(geo["latitude"], geo["longitude"], days=7)
    if "error" in forecast:
        return WARN, f"forecast unavailable: {forecast['error']}"
    return PASS, f"Open-Meteo live: Bogura at {geo['latitude']:.3f}, {geo['longitude']:.3f}"


def check_geospatial() -> tuple[str, str]:
    from app.tools import awdmap, soilmap

    soil = soilmap.lookup_soil_texture(24.85, 89.37)
    awd = awdmap.lookup_awd_suitability(24.85, 89.37, "boro")
    if "error" in soil:
        return FAIL, f"soil raster: {soil['error']}"
    if "error" in awd:
        return FAIL, f"AWD raster: {awd['error']}"
    return PASS, f"soil={soil.get('soil_type')} awd={awd.get('suitability', awd.get('class'))}"


# --------------------------------------------------------------------------
# Layer 6 — the agent
# --------------------------------------------------------------------------
def check_tool_surface() -> tuple[str, str]:
    from app.agent import gemini
    from app.agent import tools as T

    declarations = gemini.to_function_declarations(T.TOOL_SPECS)
    try:
        from google.genai import types

        types.Tool(function_declarations=declarations)
    except Exception as exc:  # noqa: BLE001
        return FAIL, f"the SDK rejected a tool declaration: {exc}"

    unwired = [
        name
        for name in T.tool_names()
        if "not wired to an implementation" in str(T.dispatch("probe", name, {}).get("error", ""))
    ]
    if unwired:
        return FAIL, f"declared but not implemented: {', '.join(unwired)}"

    if T.dispatch("probe", "definitely_not_a_tool", {}).get("error", "").find("Unknown tool") < 0:
        return FAIL, "an unknown tool was not refused"
    if T.dispatch("probe", "clear_farm_data", {}).get("status") != "confirmation_required":
        return FAIL, "destructive deletion did not demand confirmation"

    return PASS, f"{len(declarations)} tools declared, all wired, whitelist and confirm gate hold"


def check_graph_engine() -> tuple[str, str]:
    """The deterministic pipeline, which must work with or without an LLM."""
    from app import db
    from app.agent.graph import run_agent_graph

    session = "verify-graph-probe"
    db.reset_session(session)
    events = list(
        run_agent_graph(session, "I have 2 bigha in Bogura, boro rice this rabi, budget 30000 taka")
    )
    nodes = [e["node"] for e in events if e.get("type") == "status" and e.get("node")]
    finals = [e for e in events if e["type"] == "final"]
    tool_results = [e for e in events if e["type"] == "tool_result"]
    failed = [e["tool"] for e in tool_results if e.get("outcome") == "error"]
    db.reset_session(session)

    if not finals:
        return FAIL, "the graph produced no terminal event"
    if len(finals) > 1:
        return FAIL, f"the graph produced {len(finals)} terminal events; exactly one is required"
    if "DeterministicMathNode" not in nodes:
        return FAIL, f"costing node never ran; nodes were {nodes}"

    note = f"{len(nodes)} nodes, {len(tool_results)} tool calls"
    if failed:
        return WARN, f"{note}, but these failed: {', '.join(sorted(set(failed)))}"
    return PASS, f"{note}, stop_reason={finals[0].get('stop_reason')}"


def check_llm() -> tuple[str, str]:
    """One real round-trip to Gemini, with a tool it must actually call."""
    from app import config
    from app.agent import gemini
    from app.agent import tools as T

    if not config.GEMINI_API_KEY:
        return WARN, "GEMINI_API_KEY not set; the agent declines to answer by design"

    calls: list[str] = []

    def dispatch(name: str, args: dict) -> Any:
        calls.append(name)
        return T.dispatch("verify-llm-probe", name, args)

    types = gemini._types()
    contents = [
        types.Content(
            role="user",
            parts=[
                types.Part(
                    text="Convert 2 bigha in Bogura district to hectares. Use your tools."
                )
            ],
        )
    ]
    final = None
    for event in gemini.run_turn(
        system_instruction=(
            "You are a test harness. Use convert_land_area for any land unit "
            "conversion. Never calculate it yourself. Answer in one short line."
        ),
        contents=contents,
        function_declarations=gemini.to_function_declarations(T.TOOL_SPECS),
        dispatch=dispatch,
        max_iterations=4,
    ):
        if event["type"] == "final":
            final = event

    if final is None:
        return FAIL, "the turn produced no terminal event"
    if final.get("stop_reason") == "api_error":
        return FAIL, f"Gemini call failed: {final.get('error')}"
    if "convert_land_area" not in calls:
        return WARN, (
            f"Gemini answered but did not call convert_land_area (called: {calls or 'nothing'}) — "
            "the deterministic graph engine enforces grounding structurally"
        )
    answer = (final.get("content") or "").strip().replace("\n", " ")
    return PASS, f"tool-calling verified ({'->'.join(calls)}): \"{answer[:90]}\""


# --------------------------------------------------------------------------
# Layer 7 — ML microservice (optional)
# --------------------------------------------------------------------------
def check_ml() -> tuple[str, str]:
    from app.tools import mlservice

    health = mlservice.health()
    if not health["reachable"]:
        return WARN, f"offline at {health['url']} — the agent reports this rather than guessing"
    prediction = mlservice.predict_crop_suitability()
    if "error" in prediction:
        return WARN, f"reachable but inference failed: {prediction.get('message')}"
    top = (prediction.get("top_crop") or {}).get("crop_name", "?")
    return PASS, f"reachable; top crop for default soil/climate = {top}"


def main() -> int:
    print("\nAgrisense — stack verification")
    print("SE-331 Capstone, Daffodil International University, Group 17")
    print("=" * 74)

    print("\nConfiguration")
    check("environment", check_config)

    print("\nData layer")
    check("convex connection", check_convex)
    check("database round-trip", check_db_roundtrip)

    print("\nKnowledge base")
    check("corpus ingested", check_kb)
    check("retrieval quality", check_retrieval)

    print("\nDeterministic engines")
    check("zero-LLM arithmetic", check_arithmetic)

    print("\nLive grounding")
    check("weather + geocoding", check_weather)
    check("soil / AWD rasters", check_geospatial)

    print("\nAgent")
    check("tool whitelist", check_tool_surface)
    check("deterministic graph", check_graph_engine)
    check("gemini tool-calling", check_llm)

    print("\nML inference")
    check("microservice", check_ml)

    passed = sum(1 for _, status, _ in results if status == PASS)
    warned = sum(1 for _, status, _ in results if status == WARN)
    failed = sum(1 for _, status, _ in results if status == FAIL)

    print("\n" + "=" * 74)
    print(f"{passed} passed · {warned} warnings · {failed} failed")
    if failed:
        print("\nFailures:")
        for name, status, detail in results:
            if status == FAIL:
                print(f"  × {name}: {detail}")
    print()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

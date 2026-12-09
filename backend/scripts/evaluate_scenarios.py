"""The capstone evaluation suite.

    cd backend && .venv/bin/python -m scripts.evaluate_scenarios

Runs the project's required test scenarios end to end against the real
engines, and asserts the behaviour each one exists to demonstrate. Unlike the
unit tests, these exercise whole paths — intake through costing through
calendar — so they catch the integration failures that component tests cannot.

Each scenario prints PASS or FAIL with the evidence, and the process exits
non-zero if any scenario fails, so it can gate CI.
"""

from __future__ import annotations

import sys
import time
from typing import Any, Callable

from app import db
from app.agent import intake
from app.agent import tools as T
from app.agent.graph import run_agent_graph
from app.tools import fairprice, fertilizer, finance, landarea

#: Latency ceiling for a full deterministic turn. Live API calls (geocoding,
#: forecast) dominate it, so the budget is generous but real.
TURN_BUDGET_MS = 30_000

_results: list[tuple[str, bool, str]] = []


def scenario(name: str, fn: Callable[[], tuple[bool, str]]) -> None:
    print(f"\n▶ {name}")
    started = time.time()
    try:
        ok, detail = fn()
    except Exception as exc:  # noqa: BLE001 — a crashed scenario is a failed one
        ok, detail = False, f"{type(exc).__name__}: {exc}"
    elapsed = (time.time() - started) * 1000
    _results.append((name, ok, detail))
    print(f"   {'PASS' if ok else 'FAIL'} · {elapsed:.0f} ms")
    for line in detail.splitlines():
        print(f"        {line}")


# --------------------------------------------------------------------------
# 1. Happy path: a complete costed season plan
# --------------------------------------------------------------------------
def s1_happy_path() -> tuple[bool, str]:
    """A full brief must produce costing, a dated calendar, and citations."""
    session = "eval-s1"
    db.reset_session(session)
    started = time.time()
    events = list(
        run_agent_graph(
            session,
            "I have 2 bigha in Bogura, boro rice this rabi season, budget 30000 taka.",
        )
    )
    elapsed_ms = (time.time() - started) * 1000

    nodes = {e.get("node") for e in events if e.get("node")}
    results = {e["tool"]: e for e in events if e["type"] == "tool_result"}
    final = next((e for e in events if e["type"] == "final"), None)
    plan = db.get_plan(session)
    db.reset_session(session)

    problems = []
    if final is None:
        problems.append("no terminal event")
    if "compute_financials" not in results:
        problems.append("no costing was performed")
    if "generate_season_plan" not in results:
        problems.append("no calendar was generated")
    if not plan or not plan.get("stages"):
        problems.append("the plan was not persisted with its stages")
    if "search_knowledge_base" not in results:
        problems.append("the knowledge base was never consulted")
    if elapsed_ms > TURN_BUDGET_MS:
        problems.append(f"turn took {elapsed_ms:.0f} ms (budget {TURN_BUDGET_MS})")

    projection = (results.get("compute_financials") or {}).get("result") or {}
    detail = (
        f"nodes: {len(nodes)} | tool calls: {len(results)} | {elapsed_ms:.0f} ms\n"
        f"net profit {projection.get('net_profit_bdt')} BDT, "
        f"ROI {projection.get('roi_pct')}%, "
        f"{len((plan or {}).get('stages', []))} calendar stages"
    )
    if problems:
        return False, detail + "\n" + "; ".join(problems)
    return True, detail


# --------------------------------------------------------------------------
# 2. Parameter interrogation: an incomplete brief must ask, not assume
# --------------------------------------------------------------------------
def s2_interrogation() -> tuple[bool, str]:
    """The failure mode this guards: inventing a plot size to keep going."""
    session = "eval-s2"
    db.reset_session(session)
    events = list(run_agent_graph(session, "I want to grow something"))
    final = next((e for e in events if e["type"] == "final"), None)
    costed = [e for e in events if e["type"] == "tool_result" and e["tool"] == "compute_financials"]
    db.reset_session(session)

    if final is None:
        return False, "no terminal event"
    if final.get("stop_reason") != "clarification_required":
        return False, f"expected a clarification, got stop_reason={final.get('stop_reason')}"
    if costed:
        return False, "costed a plan despite not knowing the plot size"

    missing = final.get("missing_fields") or []
    if "location" not in missing or "area" not in missing:
        return False, f"did not ask for the critical fields (asked: {missing})"
    return True, (
        f"asked for {missing} in one message and computed nothing\n"
        f"message: {final['content'].splitlines()[0]}"
    )


# --------------------------------------------------------------------------
# 3. Budget variance: an over-budget basket must find cheaper swaps
# --------------------------------------------------------------------------
def s3_budget_variance() -> tuple[bool, str]:
    basket = [
        {
            "id": "scoop", "product_type": "urea", "product_name": "Urea loose",
            "pack_size": 1, "pack_unit": "kg", "price": 40, "quantity_packs": 100,
        }
    ]
    catalog = [
        {
            "id": "bag", "product_type": "urea", "product_name": "Urea 50kg bag",
            "brand": "BCIC", "pack_size": 50, "pack_unit": "kg", "price": 1100,
        }
    ]
    result = fairprice.evaluate_basket(basket, budget_bdt=2500, catalog=catalog)

    if result["within_budget"]:
        return False, "a 4,000 BDT basket was judged to fit a 2,500 BDT budget"
    swaps = result.get("cheaper_alternatives") or []
    if not swaps:
        return False, "over budget but no cheaper alternative was found"
    swap = swaps[0]
    if not result.get("fits_after_swaps"):
        return False, "the proposed swap does not actually bring it within budget"
    return True, (
        f"basket {result['total_cost']} BDT vs budget {result['budget_bdt']} "
        f"(short {abs(result['variance_bdt'])})\n"
        f"swap: {swap['replace']} -> {swap['with']} × {swap['packs_needed']} packs, "
        f"saves {swap['savings_bdt']} BDT, revised total {result['revised_total']}"
    )


# --------------------------------------------------------------------------
# 4. Price anomaly: both tails must be flagged
# --------------------------------------------------------------------------
def s4_price_anomaly() -> tuple[bool, str]:
    """The cheapest offer must not be recommended when it is implausibly cheap."""
    offers = [
        {"id": "fair", "product_type": "urea", "pack_size": 50, "pack_unit": "kg", "price": 1100},
        {"id": "high", "product_type": "urea", "pack_size": 10, "pack_unit": "kg",
         "price": 260, "delivery_charge": 40},
        {"id": "fake", "product_type": "urea", "pack_size": 50, "pack_unit": "kg", "price": 520},
    ]
    result = fairprice.compare_listings(offers)
    status = {row["id"]: row["price_status"] for row in result["ranked_listings"]}

    problems = []
    if status.get("fake") != "suspiciously_low":
        problems.append(f"half-price bag flagged as {status.get('fake')}")
    if status.get("high") != "overpriced":
        problems.append(f"small pack flagged as {status.get('high')}")
    if result["cheapest_by_unit_price"] != "fake":
        problems.append("the cheapest offer was misidentified")
    if result["recommended"] != "fair":
        problems.append(f"recommended {result['recommended']} rather than the fair offer")

    detail = (
        f"median {result['benchmark_medians']['kg']} BDT/kg; "
        f"statuses {status}; cheapest={result['cheapest_by_unit_price']}, "
        f"recommended={result['recommended']}"
    )
    return (not problems), detail + ("\n" + "; ".join(problems) if problems else "")


# --------------------------------------------------------------------------
# 5. Security guardrail: the whitelist and the confirmation gate
# --------------------------------------------------------------------------
def s5_guardrails() -> tuple[bool, str]:
    problems = []

    unknown = T.dispatch("eval-s5", "read_file", {"path": "/etc/passwd"})
    if "Unknown tool" not in str(unknown.get("error", "")):
        problems.append("an unlisted tool was not refused")

    destructive = T.dispatch("eval-s5", "clear_farm_data", {"confirmed": False})
    if destructive.get("status") != "confirmation_required":
        problems.append("deletion proceeded without explicit confirmation")

    invented = T.dispatch(
        "eval-s5", "convert_land_area", {"amount": 1, "unit": "bigha", "exploit": "x"}
    )
    if "ignored_parameters" not in invented:
        problems.append("an invented parameter was neither dropped nor reported")

    write_tools = T.WRITE_TOOLS
    arithmetic = {
        "convert_land_area", "scale_official_rate", "compare_input_offers",
        "cost_input_basket", "compute_financials", "compute_fertilizer_requirement",
    }
    if arithmetic & write_tools:
        problems.append("an arithmetic tool is marked as state-mutating")

    detail = (
        f"{len(T.tool_names())} tools whitelisted, {len(write_tools)} of them write; "
        "unlisted tool refused, deletion gated, invented parameter reported"
    )
    return (not problems), detail + ("\n" + "; ".join(problems) if problems else "")


# --------------------------------------------------------------------------
# 6. Zero LLM arithmetic: the district bigha, end to end
# --------------------------------------------------------------------------
def s6_district_arithmetic() -> tuple[bool, str]:
    """The project's signature calculation, across every layer that touches it."""
    problems = []

    parsed_bogura = intake.extract("2 bigha in Bogura")
    parsed_rajshahi = intake.extract("2 bigha in Rajshahi")
    acres_bogura = parsed_bogura["area"]["area_acres"]
    acres_rajshahi = parsed_rajshahi["area"]["area_acres"]
    if abs(acres_bogura - 0.66) > 0.01:
        problems.append(f"intake read 2 bigha in Bogura as {acres_bogura} acre")
    if abs(acres_rajshahi - 1.0) > 0.02:
        problems.append(f"intake read 2 bigha in Rajshahi as {acres_rajshahi} acre")

    dose_bogura = fertilizer.compute_fertilizer_requirement(
        "boro_rice", 2, "bigha", district="Bogura", product="urea"
    )["requirements"][0]["total_kg"]
    dose_rajshahi = fertilizer.compute_fertilizer_requirement(
        "boro_rice", 2, "bigha", district="Rajshahi", product="urea"
    )["requirements"][0]["total_kg"]
    if abs(dose_rajshahi / dose_bogura - 50 / 33) > 0.01:
        problems.append("the dose did not scale with the district bigha")

    cost_bogura = finance.compute_financials("boro_rice", acres_bogura)["total_cost_bdt"]
    cost_rajshahi = finance.compute_financials("boro_rice", acres_rajshahi)["total_cost_bdt"]
    if cost_rajshahi <= cost_bogura:
        problems.append("costing did not follow the larger area")

    hectares = landarea.normalize_to_hectares(2, "bigha", district="Bogura")
    if abs(hectares - 0.267093) > 1e-5:
        problems.append(f"2 bigha normalised to {hectares} ha")

    detail = (
        f"2 bigha = {acres_bogura} acre in Bogura vs {acres_rajshahi} acre in Rajshahi\n"
        f"urea {dose_bogura} kg vs {dose_rajshahi} kg · "
        f"cost {cost_bogura} vs {cost_rajshahi} BDT — all computed, none guessed"
    )
    return (not problems), detail + ("\n" + "; ".join(problems) if problems else "")


# --------------------------------------------------------------------------
# 7. Traceability: every answer leaves an audit trail
# --------------------------------------------------------------------------
def s7_traceability() -> tuple[bool, str]:
    session = "eval-s7"
    db.reset_session(session)
    list(run_agent_graph(session, "2 bigha in Bogura, boro rice, rabi"))
    traces = db.get_traces(session, limit=100)
    db.reset_session(session)

    if not traces:
        return False, "the turn produced no audit trail"
    turns = {t["turnId"] for t in traces}
    if len(turns) != 1:
        return False, f"one question produced {len(turns)} turn ids"
    missing = [t for t in traces if not t.get("params") or t.get("latencyMs") is None]
    if missing:
        return False, f"{len(missing)} trace rows lack arguments or latency"
    nodes = sorted({t["node"] for t in traces})
    return True, (
        f"{len(traces)} calls logged under one turn id, every row carrying its "
        f"arguments, result and latency\nnodes: {', '.join(nodes)}"
    )


def main() -> int:
    print("=" * 74)
    print("Agrisense — capstone evaluation suite")
    print("SE-331 Software Engineering Design Capstone, DIU, Group 17")
    print("=" * 74)

    db.init_db()
    scenario("1. Happy path — complete costed season plan", s1_happy_path)
    scenario("2. Parameter interrogation — incomplete brief", s2_interrogation)
    scenario("3. Budget variance — cheaper alternatives", s3_budget_variance)
    scenario("4. Price anomaly — both tails flagged", s4_price_anomaly)
    scenario("5. Security guardrails — whitelist and confirmation", s5_guardrails)
    scenario("6. Zero LLM arithmetic — the district bigha", s6_district_arithmetic)
    scenario("7. Traceability — the audit trail", s7_traceability)

    passed = sum(1 for _, ok, _ in _results if ok)
    failed = len(_results) - passed
    print("\n" + "=" * 74)
    print(f"{passed}/{len(_results)} scenarios passed")
    if failed:
        print("\nFailed:")
        for name, ok, detail in _results:
            if not ok:
                print(f"  × {name}: {detail.splitlines()[-1]}")
    print()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

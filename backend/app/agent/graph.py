"""The Agrisense Agent Graph — a deterministic, auditable pipeline.

An unbounded ReAct loop is the usual way to build an agent, and it is also the
usual way to get a hallucinated fertilizer dose: the model decides whether to
check the weather, whether to look up the official rate, and whether to do the
arithmetic itself. Any one of those decisions can go wrong silently.

This engine removes the decision. Grounding runs as a fixed directed acyclic
graph, in code, in a guaranteed order, and the language model is called exactly
once — at the end, with the tool surface *removed* — purely to put the gathered
facts into the farmer's own language.

    [VisionNode]            (only when a photo is attached)
          |
    [IntakeNode]            deterministic field extraction + persistent memory
          |
          +---- missing critical fields ----> [ClarificationNode] -> stop
          |
    [GeoAndSoilNode]        Open-Meteo geocoding, SRDI soil raster, BRRI AWD raster
          |
    [LiveWeatherNode]       Open-Meteo 14-day forecast
          |
    [AgronomyRAGNode]       vector search over the official corpus
          |
    [SuitabilityNode]       trained ML models rank candidate crops
          |
    [DeterministicMathNode] Python financial engine, per candidate crop
          |
    [SeasonPlanNode]        validated dated calendar for the chosen crop
          |
    [PestRiskNode]          growth stage x live weather
          |
    [AlertsNode]            saved plan vs forecast
          |
    [SynthesisNode]         LLM renders the state. No tools. No new facts.

Every node emits the same ``tool_call`` / ``tool_result`` trace events as the
ReAct loop, so the client renders both engines identically and an examiner can
run the same question through each and compare.
"""

from __future__ import annotations

import json
import time
from typing import Any, Iterator

from .. import db, state
from ..rag import store
from ..tools import (
    alerts,
    awdmap,
    fertilizer,
    finance,
    mlservice,
    pest,
    season_plan,
    soilmap,
    weather,
)
from . import gemini, intake
from .loop import new_turn_id
from .prompts import build_synthesis_prompt

#: Candidate crops considered when the farmer has not named one. Ranked by the
#: financial engine, not by the model.
_MAX_CANDIDATES = 3


class GraphState:
    """Everything the graph has established, and nothing it has not.

    The synthesis prompt is built strictly from this object. If a fact is not
    here, the model has not been given it — which is what makes "do not invent
    anything" an enforceable instruction rather than a hopeful one.
    """

    def __init__(self, session_id: str, message: str):
        self.session_id = session_id
        self.message = message
        self.turn_id = new_turn_id()
        self.profile: dict[str, Any] = {}
        self.newly_found: dict[str, Any] = {}
        self.vision: dict[str, Any] | None = None
        self.geo: dict[str, Any] | None = None
        self.soil: dict[str, Any] | None = None
        self.awd: dict[str, Any] | None = None
        self.weather: dict[str, Any] | None = None
        self.rag_chunks: list[dict[str, Any]] = []
        self.ml_suitability: dict[str, Any] | None = None
        self.financials: list[dict[str, Any]] = []
        self.season_plan: dict[str, Any] | None = None
        self.fertilizer: dict[str, Any] | None = None
        self.pest_risk: dict[str, Any] | None = None
        self.alerts: dict[str, Any] | None = None
        self.nodes_run: list[str] = []
        #: Directives for the synthesis model: imperative, and never shown to
        #: the farmer. "do not state a dose" is a constraint on the renderer.
        self.notes: list[str] = []
        #: The same gaps written for the farmer. Kept separate because the two
        #: audiences need different sentences: leaking the model's imperatives
        #: into the chat reads as a leaked prompt, and dropping them from the
        #: model's bundle would remove the guardrail. So every gap is recorded
        #: twice, once for each reader.
        self.limits: list[str] = []

    def note(self, directive: str, limitation: str | None = None) -> None:
        """Record a gap for the model and, optionally, for the farmer."""
        self.notes.append(directive)
        if limitation:
            self.limits.append(limitation)

    def as_evidence(self) -> dict[str, Any]:
        """The grounded facts, as handed to the synthesis node."""
        return {
            "farm_profile": self.profile,
            "newly_learned_this_turn": self.newly_found,
            "photo_assessment": self.vision,
            "geocoding": self.geo,
            "soil_map": self.soil,
            "awd_water_saving_map": self.awd,
            "live_weather_forecast": self.weather,
            "knowledge_base_excerpts": self.rag_chunks,
            "ml_crop_suitability": self.ml_suitability,
            "financial_projections": self.financials,
            "season_calendar": self.season_plan,
            "fertilizer_requirement": self.fertilizer,
            "pest_and_disease_risk": self.pest_risk,
            "weather_alerts": self.alerts,
            "nodes_executed": self.nodes_run,
            "limitations": self.notes,
        }


def run_agent_graph(
    session_id: str,
    user_message: str,
    image_data_url: str | None = None,
    *,
    record_user_message: bool = True,
) -> Iterator[dict[str, Any]]:
    """Execute the graph, yielding the same event shape as the ReAct loop.

    ``record_user_message`` is False when the ReAct loop has already stored the
    farmer's message and is falling back to this engine — otherwise the same
    question would be written to history twice.
    """
    gs = GraphState(session_id, user_message or "")

    # ---------------- VisionNode ----------------
    if image_data_url:
        yield from _node_banner(gs, "VisionNode", "Inspecting the photo you sent")
        from ..tools import vision as vision_tool

        for event in _run_step(
            gs, "VisionNode", "vision.diagnose_leaf",
            {"note": gs.message[:160]},
            lambda: vision_tool.diagnose_leaf(image_data_url, gs.message),
        ):
            yield event
            if event["type"] == "tool_result":
                gs.vision = event["result"]
        if gs.vision and "error" not in gs.vision:
            gs.message += f"\n\n[photo assessment: {gs.vision.get('diagnosis', '')}]"

    # ---------------- IntakeNode ----------------
    yield from _node_banner(gs, "IntakeNode", "Reading your message and farm memory")
    stored = db.get_profile(session_id)
    gs.profile, gs.newly_found = intake.merge_profile(stored, gs.message)
    if record_user_message:
        db.add_message(session_id, "user", gs.message)
    if gs.newly_found:
        # Persist immediately: memory must survive a dropped connection.
        gs.profile = db.save_profile(session_id, _persistable(gs.newly_found))
        gs.profile, _ = intake.merge_profile(gs.profile, gs.message)
    yield {
        "type": "tool_result",
        "tool": "intake.extract",
        "node": "IntakeNode",
        "params": {"message": gs.message[:200]},
        "ms": 0.0,
        "outcome": "success",
        "result": {
            "extracted_this_turn": gs.newly_found,
            "profile_after_merge": gs.profile,
            "missing_critical_fields": intake.missing_critical(gs.profile),
            "method": "deterministic regex + district gazetteer (no LLM parsing)",
        },
    }

    # ---------------- ClarificationNode ----------------
    missing = intake.missing_critical(gs.profile)
    if missing:
        yield from _node_banner(gs, "ClarificationNode", "Need a few details first")
        text = _clarification_text(missing, gs.message)
        db.add_message(session_id, "assistant", text)
        yield {
            "type": "final",
            "content": text,
            "stop_reason": "clarification_required",
            "missing_fields": missing,
            "turn_id": gs.turn_id,
        }
        return

    district = gs.profile.get("district") or gs.profile.get("location")
    area_acres = float(gs.profile.get("farm_size_acres") or 0) or None

    # ---------------- GeoAndSoilNode ----------------
    yield from _node_banner(gs, "GeoAndSoilNode", f"Locating {district} and reading its soil")
    for event in _run_step(
        gs, "GeoAndSoilNode", "geocode_location", {"location_name": f"{district}, Bangladesh"},
        lambda: weather.geocode_location(f"{district}, Bangladesh"),
    ):
        yield event
        if event["type"] == "tool_result":
            gs.geo = event["result"]

    lat = (gs.geo or {}).get("latitude")
    lon = (gs.geo or {}).get("longitude")

    if lat is None or lon is None:
        gs.note(
            f"Could not geocode '{district}', so soil, AWD and live weather are "
            "unavailable this turn. Say so plainly and do not estimate them.",
            f"I could not find '{district}' on the map, so soil type, water-saving "
            "suitability and live weather are missing from this plan.",
        )
    else:
        for event in _run_step(
            gs, "GeoAndSoilNode", "lookup_soil_texture", {"latitude": lat, "longitude": lon},
            lambda: soilmap.lookup_soil_texture(lat, lon),
        ):
            yield event
            if event["type"] == "tool_result":
                gs.soil = event["result"]

        # The farmer's own word about their soil outranks the map.
        if gs.profile.get("soil_type"):
            gs.note(
                f"The farmer stated their soil is '{gs.profile['soil_type']}'. Use "
                "that. The soil map is background only; never correct them.",
            )
        elif gs.soil and "error" not in gs.soil:
            mapped = gs.soil.get("soil_type")
            if mapped:
                gs.profile["soil_type"] = mapped
                db.save_profile(session_id, {"soil_type": mapped})

        season = gs.profile.get("target_season") or "boro"
        for event in _run_step(
            gs, "GeoAndSoilNode", "lookup_awd_suitability",
            {"latitude": lat, "longitude": lon, "season": season},
            lambda: awdmap.lookup_awd_suitability(lat, lon, season),
        ):
            yield event
            if event["type"] == "tool_result":
                gs.awd = event["result"]

        # ---------------- LiveWeatherNode ----------------
        yield from _node_banner(gs, "LiveWeatherNode", "Pulling the live 14-day forecast")
        for event in _run_step(
            gs, "LiveWeatherNode", "get_weather_forecast",
            {"latitude": lat, "longitude": lon, "days": 14},
            lambda: weather.get_weather_forecast(lat, lon, days=14),
        ):
            yield event
            if event["type"] == "tool_result":
                gs.weather = event["result"]

    # ---------------- AgronomyRAGNode ----------------
    yield from _node_banner(gs, "AgronomyRAGNode", "Searching the official agronomy corpus")
    for query in _rag_queries(gs):
        for event in _run_step(
            gs, "AgronomyRAGNode", "search_knowledge_base", {"query": query, "top_k": 3},
            lambda q=query: store.search_knowledge_base(q, top_k=3),
        ):
            yield event
            if event["type"] == "tool_result":
                chunks = (event["result"] or {}).get("retrieved_chunks") or []
                gs.rag_chunks.extend(chunks)
    if not gs.rag_chunks:
        gs.note(
            "The knowledge base returned nothing. Do not state a fertilizer dose "
            "or agronomic rule this turn; tell the farmer the corpus is "
            "unavailable (run: python -m app.rag.ingest).",
            "My document library did not load this turn, so I have not quoted a "
            "fertilizer dose or an agronomic rule.",
        )

    # ---------------- SuitabilityNode ----------------
    climate = _climate_summary(gs.weather)
    yield from _node_banner(gs, "SuitabilityNode", "Ranking crops with the trained ML models")
    ml_args = {
        "soil_ph": gs.profile.get("soil_ph", 6.5),
        "temperature": climate.get("avg_temp_c", 25.0),
        "humidity": climate.get("avg_humidity_pct", 78.0),
        "rainfall": climate.get("total_rain_mm", 120.0),
    }
    for event in _run_step(
        gs, "SuitabilityNode", "predict_crop_suitability", ml_args,
        lambda: mlservice.predict_crop_suitability(**ml_args),
    ):
        yield event
        if event["type"] == "tool_result":
            gs.ml_suitability = event["result"]
    if gs.ml_suitability and "error" in gs.ml_suitability:
        gs.note(
            "The ML suitability service is offline, so crop ranking this turn "
            "comes from the financial engine only. Say so if you rank crops.",
            "The crop-suitability model is offline, so the ranking below comes "
            "from the costing engine alone.",
        )

    # ---------------- DeterministicMathNode ----------------
    candidates = _candidate_crops(gs)
    yield from _node_banner(
        gs, "DeterministicMathNode",
        f"Costing {len(candidates)} crop option(s) in the financial engine",
    )
    if area_acres:
        for crop in candidates:
            args = {
                "crop": crop,
                "area_acres": area_acres,
                "budget_bdt": gs.profile.get("budget_bdt"),
            }
            for event in _run_step(
                gs, "DeterministicMathNode", "compute_financials", args,
                lambda a=args: finance.compute_financials(**a),
            ):
                yield event
                if event["type"] == "tool_result":
                    result = event["result"]
                    if isinstance(result, dict) and "error" not in result:
                        gs.financials.append(result)
    else:
        gs.note(
            "No plot size available, so no costing was performed.",
            "You have not told me your plot size yet, so I could not cost the "
            "season.",
        )

    # ---------------- SeasonPlanNode ----------------
    chosen = _chosen_crop(gs, candidates)
    if chosen:
        yield from _node_banner(gs, "SeasonPlanNode", f"Building the dated calendar for {chosen}")
        plan_args = {
            "crop": chosen,
            "area_acres": area_acres,
            "soil_type": gs.profile.get("soil_type"),
        }
        for event in _run_step(
            gs, "SeasonPlanNode", "generate_season_plan", plan_args,
            lambda: season_plan.generate_season_plan(**plan_args),
        ):
            yield event
            if event["type"] == "tool_result":
                result = event["result"]
                if isinstance(result, dict) and "error" not in result:
                    gs.season_plan = result
                    db.save_plan(session_id, result)

        # ---------------- FertilizerNode ----------------
        # Runs whenever a crop is settled, not only when asked: the dose is
        # part of a complete plan, and computing it here means the answer is
        # already grounded if the farmer asks next turn.
        if area_acres:
            yield from _node_banner(
                gs, "FertilizerNode", f"Scaling the published dose for {chosen}"
            )
            stated = gs.profile.get("area") or {}
            fert_args = {
                "crop": chosen,
                "area_amount": stated.get("amount", area_acres),
                "area_unit": stated.get("unit", "acre"),
                "district": district,
            }
            for event in _run_step(
                gs, "FertilizerNode", "compute_fertilizer_requirement", fert_args,
                lambda: fertilizer.compute_fertilizer_requirement(**fert_args),
            ):
                yield event
                if event["type"] == "tool_result":
                    result = event["result"]
                    if isinstance(result, dict) and "error" not in result:
                        gs.fertilizer = result
                    else:
                        gs.note(
                            f"No published fertilizer dose is available for {chosen}; "
                            "do not state one.",
                            f"I have no published fertilizer dose for {chosen}, so "
                            "none is shown.",
                        )

        # ---------------- PestRiskNode ----------------
        yield from _node_banner(gs, "PestRiskNode", "Scoring pest risk against the live weather")
        pest_args = {
            "crop": chosen,
            "growth_stage": _current_stage(gs.season_plan),
            "temp_c": climate.get("avg_temp_c"),
            # Open-Meteo's daily endpoint returns no humidity. Rain probability
            # is NOT humidity -- feeding 1.3% "humidity" into the scorer would
            # be a unit error dressed as data -- so the field is left unset and
            # recent_rain_mm carries the moisture signal instead.
            "humidity_pct": climate.get("avg_humidity_pct"),
            "recent_rain_mm": climate.get("total_rain_mm"),
            "area_acres": area_acres,
        }
        for event in _run_step(
            gs, "PestRiskNode", "assess_pest_risk", pest_args,
            lambda: pest.assess_pest_risk(**pest_args),
        ):
            yield event
            if event["type"] == "tool_result":
                gs.pest_risk = event["result"]

        # ---------------- AlertsNode ----------------
        yield from _node_banner(gs, "AlertsNode", "Checking the saved plan against the forecast")
        for event in _run_step(
            gs, "AlertsNode", "check_weather_alerts", {},
            lambda: alerts.check_weather_alerts(session_id),
        ):
            yield event
            if event["type"] == "tool_result":
                gs.alerts = event["result"]

    # ---------------- SynthesisNode ----------------
    yield from _node_banner(gs, "SynthesisNode", "Writing your answer from the gathered evidence")
    yield from _synthesize(gs)


# --------------------------------------------------------------------------
# Node plumbing
# --------------------------------------------------------------------------
def _node_banner(gs: GraphState, node: str, text: str) -> Iterator[dict[str, Any]]:
    gs.nodes_run.append(node)
    yield {"type": "status", "text": f"[{node}] {text}…", "node": node}


def _run_step(gs: GraphState, node: str, tool: str, params: dict, call) -> Iterator[dict[str, Any]]:
    """Run one grounding call, emitting the trace pair and persisting it."""
    yield {"type": "tool_call", "tool": tool, "params": params, "node": node}
    started = time.time()
    try:
        result = call()
    except Exception as exc:  # noqa: BLE001 — a dead node must not kill the turn
        result = {"error": f"{type(exc).__name__}: {exc}"}
    latency = round((time.time() - started) * 1000, 2)
    outcome = "error" if isinstance(result, dict) and "error" in result else "success"
    db.log_trace(gs.session_id, gs.turn_id, node, tool, params, result, latency, outcome)
    yield {
        "type": "tool_result",
        "tool": tool,
        "params": params,
        "ms": latency,
        "result": result,
        "outcome": outcome,
        "node": node,
    }


def _persistable(found: dict[str, Any]) -> dict[str, Any]:
    """Drop the nested area object; Convex stores the scalar acreage."""
    return {k: v for k, v in found.items() if k != "area"}


def _clarification_text(missing: list[str], message: str) -> str:
    """Ask for every missing field at once, in the farmer's language.

    One message, not one question per turn: a farmer on a 2G connection should
    not pay three round-trips to be asked three things.
    """
    bengali = intake.is_bengali(message)
    lang = "bn" if bengali else "en"
    questions = [
        intake.FIELD_QUESTIONS[field][lang]
        for field in missing
        if field in intake.FIELD_QUESTIONS
    ]
    if bengali:
        lead = "পরিকল্পনা বানাতে আর অল্প কিছু জানা দরকার:"
        tail = "একসাথে উত্তর দিলেই হবে — যেমন: “বগুড়ায় ২ বিঘা, রবি মৌসুম”।"
    else:
        lead = "I need a little more to build your plan:"
        tail = 'You can answer in one line — for example: "2 bigha in Bogura, Rabi season".'
    bullets = "\n".join(f"• {q}" for q in questions)
    return f"{lead}\n{bullets}\n\n{tail}"


def _rag_queries(gs: GraphState) -> list[str]:
    """Build the retrieval queries from established facts only."""
    crop = gs.profile.get("target_crop")
    soil = gs.profile.get("soil_type")
    district = gs.profile.get("district") or ""
    season = gs.profile.get("target_season") or ""
    queries = []
    if crop:
        queries.append(f"{crop.replace('_', ' ')} fertilizer dose per hectare FRG")
        queries.append(f"{crop.replace('_', ' ')} cultivation sowing window {season}")
    else:
        queries.append(f"suitable crops for {season or 'this season'} {soil or ''} soil".strip())
    if district:
        queries.append(f"{district} market price")
    # The farmer's literal question, so their actual concern is also retrieved.
    text = (gs.message or "").strip()
    if len(text) > 8:
        queries.append(text[:180])
    seen, unique = set(), []
    for query in queries:
        key = query.lower()
        if key not in seen:
            seen.add(key)
            unique.append(query)
    return unique[:4]


def _climate_summary(forecast: dict[str, Any] | None) -> dict[str, Any]:
    """Reduce the live forecast to the scalars the models and tools expect.

    The weather tool already publishes its own aggregates (``avg_t_max_c``,
    ``avg_t_min_c``, ``total_rain_mm``), so those are used directly rather than
    recomputed — one less place for the same number to be derived differently.
    The per-day records are only walked when an aggregate is absent.

    Getting this right matters beyond display: ``assess_pest_risk`` scores
    threats from temperature, and a missing temperature silently costs it half
    its signal.
    """
    if not forecast or "error" in forecast:
        return {}

    summary: dict[str, Any] = {}
    days = forecast.get("daily")

    t_max = forecast.get("avg_t_max_c")
    t_min = forecast.get("avg_t_min_c")
    if isinstance(t_max, (int, float)) and isinstance(t_min, (int, float)):
        summary["avg_temp_c"] = round((t_max + t_min) / 2, 1)
        summary["avg_t_max_c"] = t_max
        summary["avg_t_min_c"] = t_min

    if isinstance(forecast.get("total_rain_mm"), (int, float)):
        summary["total_rain_mm"] = round(float(forecast["total_rain_mm"]), 1)

    if isinstance(forecast.get("days"), int):
        summary["days_available"] = forecast["days"]
    elif isinstance(days, list):
        summary["days_available"] = len(days)

    # Fall back to the per-day records if an aggregate was missing.
    if isinstance(days, list) and days:
        if "avg_temp_c" not in summary:
            midpoints = [
                (day["t_max_c"] + day["t_min_c"]) / 2
                for day in days
                if isinstance(day, dict)
                and isinstance(day.get("t_max_c"), (int, float))
                and isinstance(day.get("t_min_c"), (int, float))
            ]
            if midpoints:
                summary["avg_temp_c"] = round(sum(midpoints) / len(midpoints), 1)
        if "total_rain_mm" not in summary:
            rain = [
                day["rain_mm"]
                for day in days
                if isinstance(day, dict) and isinstance(day.get("rain_mm"), (int, float))
            ]
            if rain:
                summary["total_rain_mm"] = round(sum(rain), 1)
        # Rain probability stands in for humidity, which Open-Meteo's daily
        # endpoint does not return; the pest scorer accepts either signal.
        probabilities = [
            day["rain_prob_pct"]
            for day in days
            if isinstance(day, dict) and isinstance(day.get("rain_prob_pct"), (int, float))
        ]
        if probabilities:
            summary["avg_rain_probability_pct"] = round(
                sum(probabilities) / len(probabilities), 1
            )

    humidity = forecast.get("avg_humidity_pct") or forecast.get("humidity_pct")
    if isinstance(humidity, (int, float)):
        summary["avg_humidity_pct"] = humidity

    return summary


def _candidate_crops(gs: GraphState) -> list[str]:
    """Crops to cost: the farmer's choice, else the season's options.

    Candidates come from ``crops.json`` filtered by season and soil — not from
    the model's idea of what grows well.
    """
    named = gs.profile.get("target_crop")
    if named:
        return [named]
    season = gs.profile.get("target_season")
    soil = (gs.profile.get("soil_type") or "").lower()
    crops = finance._CROPS  # crops.json is the single source of crop truth
    matches = []
    for key, spec in crops.items():
        if season and spec.get("season") != season:
            continue
        if soil and spec.get("suitable_soils") and soil not in [
            s.lower() for s in spec["suitable_soils"]
        ]:
            continue
        matches.append(key)
    if not matches:  # season given but nothing matched both filters
        matches = [k for k, s in crops.items() if not season or s.get("season") == season]
    return matches[:_MAX_CANDIDATES] or list(crops)[:_MAX_CANDIDATES]


def _chosen_crop(gs: GraphState, candidates: list[str]) -> str | None:
    """The crop to build a calendar for.

    The farmer's own choice wins. Otherwise the highest *net profit* from the
    financial engine — a deterministic ranking over computed numbers, so the
    same inputs always select the same crop.
    """
    if gs.profile.get("target_crop"):
        return gs.profile["target_crop"]
    if not gs.financials:
        return None
    best = max(gs.financials, key=lambda f: f.get("net_profit_bdt", float("-inf")))
    crop = best.get("crop") or best.get("crop_key")
    if crop in candidates or crop in finance._CROPS:
        return crop
    return candidates[0] if candidates else None


def _current_stage(plan: dict[str, Any] | None) -> str | None:
    """Growth stage to score pest risk against, read from the dated calendar."""
    if not plan:
        return None
    for key in ("current_stage", "growth_stage"):
        if plan.get(key):
            return plan[key]
    stages = plan.get("calendar") or plan.get("timeline") or []
    if isinstance(stages, list) and stages:
        first = stages[0]
        if isinstance(first, dict):
            return first.get("stage") or first.get("growth_stage")
    return None


# --------------------------------------------------------------------------
# SynthesisNode
# --------------------------------------------------------------------------
def _synthesize(gs: GraphState) -> Iterator[dict[str, Any]]:
    """Render the gathered evidence into prose.

    The model is called with **no tools**: it cannot fetch, compute, or decide
    anything here. It receives the evidence bundle and a prompt that forbids
    introducing any number not present in it. That is the structural guarantee
    the ReAct loop cannot offer.
    """
    evidence = gs.as_evidence()
    system_instruction = build_synthesis_prompt(gs.profile)

    if not gemini.is_configured():
        text = _evidence_fallback(gs)
        db.add_message(gs.session_id, "assistant", text)
        yield {
            "type": "final",
            "content": text,
            "stop_reason": "no_llm_renderer",
            "turn_id": gs.turn_id,
        }
        return

    types = gemini._types()
    prompt = (
        f"The farmer asked:\n{gs.message}\n\n"
        "GROUNDED EVIDENCE (this is everything you know; any number not here "
        "does not exist):\n"
        f"```json\n{json.dumps(evidence, ensure_ascii=False, indent=1, default=str)}\n```"
    )
    contents = [types.Content(role="user", parts=[types.Part(text=prompt)])]

    started = time.time()
    try:
        response = gemini._generate(
            gemini.client(),
            model=gemini.state.llm_model(),
            contents=contents,
            config_=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.2,
                # No tools. The graph has already done every lookup.
            ),
        )
        text = gemini.response_text(response)
    except Exception as exc:  # noqa: BLE001
        db.log_trace(
            gs.session_id, gs.turn_id, "SynthesisNode", "gemini.render", {},
            {"error": str(exc)}, round((time.time() - started) * 1000, 2), "error",
        )
        text = _evidence_fallback(gs)
        db.add_message(gs.session_id, "assistant", text)
        yield {
            "type": "final",
            "content": text,
            "stop_reason": "synthesis_failed",
            "error": f"{type(exc).__name__}: {exc}",
            "turn_id": gs.turn_id,
        }
        return

    latency = round((time.time() - started) * 1000, 2)
    db.log_trace(
        gs.session_id, gs.turn_id, "SynthesisNode", "gemini.render",
        {"model": gemini.state.llm_model(), "evidence_keys": sorted(evidence)},
        {"chars": len(text)}, latency, "success" if text else "error",
    )
    if not text:
        text = _evidence_fallback(gs)
    db.add_message(gs.session_id, "assistant", text)
    yield {
        "type": "final",
        "content": text,
        "stop_reason": "stop",
        "engine": state.GRAPH_ENGINE,
        "nodes": gs.nodes_run,
        "ms": latency,
        "turn_id": gs.turn_id,
    }


def _evidence_fallback(gs: GraphState) -> str:
    """Report the computed evidence directly, with no language model involved.

    This is the answer a farmer actually receives whenever Gemini is
    unconfigured, rate-limited, or unentitled — so it is written as a real
    answer, not a diagnostic dump. Every figure here was already computed by
    the deterministic engines; only the prose is missing, and the numbers are
    the part that matters.
    """
    bengali = intake.is_bengali(gs.message)
    lines: list[str] = []

    def heading(text: str) -> None:
        # A real Markdown heading, not bold text: bold on its own line still
        # merges into the following paragraph, which ran the section title and
        # its first sentence together.
        lines.extend(["", f"### {text}", ""])

    # --- the farm -------------------------------------------------------
    profile = gs.profile
    facts = []
    if profile.get("district"):
        facts.append(profile["district"])
    area = profile.get("area") or {}
    if area.get("stated_as"):
        facts.append(f"{area['stated_as']} ({_acres(profile)} acre)")
    elif profile.get("farm_size_acres"):
        facts.append(f"{_acres(profile)} acre")
    if profile.get("soil_type"):
        facts.append(f"{profile['soil_type']} soil")
    if profile.get("target_season"):
        facts.append(f"{profile['target_season']} season")

    lines.append(
        ("**আপনার পরিকল্পনা** — " if bengali else "**Your plan** — ")
        + " · ".join(facts)
    )
    lines.append("")
    lines.append(
        "_"
        + (
            "ভাষা মডেল এখন পাওয়া যাচ্ছে না, তাই হিসাব করা তথ্য সরাসরি দেখানো হলো। "
            "সব সংখ্যা যাচাই করা কোড থেকে এসেছে।"
            if bengali
            else "The language model is unavailable, so the computed evidence is shown "
            "directly. Every figure below came from the deterministic engines."
        )
        + "_"
    )

    # --- costing --------------------------------------------------------
    for projection in gs.financials:
        crop = str(projection.get("crop") or projection.get("crop_key") or "crop")
        heading(crop)

        rows = [
            ("Total cost", projection.get("total_cost_bdt"), "money"),
            ("Expected yield", projection.get("expected_yield_kg"), "kg"),
            ("Expected revenue", projection.get("expected_revenue_bdt"), "money"),
            ("Net profit", projection.get("net_profit_bdt"), "money"),
            ("ROI", projection.get("roi_pct"), "pct"),
            ("Break-even price", projection.get("breakeven_price_bdt_per_kg"), "per_kg"),
            ("Break-even yield", projection.get("breakeven_yield_kg"), "kg"),
        ]
        lines.append("| Item | Value |")
        lines.append("|---|---|")
        for label, value, kind in rows:
            if value is None:
                continue
            lines.append(f"| {label} | {_fmt(value, kind)} |")

        # Budget is the farmer's hard constraint, so a shortfall is stated
        # plainly rather than left for them to work out from two numbers.
        budget = projection.get("budget_bdt")
        if budget:
            gap = projection.get("budget_gap_bdt")
            if projection.get("within_budget"):
                lines.append(
                    f"\nYour budget of {_fmt(budget, 'money')} covers this, with "
                    f"{_fmt(abs(gap or 0), 'money')} to spare."
                )
            else:
                lines.append(
                    f"\n⚠️ This costs {_fmt(abs(gap or 0), 'money')} more than your "
                    f"{_fmt(budget, 'money')} budget. Planting a smaller area, or a "
                    "cheaper crop, would fit."
                )

        breakdown = projection.get("cost_breakdown_bdt")
        if isinstance(breakdown, dict) and breakdown:
            ordered = sorted(
                ((k, v) for k, v in breakdown.items() if isinstance(v, (int, float))),
                key=lambda item: -item[1],
            )
            lines.append("")
            lines.append("Itemised cost: " + ", ".join(
                f"{k.replace('_', ' ')} {_fmt(v, 'money')}" for k, v in ordered
            ))

    # --- the calendar ---------------------------------------------------
    plan = gs.season_plan or {}
    stages = plan.get("stages") or []
    if stages:
        heading("Dated calendar")
        if plan.get("start_date"):
            lines.append(
                f"Sowing/transplanting: **{plan['start_date']}** · "
                f"harvest around **{plan.get('harvest_date', '—')}** "
                f"({plan.get('duration_days', '—')} days)."
            )
            lines.append("")
        lines.append("| Date | Stage | What to do |")
        lines.append("|---|---|---|")
        for stage in stages:
            if not isinstance(stage, dict):
                continue
            lines.append(
                f"| {stage.get('date', '')} | {stage.get('stage', '')} | "
                f"{str(stage.get('action', '')).replace('|', '/')} |"
            )
        if plan.get("sowing_window_reference"):
            lines.append("")
            lines.append(
                f"_Sowing window: {plan['sowing_window_reference']} — "
                f"{plan.get('start_date_source', 'computed by the planner')}._"
            )

    # --- fertilizer -----------------------------------------------------
    fert = gs.fertilizer or {}
    if fert.get("requirements"):
        heading("Fertilizer for your plot")
        plot = fert.get("plot") or {}
        lines.append(
            f"Published dose for {fert.get('crop')}, scaled to "
            f"{plot.get('stated_as', '')} ({plot.get('area_acres', '')} acre). "
            f"1 bigha = {plot.get('district_bigha_basis', 33):g} decimals here."
        )
        lines.append("")
        lines.append("| Product | Official rate | Your plot needs | 50 kg bags |")
        lines.append("|---|---|---|---|")
        for row in fert["requirements"]:
            lines.append(
                f"| {row['product']} | {row['kg_per_acre']:g} kg/acre | "
                f"**{row['total_kg']:g} kg** | {row['bags_50kg']:g} |"
            )
        guidance = (fert.get("application_guidance") or "").strip()
        if guidance:
            lines.append("")
            lines.append(guidance.split("\n")[0])
        lines.append("")
        lines.append(f"_Source: {fert.get('source', '')}_")

    # --- weather --------------------------------------------------------
    climate = _climate_summary(gs.weather)
    if climate:
        heading("Live weather")
        parts = []
        if climate.get("avg_t_max_c") is not None and climate.get("avg_t_min_c") is not None:
            parts.append(
                f"{climate['avg_t_min_c']}–{climate['avg_t_max_c']} °C "
                f"(mean {climate.get('avg_temp_c')} °C)"
            )
        elif climate.get("avg_temp_c") is not None:
            parts.append(f"mean {climate['avg_temp_c']} °C")
        if climate.get("total_rain_mm") is not None:
            parts.append(f"{climate['total_rain_mm']} mm total rain")
        if climate.get("days_available"):
            parts.append(f"next {climate['days_available']} days")
        lines.append("Open-Meteo live forecast: " + ", ".join(parts) + ".")
        if climate.get("total_rain_mm") == 0:
            lines.append(
                "No rain forecast, so nitrogen top-dressing will not be washed off — "
                "but irrigate before applying."
            )

    # --- pest risk ------------------------------------------------------
    risks = (gs.pest_risk or {}).get("risks") or (gs.pest_risk or {}).get("threats") or []
    if isinstance(risks, list) and risks:
        heading("Pest & disease risk")
        lines.append("| Threat | Risk | Action |")
        lines.append("|---|---|---|")
        for risk in risks[:6]:
            if not isinstance(risk, dict):
                continue
            name = risk.get("pest") or risk.get("name") or risk.get("threat") or ""
            level = risk.get("risk") or risk.get("level") or risk.get("risk_level") or ""
            action = risk.get("treatment") or risk.get("prevention") or risk.get("action") or ""
            lines.append(f"| {name} | {level} | {str(action).replace('|', '/')} |")

    # --- alerts ---------------------------------------------------------
    alerts_list = (gs.alerts or {}).get("alerts") or []
    if alerts_list:
        heading("Weather alerts against this plan")
        for alert in alerts_list:
            if not isinstance(alert, dict):
                continue
            lines.append(
                f"- **{alert.get('message', '')}** — {alert.get('suggestion', '')}"
                + (f" ({alert.get('date', '')})" if alert.get("date") else "")
            )

    # Sources are rendered by the client as a citation strip built from the
    # actual tool results, so they are deliberately not repeated here.
    if gs.rag_chunks:
        lines.append("")
        lines.append(
            "_Fertilizer doses: ask \"how much urea for my plot?\" and the official "
            "per-hectare rate will be scaled to your exact area._"
        )

    # --- honest limitations ---------------------------------------------
    if gs.limits:
        heading("What I could not do this turn")
        for limit in gs.limits:
            lines.append(f"- {limit}")

    return "\n".join(lines).strip()


def _acres(profile: dict[str, Any]) -> str:
    value = profile.get("farm_size_acres")
    return f"{value:g}" if isinstance(value, (int, float)) else "—"


def _fmt(value: Any, kind: str) -> str:
    """Format a figure the way the farmer needs to read it.

    Units and separators are not decoration here: "44220" and "৳44,220" carry
    the same information only if the reader already knows what they are
    looking at, and a farmer reading a cost table does not.
    """
    if not isinstance(value, (int, float)):
        return str(value)
    if kind == "money":
        return f"৳{value:,.0f}"
    if kind == "per_kg":
        return f"৳{value:,.2f}/kg"
    if kind == "kg":
        return f"{value:,.0f} kg"
    if kind == "pct":
        return f"{value:g}%"
    return f"{value:g}"

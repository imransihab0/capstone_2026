"""The agent's whitelisted tool surface.

CAPSTONE INVARIANT #2 — APPROVED SERVER-SIDE TOOLS ONLY.
This module is the complete list of actions the language model is permitted to
take. Gemini cannot reach a database, a filesystem, a shell, or an arbitrary
URL; it can only request one of the functions declared in :data:`TOOL_SPECS`,
and :func:`dispatch` is the single chokepoint that executes them.

Two consequences matter for the defense:

* Every number the farmer sees originates in one of these functions, so it can
  be traced to a specific tool call and a specific source document.
* Adding a capability is a reviewable code change in this file, not a prompt
  edit. The blast radius of a prompt-injection attempt is bounded by this list.

Tool schemas are declared once in JSON-Schema form and translated into Gemini's
OpenAPI dialect by :func:`agent.gemini.to_function_declarations`.
"""

from __future__ import annotations

from typing import Any

from .. import db
from ..rag import store
from ..tools import (
    alerts,
    awdmap,
    bdapps,
    fairprice,
    fertilizer,
    finance,
    landarea,
    livestock,
    market,
    market_intel,
    mlservice,
    pest,
    season_plan,
    soilmap,
    suppliers,
    weather,
    websearch,
)
from . import gemini

TOOL_SPECS = [
    {
        "name": "geocode_location",
        "description": "Resolve a town/district/upazila name to coordinates using the live Open-Meteo geocoding API. Call before requesting weather.",
        "parameters": {
            "type": "object",
            "properties": {"location_name": {"type": "string", "description": "Place name, e.g. 'Bogura, Bangladesh'"}},
            "required": ["location_name"],
        },
    },
    {
        "name": "lookup_soil_texture",
        "description": "Look up the farm's SOIL TEXTURE from its coordinates using the real SRDI soil map (returns clay/sand/silt %, USDA texture, and a soil_type of clay/clay loam/loam/sandy loam). Use this to AUTO-DETECT soil type when the farmer gives a location but doesn't know their soil — call geocode_location first to get lat/lon. The farmer's own stated soil still takes priority if they know it.",
        "parameters": {
            "type": "object",
            "properties": {
                "latitude": {"type": "number"},
                "longitude": {"type": "number"},
            },
            "required": ["latitude", "longitude"],
        },
    },
    {
        "name": "lookup_awd_suitability",
        "description": "Check whether AWD (Alternate Wetting & Drying — a water-saving rice irrigation method) suits the farm's location, from the real BRRI/IRRI AWD suitability map. Returns a suitability class + whether AWD is recommended + est ~25-30% irrigation saving. Use for RICE water/irrigation advice — call geocode_location first for lat/lon. Combine with compute_financials to show the taka saved on irrigation.",
        "parameters": {
            "type": "object",
            "properties": {
                "latitude": {"type": "number"},
                "longitude": {"type": "number"},
                "season": {"type": "string", "description": "boro, aman, or aus (default boro)"},
            },
            "required": ["latitude", "longitude"],
        },
    },
    {
        "name": "get_weather_forecast",
        "description": "LIVE weather forecast (Open-Meteo, real API): daily rain, temperatures, rain probability for up to 16 days. All weather statements MUST come from this tool.",
        "parameters": {
            "type": "object",
            "properties": {
                "latitude": {"type": "number"},
                "longitude": {"type": "number"},
                "days": {"type": "integer", "description": "1-16, default 14"},
            },
            "required": ["latitude", "longitude"],
        },
    },
    {
        "name": "search_knowledge_base",
        "description": "RAG search over the knowledge base: BARC FRG fertilizer doses, BRRI rice cultivation, DAE/pest management, soil/yield references — AND real DAM division-wise retail MARKET PRICE reports (dated current + last-month + last-year prices with % change, for grains, pulses, vegetables, spices, fish, etc.). Use for fertilizer doses, sowing windows, pest advice, soil suitability, AND real crop market/sell prices (query with the item + the farmer's division). Cite the returned source names.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "top_k": {"type": "integer", "description": "default 4"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "web_search",
        "description": "LAST-RESORT web search for a FARMING fact NOT in the knowledge base or catalogs (e.g. a market price, crop variety, or current info you couldn't find via search_knowledge_base / get_market_prices). Returns UNVERIFIED web results and auto-saves them to the KB (tagged 'web (unverified)') so next time it's retrievable. Only call this AFTER the KB/catalog came up empty. Always tell the farmer the answer is web-sourced/unverified and to confirm locally; never present it as authoritative.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "focused search query, include location/BDT/Bangladesh where relevant"},
                "num_results": {"type": "integer", "description": "number of web results to fetch, default 5"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_market_prices",
        "description": "Crop OUTPUT prices — what the farmer SELLS (paddy, potato, mustard seed as a commodity...), BDT/kg, seeded catalog. Use for revenue/sell-side questions. Optionally filter by crop.",
        "parameters": {
            "type": "object",
            "properties": {"crop": {"type": "string", "description": "e.g. 'potato' (optional)"}},
            "required": [],
        },
    },
    {
        "name": "get_input_prices",
        "description": "Farm INPUT prices — what the farmer BUYS: fertilizers (urea, TSP, MoP...), seeds (mustard, wheat, potato...), pesticides, AND livestock inputs (cattle/broiler/layer feed, rice bran, FMD/PPR vaccine, dewormer, mineral premix). BDT per bag/kg/dose from a seeded reference catalog. ALWAYS call this when the farmer asks about any input/product price, a price list, what to buy, or wants to purchase inputs — including animal feed/medicine — never state input prices from memory.",
        "parameters": {
            "type": "object",
            "properties": {
                "category": {"type": "string", "description": "optional: 'fertilizers', 'seeds', 'pesticides', or 'livestock'"},
                "item": {"type": "string", "description": "optional single item, e.g. 'urea', 'mustard', or 'cattle_feed'"},
            },
            "required": [],
        },
    },
    {
        "name": "compute_financials",
        "description": "Deterministic financial engine: itemized costs, yield, revenue, net profit, ROI, break-even for a crop and area. ALL money math must come from this tool. Supports scenario overrides: yield_factor / cost_factor / price_factor (e.g. 0.7 = 30% lower).",
        "parameters": {
            "type": "object",
            "properties": {
                "crop": {"type": "string", "description": "one of: boro_rice, aman_rice, wheat, maize, potato, mustard, lentil, onion, jute, tomato"},
                "area_acres": {"type": "number"},
                "budget_bdt": {"type": "number", "description": "farmer's budget, to check affordability"},
                "price_per_kg": {"type": "number", "description": "override price if farmer states one"},
                "yield_factor": {"type": "number", "description": "scenario multiplier, default 1.0"},
                "cost_factor": {"type": "number", "description": "scenario multiplier, default 1.0"},
                "price_factor": {"type": "number", "description": "scenario multiplier, default 1.0"},
            },
            "required": ["crop", "area_acres"],
        },
    },
    {
        "name": "generate_season_plan",
        "description": "Deterministic DATED season calendar for the CHOSEN crop: land prep, sowing/transplanting, fertilizer split dates, irrigation, weed/pest checkpoints, harvest — computed in Python from the crop's duration and a standard agronomic schedule, with validation. ALWAYS call this to build the calendar (Tier 0 #4) instead of writing dates yourself. It returns only TIMING; get fertilizer DOSES from search_knowledge_base (FRG) and attach them, and shift N-application dates around the live forecast.",
        "parameters": {
            "type": "object",
            "properties": {
                "crop": {"type": "string", "description": "one of: boro_rice, aman_rice, wheat, maize, potato, mustard, lentil, onion, jute, tomato"},
                "start_date": {"type": "string", "description": "sowing (direct) or transplanting date, YYYY-MM-DD. Omit to derive the next upcoming date from the crop's sowing window."},
                "area_acres": {"type": "number"},
                "soil_type": {"type": "string"},
            },
            "required": ["crop"],
        },
    },
    {
        "name": "assess_pest_risk",
        "description": "Deterministic pest & disease RISK for a crop, scored from the LIVE weather (temperature + moisture) and the crop's current growth stage. Returns each likely threat with a risk level (high/medium/low), symptoms, prevention, treatment and an indicative per-acre cost. Call this for pest/disease questions and when building or reviewing a plan — pass temp_c and recent_rain_mm from get_weather_forecast and growth_stage from the season plan. Pair with search_knowledge_base for detail.",
        "parameters": {
            "type": "object",
            "properties": {
                "crop": {"type": "string", "description": "one of: boro_rice, aman_rice, wheat, maize, potato, mustard, lentil, onion, jute, tomato"},
                "growth_stage": {"type": "string", "description": "e.g. 'seedling', 'vegetative', 'tillering', 'flowering', 'tuber bulking', 'fruiting', 'maturity'"},
                "temp_c": {"type": "number", "description": "current/avg temperature °C from the live forecast"},
                "humidity_pct": {"type": "number", "description": "relative humidity % if known"},
                "recent_rain_mm": {"type": "number", "description": "recent/forecast rain mm over ~a week from the live forecast"},
                "area_acres": {"type": "number", "description": "to total the treatment cost"},
            },
            "required": ["crop"],
        },
    },
    {
        "name": "compute_livestock_financials",
        "description": "Deterministic livestock financial engine (animals, not crops): itemized costs, output (live weight / milk / eggs), revenue, net profit, ROI, break-even for a batch over one production cycle. Use for ANY animal profit/cost question (broiler, layer, goat_fattening, beef_fattening, dairy_cow). ALL animal money math must come from this tool. Supports scenario overrides: yield_factor / cost_factor / price_factor and a mortality_pct override.",
        "parameters": {
            "type": "object",
            "properties": {
                "animal": {"type": "string", "description": "one of: broiler, layer, goat_fattening, beef_fattening, dairy_cow"},
                "count": {"type": "number", "description": "number of animals/birds; omit to use a typical batch size"},
                "price_override": {"type": "number", "description": "override sale price (per kg for meat, per litre milk, per egg) if the farmer states one"},
                "yield_factor": {"type": "number", "description": "scenario multiplier on output per animal, default 1.0"},
                "cost_factor": {"type": "number", "description": "scenario multiplier on costs, default 1.0"},
                "price_factor": {"type": "number", "description": "scenario multiplier on price, default 1.0"},
                "mortality_pct": {"type": "number", "description": "override mortality percentage for a scenario"},
                "budget_bdt": {"type": "number", "description": "farmer's budget, to check affordability"},
            },
            "required": ["animal"],
        },
    },
    {
        "name": "generate_livestock_plan",
        "description": "Deterministic DATED rearing + vaccination calendar for an animal batch: procurement/placement, vaccination & deworming dates, feed-phase changes, health/weight checkpoints, and sale/end-of-cycle — computed in Python from the cycle length and a standard DLS/BLRI schedule, with validation. ALWAYS call this to build an animal's schedule instead of writing dates yourself. Pair with search_knowledge_base for feeding/disease detail.",
        "parameters": {
            "type": "object",
            "properties": {
                "animal": {"type": "string", "description": "one of: broiler, layer, goat_fattening, beef_fattening, dairy_cow"},
                "count": {"type": "number", "description": "number of animals/birds (optional)"},
                "start_date": {"type": "string", "description": "cycle start (chick placement / procurement / calving) YYYY-MM-DD; omit to start today"},
            },
            "required": ["animal"],
        },
    },
    {
        "name": "check_weather_alerts",
        "description": "Proactively check the farm's saved season plan against the LIVE forecast and return weather-triggered alerts (e.g. heavy rain near a nitrogen-application or sowing date -> delay it; rain near an irrigation date -> skip it). Uses the persisted plan + farm location automatically. Call this when the farmer asks 'any warnings?', after building a plan, or to give proactive advice. Offer to send an urgent alert as SMS via bdapps_send_sms.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "market_price_intelligence",
        "description": "Crop SELL-side intelligence: a deterministic SELL-NOW / STORE / WAIT recommendation from the price trend + storage cost + spoilage. BEST PRACTICE: first search_knowledge_base for the farmer's DAM division report, read the item's REAL today / last-month / last-year prices, and pass them here as current_price / prev_month_price / prev_year_price — then the recommendation is anchored to real data and the real month-over-month trend. If you don't have real prices, call it with just the crop (it uses a modeled seasonal curve, labeled).",
        "parameters": {
            "type": "object",
            "properties": {
                "crop": {"type": "string", "description": "crop or price key, e.g. potato, boro_rice, onion"},
                "current_price": {"type": "number", "description": "REAL today's price (BDT/kg) from the DAM report, if available"},
                "prev_month_price": {"type": "number", "description": "REAL last-month price (BDT/kg) from the DAM report, for the trend"},
                "prev_year_price": {"type": "number", "description": "REAL last-year price (BDT/kg) from the DAM report, optional"},
                "max_store_months": {"type": "integer", "description": "how many months the farmer could store; default 6"},
            },
            "required": ["crop"],
        },
    },
    {
        "name": "compare_suppliers",
        "description": "Compare input DEALERS/suppliers for an item (fertilizer/seed/pesticide) ranked by price, delivery time, distance and rating, from a seeded supplier catalog. Use when the farmer asks where to buy cheapest/fastest/nearest, or wants to compare dealers before purchasing.",
        "parameters": {
            "type": "object",
            "properties": {
                "item": {"type": "string", "description": "input item key, e.g. urea, tsp, mop, dap, mancozeb, cartap, imidacloprid"},
                "quantity": {"type": "number", "description": "quantity to total the line cost (optional)"},
                "sort_by": {"type": "string", "description": "price | delivery | distance | rating (default price)"},
            },
            "required": ["item"],
        },
    },
    {
        "name": "clear_farm_data",
        "description": "Permanently delete ALL of this farmer's saved data for the session — farm profile, saved season plan, and chat history (a 'forget me' / right-to-be-forgotten action). DESTRUCTIVE and irreversible. NEVER call with confirmed=true until the farmer has EXPLICITLY confirmed deletion in their most recent message. Call with confirmed=false first if you're unsure; it will tell you to confirm.",
        "parameters": {
            "type": "object",
            "properties": {
                "confirmed": {"type": "boolean", "description": "true ONLY after the farmer explicitly confirmed they want everything deleted"},
            },
            "required": ["confirmed"],
        },
    },
    {
        "name": "save_farm_profile",
        "description": "Persist farm profile fields to memory (survives across sessions). Call as soon as the farmer reveals any field.",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {"type": "string"},
                "farm_size_acres": {"type": "number"},
                "soil_type": {"type": "string"},
                "water_availability": {"type": "string"},
                "budget_bdt": {"type": "number"},
                "target_season": {"type": "string"},
                "chosen_crop": {"type": "string"},
                "notes": {"type": "string"},
            },
            "required": [],
        },
    },
    {
        "name": "bdapps_query_balance",
        "description": "bdapps CaaS queryBalance (POST /caas/get/balance): check a subscriber's mobile-account chargeable balance before charging. Use when the farmer asks their balance or before a large purchase.",
        "parameters": {
            "type": "object",
            "properties": {
                "subscriber_number": {"type": "string", "description": "e.g. 8801812345678"},
            },
            "required": ["subscriber_number"],
        },
    },
    {
        "name": "bdapps_send_sms",
        "description": "Send an SMS to the farmer's phone via bdapps (POST /sms/send; Bengali auto-encoded). Use for proactive weather-triggered alerts (e.g. 'Heavy rain in 4 days — delay urea application') or plan reminders, when the farmer asks for SMS alerts.",
        "parameters": {
            "type": "object",
            "properties": {
                "subscriber_number": {"type": "string", "description": "e.g. 8801812345678"},
                "message": {"type": "string", "description": "short alert text, Bengali or English, max ~300 chars"},
            },
            "required": ["subscriber_number", "message"],
        },
    },
    {
        "name": "bdapps_checkout",
        "description": "bdapps CaaS complete checkout flow (official TAP API shapes): queryBalance -> directDebit (POST /caas/direct/debit) -> SMS receipt (POST /sms/send). Charges the farmer's mobile balance for an input purchase and returns every request/response pair plus the receipt. Only call AFTER the farmer confirms the purchase and gives their mobile number.",
        "parameters": {
            "type": "object",
            "properties": {
                "subscriber_number": {"type": "string", "description": "e.g. 8801812345678"},
                "amount_bdt": {"type": "number"},
                "description": {"type": "string", "description": "what is being purchased, e.g. '60 kg wheat seed'"},
            },
            "required": ["subscriber_number", "amount_bdt", "description"],
        },
    },
    {
        "name": "convert_land_area",
        "description": "Convert a plot measured in a Bangladeshi local unit (bigha, katha, decimal/shotok, acre) into hectares and every other unit, using the DISTRICT's own bigha size. ALWAYS call this instead of converting land area yourself — the bigha is 33 decimals in most districts but 50 in Rajshahi and Dinajpur, and getting it wrong misstates the farmer's fertilizer requirement by ~50%. Pass the farm district whenever you know it.",
        "parameters": {
            "type": "object",
            "properties": {
                "amount": {"type": "number", "description": "the number the farmer said, e.g. 2.5"},
                "unit": {"type": "string", "description": "bigha | katha | decimal | acre | hectare (Bengali spellings also accepted)"},
                "district": {"type": "string", "description": "farm district, e.g. 'Bogura', 'Rajshahi' — selects the local bigha size"},
            },
            "required": ["amount", "unit"],
        },
    },
    {
        "name": "compute_fertilizer_requirement",
        "description": "THE fertilizer tool. Returns the official published per-acre dose for a crop (urea, TSP, MoP, gypsum, zinc, boron) already scaled to this farmer's plot in their own land unit, with the arithmetic shown, the number of 50 kg bags, and the application/split schedule. ALWAYS call this for any 'how much fertilizer / how much urea / what dose' question instead of reading a dose out of search_knowledge_base and multiplying it yourself. It uses the district's own bigha size, so 2 bigha in Bogura and 2 bigha in Rajshahi correctly give different totals.",
        "parameters": {
            "type": "object",
            "properties": {
                "crop": {"type": "string", "description": "one of: boro_rice, aman_rice, wheat, maize, potato, mustard, lentil, onion"},
                "area_amount": {"type": "number", "description": "the plot size the farmer stated"},
                "area_unit": {"type": "string", "description": "bigha | katha | decimal | acre | hectare"},
                "district": {"type": "string", "description": "farm district \u2014 selects the local bigha size"},
                "product": {"type": "string", "description": "optional single product, e.g. 'urea', when the farmer asked about only one"},
            },
            "required": ["crop", "area_amount"],
        },
    },
    {
        "name": "scale_official_rate",
        "description": "Apply an official PER-HECTARE rate (a BARC FRG fertilizer dose, a seed rate, an irrigation volume) to this farmer's plot measured in their own local unit. Call this for EVERY dose calculation: retrieve the per-hectare rate with search_knowledge_base, then pass it here. Never multiply a dose by an area yourself.",
        "parameters": {
            "type": "object",
            "properties": {
                "rate_per_hectare": {"type": "number", "description": "the official rate, exactly as the guide states it (e.g. 250 for 250 kg urea/ha)"},
                "area_amount": {"type": "number", "description": "the plot size the farmer gave"},
                "area_unit": {"type": "string", "description": "bigha | katha | decimal | acre | hectare"},
                "district": {"type": "string", "description": "farm district, for the local bigha size"},
                "nutrient": {"type": "string", "description": "what is being scaled, e.g. 'urea', 'TSP', 'seed' — for the working shown to the farmer"},
            },
            "required": ["rate_per_hectare", "area_amount", "area_unit"],
        },
    },
    {
        "name": "compare_input_offers",
        "description": "Reduce several input offers sold in DIFFERENT pack sizes (a 50 kg urea bag, a 1 kg loose scoop, a 100 ml pesticide bottle) to one honest price per common unit INCLUDING delivery, rank them cheapest-first, and flag outliers. Flags both 'overpriced' (>25% above the median) and 'suspiciously_low' (>40% below the median — the signature of adulterated or counterfeit fertilizer). Call this whenever the farmer compares sellers or asks which pack is better value; never compare pack prices yourself.",
        "parameters": {
            "type": "object",
            "properties": {
                "listings": {
                    "type": "array",
                    "description": "the offers to compare",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                            "product_type": {"type": "string", "description": "normalised type, e.g. 'urea' — only same-type offers are comparable"},
                            "product_name": {"type": "string"},
                            "brand": {"type": "string"},
                            "seller_name": {"type": "string"},
                            "pack_size": {"type": "number"},
                            "pack_unit": {"type": "string", "description": "kg | g | L | ml | packet | bag | piece"},
                            "price": {"type": "number", "description": "listed price in BDT"},
                            "delivery_charge": {"type": "number", "description": "delivery fee in BDT, 0 if free"},
                        },
                        "required": ["id", "product_type", "pack_size", "pack_unit", "price"],
                    },
                }
            },
            "required": ["listings"],
        },
    },
    {
        "name": "cost_input_basket",
        "description": "Total a procurement basket against the farmer's cash budget and, when it does not fit, find cheaper same-product swaps sized to cover the SAME quantity. Returns the itemised total, the surplus/deficit, and each proposed swap with its saving. Call this before any purchase confirmation; never add up a cart yourself.",
        "parameters": {
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "description": "basket lines; same shape as compare_input_offers plus quantity_packs",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                            "product_type": {"type": "string"},
                            "product_name": {"type": "string"},
                            "brand": {"type": "string"},
                            "pack_size": {"type": "number"},
                            "pack_unit": {"type": "string"},
                            "price": {"type": "number"},
                            "delivery_charge": {"type": "number"},
                            "quantity_packs": {"type": "number", "description": "how many packs of this item"},
                        },
                        "required": ["id", "product_type", "pack_size", "pack_unit", "price", "quantity_packs"],
                    },
                },
                "budget_bdt": {"type": "number", "description": "the farmer's stated cash budget in BDT"},
                "catalog": {
                    "type": "array",
                    "description": "optional alternative offers to search for cheaper swaps (from get_input_prices)",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                            "product_type": {"type": "string"},
                            "product_name": {"type": "string"},
                            "brand": {"type": "string"},
                            "pack_size": {"type": "number"},
                            "pack_unit": {"type": "string"},
                            "price": {"type": "number"},
                            "delivery_charge": {"type": "number"},
                        },
                        "required": ["id", "product_type", "pack_size", "pack_unit", "price"],
                    },
                },
            },
            "required": ["items", "budget_bdt"],
        },
    },
    {
        "name": "predict_crop_suitability",
        "description": "Rank candidate crops for this plot using the project's trained ML models (Random Forest / XGBoost / SVM / regression ensemble) from soil nutrients and seasonal climate. This is a trained statistical model, NOT a language model — cite it as such. Pass soil NPK and pH if the farmer or the soil map gave them, and temperature/humidity/rainfall from the live forecast. If the service is unreachable the tool says so; relay that rather than substituting a guess.",
        "parameters": {
            "type": "object",
            "properties": {
                "soil_n": {"type": "number", "description": "nitrogen, mg/kg"},
                "soil_p": {"type": "number", "description": "phosphorus, mg/kg"},
                "soil_k": {"type": "number", "description": "potassium, mg/kg"},
                "soil_ph": {"type": "number", "description": "soil pH"},
                "temperature": {"type": "number", "description": "average seasonal temperature \u00b0C from the live forecast"},
                "humidity": {"type": "number", "description": "average relative humidity %"},
                "rainfall": {"type": "number", "description": "seasonal rainfall mm"},
                "aez_code": {"type": "string", "description": "agro-ecological zone, e.g. 'AEZ-8'"},
            },
            "required": [],
        },
    },
    {
        "name": "get_model_comparison",
        "description": "Return the cross-validated accuracy/precision/recall/F1 table for the four compared ML algorithms. Use ONLY when the user asks how the models were evaluated or which algorithm performed best (a methodology question, typically from an examiner) — not during normal farming advice.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
]


def tool_names() -> list[str]:
    """Every tool the model may call, in declaration order."""
    return [spec["name"] for spec in TOOL_SPECS]


def gemini_tools() -> list[dict[str, Any]]:
    """The whitelist, translated into Gemini function declarations."""
    return gemini.to_function_declarations(TOOL_SPECS)


#: Tools that mutate stored state. Called out so the audit trail and the
#: defense documentation can distinguish reads from writes at a glance.
WRITE_TOOLS = frozenset({
    "save_farm_profile",
    "generate_season_plan",
    "clear_farm_data",
    "bdapps_checkout",
    "bdapps_send_sms",
})

_SPEC_BY_NAME = {spec["name"]: spec for spec in TOOL_SPECS}


def _declared_parameters(name: str) -> set[str]:
    spec = _SPEC_BY_NAME.get(name) or {}
    return set(((spec.get("parameters") or {}).get("properties") or {}).keys())


def _filter_args(name: str, args: dict) -> tuple[dict, list[str]]:
    """Keep only arguments the tool actually declares.

    Models occasionally invent a plausible-looking extra parameter. Passing it
    through would raise ``TypeError`` and waste a turn; dropping it silently
    would hide the invention. So unknown keys are removed *and* reported, which
    puts them in the trace where they can be reviewed.
    """
    declared = _declared_parameters(name)
    if not declared:
        return {}, sorted(args.keys())
    kept = {k: v for k, v in args.items() if k in declared}
    dropped = sorted(k for k in args if k not in declared)
    return kept, dropped


def dispatch(session_id: str, name: str, args: dict | None = None):
    """Execute one whitelisted tool. Never raises — errors go back to the model.

    Returning a tool error to the model (rather than throwing) is deliberate:
    the model can read the message, correct its arguments, and retry inside the
    same bounded turn, which is far better than a dead turn or a fabricated
    answer.
    """
    args = dict(args or {})
    if name not in _SPEC_BY_NAME:
        return {
            "error": f"Unknown tool {name!r}.",
            "available_tools": tool_names(),
        }

    kwargs, dropped = _filter_args(name, args)

    try:
        result = _invoke(session_id, name, kwargs)
    except TypeError as exc:
        return {
            "error": f"Bad arguments for {name}: {exc}",
            "expected_parameters": sorted(_declared_parameters(name)),
        }
    except Exception as exc:  # noqa: BLE001 — tool errors are data, not crashes
        return {"error": f"{type(exc).__name__}: {exc}"}

    if dropped and isinstance(result, dict):
        result.setdefault(
            "ignored_parameters",
            {
                "dropped": dropped,
                "note": f"{name} does not accept these parameters; they were ignored.",
            },
        )
    return result


def _invoke(session_id: str, name: str, args: dict):
    # --- grounding: geography, soil, weather -----------------------------
    if name == "geocode_location":
        return weather.geocode_location(**args)
    if name == "lookup_soil_texture":
        return soilmap.lookup_soil_texture(**args)
    if name == "lookup_awd_suitability":
        return awdmap.lookup_awd_suitability(**args)
    if name == "get_weather_forecast":
        return weather.get_weather_forecast(**args)

    # --- grounding: retrieval --------------------------------------------
    if name == "search_knowledge_base":
        return store.search_knowledge_base(**args)
    if name == "web_search":
        return websearch.web_search(**args)

    # --- catalogs ---------------------------------------------------------
    if name == "get_market_prices":
        return market.get_market_prices(**args)
    if name == "get_input_prices":
        return market.get_input_prices(**args)
    if name == "compare_suppliers":
        return suppliers.compare_suppliers(**args)
    if name == "market_price_intelligence":
        return market_intel.market_price_intelligence(**args)

    # --- deterministic arithmetic (invariant #1) --------------------------
    if name == "convert_land_area":
        return landarea.convert_land_area(**args)
    if name == "compute_fertilizer_requirement":
        return fertilizer.compute_fertilizer_requirement(**args)
    if name == "scale_official_rate":
        return landarea.scale_per_hectare_rate(**args)
    if name == "compare_input_offers":
        return fairprice.compare_listings(**args)
    if name == "cost_input_basket":
        return fairprice.evaluate_basket(**args)
    if name == "compute_financials":
        return finance.compute_financials(**args)
    if name == "compute_livestock_financials":
        return livestock.compute_livestock_financials(**args)

    # --- deterministic planning -------------------------------------------
    if name == "generate_season_plan":
        result = season_plan.generate_season_plan(**args)
        if isinstance(result, dict) and "error" not in result:
            db.save_plan(session_id, result)  # the alert watcher scores this plan
        return result
    if name == "generate_livestock_plan":
        return livestock.generate_livestock_plan(**args)
    if name == "assess_pest_risk":
        return pest.assess_pest_risk(**args)
    if name == "check_weather_alerts":
        return alerts.check_weather_alerts(session_id)

    # --- trained ML models (not the LLM) ----------------------------------
    if name == "predict_crop_suitability":
        return mlservice.predict_crop_suitability(**args)
    if name == "get_model_comparison":
        return mlservice.model_comparison()

    # --- memory -----------------------------------------------------------
    if name == "save_farm_profile":
        return {"saved_profile": db.save_profile(session_id, args)}
    if name == "clear_farm_data":
        # Invariant #4: a destructive action needs an explicit, current consent.
        if args.get("confirmed") is True:
            db.reset_session(session_id)
            return {
                "status": "cleared",
                "message": (
                    "The farm profile, saved season plan, agent trace and chat "
                    "history for this session have been permanently deleted."
                ),
            }
        return {
            "status": "confirmation_required",
            "message": (
                "Do NOT clear yet. State exactly what will be deleted (farm "
                "profile, saved season plan, chat history), ask the farmer to "
                "confirm, and only then call again with confirmed=true."
            ),
        }

    # --- checkout ---------------------------------------------------------
    if name == "bdapps_query_balance":
        return bdapps.query_balance(**args)
    if name == "bdapps_send_sms":
        return bdapps.send_sms(**args)
    if name == "bdapps_checkout":
        return bdapps.bdapps_checkout(**args)

    return {"error": f"Tool {name!r} is declared but not wired to an implementation."}

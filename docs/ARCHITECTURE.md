# Agrisense — architecture

SE-331 Software Engineering Design Capstone · DIU, Department of Software Engineering · Group 17

---

## 1. The problem the architecture solves

A farmer asks a question. Somewhere between the question and the answer, a number has to be produced: a fertilizer quantity, a cost, a date. The architecture exists to make sure that number is **computed and cited**, never generated.

Three properties follow from that, and everything below is in service of them:

1. **The model cannot produce a fact.** Facts come from tools; the model receives their results.
2. **The model cannot reach anything it was not given.** One dispatcher, one whitelist.
3. **Every number has a receipt.** One audit row per tool call, retrievable afterwards.

---

## 2. Layers

```
CLIENT ──NDJSON──▶ API ──▶ AGENT ──▶ ENGINES ──▶ DATA
                                 └──▶ EXTERNAL GROUNDING
```

### Client — `public/`
Seven ES modules, one stylesheet, one HTML file. No framework, no bundler, no build step: the whole client is served by the same FastAPI process as the API, which makes a defense demo one command and a field deployment one artifact. A service worker caches the shell (never `/api/`) so the app opens on an unreliable link.

Its distinctive surface is the **live trace panel** — not a debug tool, but a product feature. The project's claim is that its numbers are traceable, so the trace is shown to the farmer as the agent works.

### API — `backend/app/main.py`
FastAPI. The agent turn is streamed as **NDJSON**, one JSON object per line, rather than returned whole:

```
{"type":"status",      "text":"[GeoAndSoilNode] Locating Bogura…", "node":"GeoAndSoilNode"}
{"type":"tool_call",   "tool":"geocode_location", "params":{…}}
{"type":"tool_result", "tool":"geocode_location", "ms":2599, "result":{…}, "outcome":"success"}
{"type":"final",       "content":"…", "stop_reason":"stop"}
```

Exactly one terminal event (`final` or `error`) ends every turn. Streaming means the farmer sees progress on a slow connection, and an examiner sees each tool call and its latency as it happens rather than being handed a finished answer to trust.

### Agent — `backend/app/agent/`
Two engines over **one** tool surface, switchable live from the client with no restart.

**The ReAct loop** (`loop.py`) — Gemini chooses its own tools, bounded by `MAX_AGENT_ITERATIONS` and a wall-clock budget. Flexible, conversational, and the model still decides what to check.

**The Agent Graph** (`graph.py`) — a fixed DAG. Grounding runs in a guaranteed order, in code, and the model is called once at the end **with `tools` omitted entirely**. It can phrase the evidence bundle and nothing else; it has no mechanism to fetch, compute, or decide.

Because both engines share the same tool surface and the same engines, the *same question through either must give the same numbers* — which is the comparison worth running at a viva.

### Engines — `backend/app/tools/`
Pure functions, no I/O beyond reading shipped data files, fully unit-tested.

| Module | Owns |
|---|---|
| `landarea.py` | Bigha / katha / decimal / acre / hectare, with district variation |
| `fertilizer.py` | Published per-acre doses, scaled to the plot |
| `fairprice.py` | Price per common unit, median benchmarking, basket swaps |
| `finance.py` | Cost, yield, revenue, net, ROI, break-even |
| `season_plan.py` | Validated dated calendars |
| `pest.py` | Risk from growth stage × live weather |
| `livestock.py` | The animal equivalents of finance and season plan |
| `soilmap.py`, `awdmap.py` | Raster lookups against real geospatial grids |

### Data — Convex, ChromaDB, SQLite

**Convex** is the primary store. The Python backend is a *server-side* Convex client: it authenticates with a deploy key and calls named functions in `convex/*.ts`, so the schema validators are the single gate for every write. The backend never touches the database directly.

**ChromaDB** holds the agronomy corpus — 195 chunks from 19 published documents, embedded locally by a bundled sentence-transformer. No API key, no per-query cost, works offline. Cosine space, and chunks are embedded with their document name and section heading prepended, because a query for "boro urea" otherwise competes against nine near-identical fertilizer tables whose bodies are mostly numbers.

**SQLite** mirrors the session tables. It serves when Convex is unconfigured *or* a call fails. Degradation is never silent: every fallback is counted and surfaced by `/api/health`.

---

## 3. The Agent Graph in detail

```
 [VisionNode]            only when a photo is attached
      │
 [IntakeNode]            deterministic extraction + persistent memory
      │
      ├── missing critical fields ──▶ [ClarificationNode] ──▶ stop
      │
 [GeoAndSoilNode]        Open-Meteo geocoding · SRDI soil · BRRI/IRRI AWD
      │
 [LiveWeatherNode]       Open-Meteo 14-day forecast
      │
 [AgronomyRAGNode]       vector search over the official corpus
      │
 [SuitabilityNode]       trained ML models rank candidate crops
      │
 [DeterministicMathNode] the financial engine, per candidate crop
      │
 [SeasonPlanNode]        validated dated calendar for the chosen crop
      │
 [FertilizerNode]        published dose scaled to the real plot area
      │
 [PestRiskNode]          growth stage × live weather
      │
 [AlertsNode]            the saved plan against the forecast
      │
 [SynthesisNode]         the model renders the state. No tools. No new facts.
```

**Why a DAG and not a loop.** In a ReAct loop the model decides whether to check the weather. The decision is the vulnerability. Here the decision does not exist: the nodes run, and the synthesis prompt is handed an evidence bundle with the instruction that any number not in it does not exist. That instruction is enforceable precisely because the tool surface is gone.

**Clarification is a terminal state.** When a plan-critical field is missing the graph asks for *all* of them in one message and stops. It never invents a plot size to keep going — a farmer on a 2G link should not pay three round-trips to be asked three things, and an assumed area poisons every downstream number.

**The synthesis fallback.** If Gemini is unconfigured, rate-limited or unentitled, `_evidence_fallback` renders the graph state directly as a formatted report — tables, calendar, weather, pest risk, sources. The farmer still gets the plan. The ReAct loop detects the same condition and fails over to the graph, so the default engine degrades too.

---

## 4. Persistence model

| Table | Holds |
|---|---|
| `farmProfiles` | The agent's memory, one row per session, every field optional |
| `messages` | Conversation history, the window the model sees |
| `seasonPlans` | The persisted plan the alert watcher scores against each forecast |
| `agentTraces` | The audit trail — one row per tool call |
| `weatherAlerts` | Alerts computed against the saved plan |
| `dashboardStates` | Reactive dashboard state, one document per session |
| `sellers`, `inputListings` | The marketplace, stored **already normalised** |
| `orderRequests` | Procurement, with `confirmedAt` recording consent |
| `crops` | A queryable mirror of `data/crops.json` |

Two decisions worth defending:

**Listings are stored normalised.** `pricePerUnit` and `priceStatus` are computed by the fair-price engine before insertion. Convex stores them; it does not derive them. A second implementation in TypeScript would be a second place for the arithmetic to drift.

**`crops.json` stays the authority.** The planner and the financial engine read the file directly; the Convex table is a mirror populated by the seeder. One authority, mirrored — never two sources that can disagree.

---

## 5. External grounding

| Source | Used for | Reality |
|---|---|---|
| Open-Meteo | Geocoding, 14-day forecast | Live API |
| SRDI soil texture raster | Soil type by coordinate | Real geospatial data |
| BRRI/IRRI AWD raster | Water-saving suitability | Real geospatial data |
| BARC FRG, BRRI, SRDI, DAE, BBS, 8× DAM | The agronomy corpus | 19 published documents |
| ML inference service | Crop suitability ranking | Trained models, separate process |
| bdapps TAP | Mobile-balance checkout | Sandbox / byte-identical simulation |

---

## 6. Failure behaviour

| Failure | Behaviour |
|---|---|
| Convex unreachable | SQLite mirror serves; `/api/health` reports `degraded` with the error; the status pill turns amber |
| Gemini unreachable | The graph answers from computed evidence; the ReAct loop fails over to the graph |
| Corpus not ingested | Retrieval returns an explicit error, never an empty result set |
| ML service down | The agent reports it rather than substituting a prediction |
| Tool raises | The error is returned *to the model* as data, so it can correct its arguments and retry inside the same bounded turn |
| Model invents a parameter | Dropped **and reported** in the trace — silently ignoring it would hide the invention |
| Iteration or time budget hit | The turn ends with an honest message rather than an unverified answer |

The common thread: the system prefers an incomplete answer to a confident wrong one, and says which it gave.

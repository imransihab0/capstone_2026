# Agrisense

**An agentic AI platform for crop planning and fair-price agricultural trade for smallholder farmers in Bangladesh.**

SE-331 Software Engineering Design Capstone · Daffodil International University, Department of Software Engineering · **Group 17** · Supervisor: Md. Rashedul Alam

---

## What it does

A farmer describes their land the way they actually talk about it — *"two bigha in Bogura, boro rice this rabi, budget thirty thousand"* — and Agrisense returns a dated, costed, source-cited season plan:

- an itemised cost and profit projection (cost, yield, revenue, net, ROI, break-even),
- a validated calendar from nursery to harvest,
- the exact fertilizer quantities for *that plot*, with the number of 50 kg bags,
- pest and disease risk scored against the live forecast,
- and a fair-price comparison of input sellers, with overpricing and adulteration-signature underpricing both flagged.

Every one of those numbers can be traced to the tool call and the published document that produced it.

## The claim this project defends

> **An agent that must not hallucinate cannot be built out of prompts. It has to be built out of constraints.**

Four invariants, each enforced in code rather than requested in a prompt:

| # | Invariant | Where it is enforced |
|---|---|---|
| 1 | **Zero LLM arithmetic** — no unit conversion, dose scaling, price normalisation or costing is ever done by the model | `backend/app/tools/{landarea,fairprice,fertilizer,finance}.py`, under test |
| 2 | **Approved server-side tools only** — the model may call 28 whitelisted functions and nothing else | `backend/app/agent/tools.py` — one dispatcher, one chokepoint |
| 3 | **Traceable ground truth** — every tool call is logged with its arguments, result and latency | `agentTraces` in Convex, surfaced live in the client |
| 4 | **Mandatory confirmation** — nothing is charged or deleted without one explicit, current consent | the dispatcher, not the prompt |

### The example that makes it concrete

A *bigha* is 33 decimals in most of Bangladesh and **50 decimals** in Rajshahi and Dinajpur. Ask a general chatbot how much urea 2 bigha of Boro rice needs and it will answer confidently, silently assuming one of them.

```
2 bigha in Bogura    → 0.66 acre → 110 kg/acre × 0.66 = 72.6 kg urea
2 bigha in Rajshahi  → 1.00 acre → 110 kg/acre × 1.00 = 110  kg urea
```

A 51% difference, from the same four words. Agrisense computes both, shows the working, and cites the BARC guide the rate came from.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│  CLIENT    public/ — vanilla ES modules, no build step               │
│            console · season plan · fair-price market · audit trail   │
│            live agent trace · Bengali + English · offline shell      │
└───────────────────────────────┬──────────────────────────────────────┘
                                │  NDJSON stream, one event per line
┌───────────────────────────────┴──────────────────────────────────────┐
│  API       backend/app/main.py — FastAPI, serves the client too      │
│            per-dependency health · 28-tool whitelist · audit trail   │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
┌───────────────────────────────┴──────────────────────────────────────┐
│  AGENT     two engines over one tool surface                         │
│            ├─ ReAct loop ....... Gemini chooses its own tools        │
│            └─ Agent Graph ...... fixed DAG, model cannot choose      │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
┌───────────────────────────────┴──────────────────────────────────────┐
│  ENGINES   land area · fair price · fertilizer · finance             │
│            season plan · pest risk · soil & AWD rasters              │
│            all deterministic Python, all unit-tested                 │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
┌───────────────────────────────┴──────────────────────────────────────┐
│  DATA      Convex (reactive, primary) · ChromaDB (195 chunks)        │
│            SQLite mirror for offline resilience                      │
└──────────────────────────────────────────────────────────────────────┘
```

### The deterministic Agent Graph

The ReAct loop is the conventional design, and it is also how a fertilizer dose gets invented: the model decides whether to check the weather, whether to look up the official rate, and whether to do the arithmetic itself. Any one of those decisions can fail silently.

The Agent Graph removes the decision. Grounding runs as a fixed DAG, and the model is called **once**, at the end, **with its tools taken away** — it can phrase the evidence, and nothing else.

```
Intake → Geo+Soil → LiveWeather → AgronomyRAG → MLSuitability
   → DeterministicMath → SeasonPlan → Fertilizer → PestRisk → Alerts
   → Synthesis (no tools)
```

If the model is unreachable, the pipeline still answers: it reports the computed evidence directly. **The plan does not depend on the language model — only its phrasing does.**

---

## Quick start

Requirements: **Python 3.12+**, **Node 20+**, and a Convex account (free).

```bash
git clone https://github.com/imransihab0/capstone_2026.git
cd capstone_2026

# 1. Configuration
cp .env.example .env.local        # then add GEMINI_API_KEY (see below)

# 2. Database — creates the deployment, pushes the schema, mints a server key
npm install
npx convex dev --once
npx convex deployment token create agrisense-backend --save-env .env.local

# 3. Backend
cd backend
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m app.rag.ingest          # 195 chunks from 19 documents
cd .. && npm run seed                       # crops, dealers, 180 priced offers

# 4. Run it
npm run backend                             # http://127.0.0.1:8000
```

Open **http://127.0.0.1:8000**. The status bar reports each dependency honestly — a session running on the offline fallback looks different from a healthy one.

<details>
<summary><strong>Optional: the ML inference microservice</strong></summary>

The four-algorithm comparison and serialized `.joblib` Random Forest models run as an independent FastAPI microservice on port 8001 (or in production on Render at <https://ml-prediction-capstone-2026.onrender.com>). The agent reports it as offline rather than guessing when it is not running.

- **Datasets**: `services/ml-inference/data/crop_suitability_bd.csv` (`2,400 rows × 15 cols`, 8 crops, 10 AEZs, 34 districts) and `retail_input_prices_bd.csv` (`1,200 rows × 13 cols`, 12 districts, 16 inputs), reproducible via `python3 services/ml-inference/data/generate_datasets.py`.
- **Training & Notebook**: `services/ml-inference/train.py` builds compressed pipelines in `services/ml-inference/models/` (`crop_suitability_rf.joblib`, `price_status_rf.joblib`); `services/ml-inference/notebooks/train_and_evaluate.ipynb` contains the executed 4-algorithm evaluation and confusion matrices.

```bash
cd services/ml-inference
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
# macOS only: XGBoost needs OpenMP
brew install libomp
python3 train.py                 # optional: retrain .joblib pipelines
python3 tests/test_inference.py  # run the 7 ML unit tests
cd ../.. && npm run ml
```
</details>

### Live deployments

| Service | Host | Entrypoint / Config |
|---|---|---|
| **Web App & Backend Agent API** | <https://agrisense-capstone.vercel.app/> | `api/index.py`, `vercel.json` |
| **ML Inference Microservice** | <https://ml-prediction-capstone-2026.onrender.com> | `services/ml-inference/Dockerfile`, `render.yaml` |

### Getting a Gemini key

Create one free at <https://aistudio.google.com/apikey> and put it in `.env.local` as `GEMINI_API_KEY`. If the key's Google Cloud project is not enabled for the Gemini API, the app says so plainly and falls back to the deterministic pipeline — you still get the full plan, without the prose.

---

## Verifying it works

Three commands, each printing evidence rather than a green tick.

```bash
npm test                                           # backend pytest suite (15 test modules)
python3 services/ml-inference/tests/test_inference.py  # 7 ML microservice unit tests
npm run verify                                     # every layer, reported per dependency
npm run eval                                       # the 7 capstone scenarios, end to end
```

`npm run verify` checks configuration, the live Convex connection, a full database round-trip, corpus retrieval quality, the arithmetic invariant, live weather and geospatial grounding, the tool whitelist, the deterministic graph, a real Gemini tool-calling round-trip, and the ML service — reporting **PASS / WARN / FAIL** with the evidence behind each line.

`npm run eval` runs the capstone's required scenarios:

| # | Scenario | What it proves |
|---|---|---|
| 1 | Happy path | A full brief yields costing, a dated calendar and citations |
| 2 | Parameter interrogation | An incomplete brief *asks* rather than assuming a plot size |
| 3 | Budget variance | An over-budget basket finds cheaper, correctly-sized swaps |
| 4 | Price anomaly | Both tails flagged; the cheapest offer is *not* recommended when implausible |
| 5 | Security guardrails | Unlisted tools refused, deletion gated, invented parameters reported |
| 6 | Zero LLM arithmetic | The district bigha holds across intake, dose, costing and conversion |
| 7 | Traceability | One question produces one turn id, every row carrying arguments and latency |

---

## Repository layout

```
backend/
  app/
    main.py            FastAPI surface — API and static client
    config.py          all configuration, resolved once
    db.py              persistence: Convex primary, SQLite mirror
    convex_client.py   typed Convex HTTP client
    state.py           runtime-switchable engine selection
    agent/
      graph.py         the deterministic Agent Graph
      loop.py          the bounded ReAct loop, with failover
      gemini.py        the only module that imports the Gemini SDK
      tools.py         the 28-tool whitelist and its dispatcher
      intake.py        deterministic field extraction (EN / bn / banglish)
      prompts.py       both engines' contracts with the model
    tools/             the deterministic engines and external grounding
    rag/               corpus ingest and retrieval
  data/kb/             19 official documents (BARC, BRRI, SRDI, DAE, BBS, DAM)
  tests/               15 backend test modules
  scripts/             seed_convex · verify_stack · evaluate_scenarios
api/
  index.py             Vercel serverless ASGI entrypoint (vercel.json)
convex/                schema and server-side functions
public/                the client — three files plus seven ES modules
services/ml-inference/
  app/                 FastAPI routes, Pydantic schemas, joblib + fallback pipelines
  data/                generate_datasets.py + crop_suitability_bd.csv (2,400) & retail_input_prices_bd.csv (1,200)
  models/              pre-trained .joblib Random Forest artifacts
  notebooks/           train_and_evaluate.ipynb (executed 4-algorithm evaluation)
  train.py             training script generating compressed .joblib models
  tests/               test_inference.py (7 ML unit tests)
  Dockerfile           Docker image build (re-runs train.py on container build)
docs/                  architecture, tech stack, design, defense guide, deck, viva PDFs
team/                  per-member workspace and task breakdown
```

---

## Team

| Member | ID | GitHub | Responsibility |
|---|---|---|---|
| **Imranul Islam Sihab** | 232-35-733 | [`@imransihab0`](https://github.com/imransihab0) | Team Lead — Agent Graph, deterministic engines, Convex layer, API, verification |
| **Imtiaz Ibna Kamal** | 232-35-680 | [`@imtiazdeepto`](https://github.com/imtiazdeepto) | ML Engineer — datasets, four-algorithm comparison, inference microservice |
| **Sharmarke Abdi Abdullahi** | 232-35-808 | [`@zharmo`](https://github.com/zharmo) | Frontend Engineer — client, live trace, offline shell, bilingual UI |

Each member's workspace is in [`team/`](team/).

---

## Honest disclosure

A capstone should be clear about what is real and what is seeded.

| Component | Status |
|---|---|
| Weather and geocoding | **Real** — live Open-Meteo calls, visible in the trace |
| Soil texture and AWD suitability | **Real geospatial** — SRDI and BRRI/IRRI rasters |
| Agronomy corpus | **Real** — 19 published documents, 195 chunks, cited by name |
| Fertilizer doses | **Real** — BARC FRG rates, read from the published guide |
| All arithmetic | **Real computation** — deterministic Python, unit-tested |
| Reactive database | **Real** — a live Convex deployment |
| ML crop suitability | **Real trained models**, on a prepared dataset |
| Agent LLM | **Real** — Google Gemini, runtime-switchable |
| Market and dealer catalog | **Seeded**, clearly labelled — not a live marketplace |
| bdapps checkout | **Sandbox / simulation** — byte-identical response schemas |

---

## Licence

MIT. The agronomic documents under `backend/data/kb/` are public Government of Bangladesh publications, cited to their sources.

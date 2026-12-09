# Agrisense — technology stack

SE-331 Capstone · DIU · Group 17

Each choice below is recorded with the reason it was made, because at a defense "why this and not that" is the question that actually gets asked.

---

## Runtime

| Layer | Choice | Why this one |
|---|---|---|
| Backend | **Python 3.12 + FastAPI** | The agronomy, ML and data tooling is all Python; FastAPI gives native streaming for the NDJSON trace and generates OpenAPI for free. One language for the agent, the engines and the ML service. |
| Client | **Vanilla ES modules** | No build step means no toolchain to break before a defense, no `node_modules` in the deploy, and a client that is readable as source. The whole thing is ~11 KB of HTML, 33 KB of CSS and seven small modules. |
| Database | **Convex** | Reactive document store with server-side validators, scale-to-zero pricing, and a clean HTTP API for a non-JS backend. Its argument validators act as the single schema gate for every write. |
| Vector store | **ChromaDB** (embedded) | Runs in-process with a local sentence-transformer: no API key, no per-query cost, works offline. For a student project serving farmers, a per-query embedding bill is a design flaw. |
| LLM | **Google Gemini** (`google-genai`) | A free tier that a student team can actually use, strong tool-calling, and native multimodal input for the crop-photo path. Runtime-switchable from the UI. |
| ML service | **scikit-learn, XGBoost, pandas** | The capstone requires a four-algorithm comparison; these are the standard, inspectable choices for tabular work. |
| Offline mirror | **SQLite (WAL)** | Zero-configuration, file-based, already in the standard library. Exactly right for a local mirror. |

## Why not the obvious alternatives

**Why not a JS/TypeScript backend?** The deterministic engines, the ML comparison and the corpus tooling are all Python-native. Splitting them across two runtimes would mean two test suites and arithmetic implemented twice — the one thing invariant #1 forbids.

**Why not Postgres + pgvector?** Convex gives reactivity and validators without us writing a migration system, and Chroma gives embedded vector search without a server. Two simple pieces beat one piece plus operational work, for a project with a semester.

**Why not React?** The client has four views and no shared mutable state worth a framework. A build step would cost more than it returns, and the no-build constraint is itself a project goal: the app must survive being deployed by a student onto a cheap host.

**Why not OpenAI?** Gemini's free tier is the deciding factor for a team that cannot expense an API bill. The adapter is isolated in one module (`agent/gemini.py`), so the provider is a replaceable detail, not an architectural commitment.

---

## Dependencies, and what each is actually for

### `backend/requirements.txt`
| Package | Role |
|---|---|
| `fastapi`, `uvicorn[standard]` | HTTP surface and ASGI server |
| `google-genai` | The Gemini SDK — imported in exactly one module |
| `chromadb` | Embedded vector store for the corpus |
| `httpx` | Convex, Open-Meteo and ML-service calls (pooled, timeout-bounded) |
| `python-dotenv` | `.env.local` loading, in `config.py` only |
| `pypdf` | Ingesting corpus documents that arrive as PDFs |
| `ddgs` | Last-resort web search, results labelled unverified |
| `pytest` | 208 tests |

### `services/ml-inference/requirements.txt`
`scikit-learn`, `xgboost`, `pandas`, `numpy`, `joblib` — the four-algorithm comparison. On macOS XGBoost needs the OpenMP runtime (`brew install libomp`).

### Node
`convex` only — the CLI that pushes the schema and mints the deploy key. The client itself has no JavaScript dependencies.

---

## The client's design system

A committed dark theme, defined once in `public/styles.css`:

- Ground `#0B0F14`, surfaces `#111720`, hairlines `#232E3B`
- Signal green `#4ADE80`; amber, red and blue for warn / danger / info
- System sans for prose, **tabular monospace for every figure** — so columns align and digits never shift width as a value updates
- No web fonts: a font request is a round-trip a 2G link cannot spare, and Bengali has good system coverage

Dark is chosen deliberately rather than inherited from the viewer, so every colour is painted explicitly and contrast is checked once against one ground.

---

## Data sources

| Document | Publisher | Used for |
|---|---|---|
| Fertilizer Recommendation Guide | BARC | Per-acre nutrient doses |
| Rice cultivation guide | BRRI | Varieties, water, pest management |
| Soil Fertility Atlas | SRDI | Soil texture raster |
| Agromet advisory | DAE | Weather-linked agronomy |
| Agricultural statistics | BBS | Yields and holdings |
| Division-wise retail price reports (×8) | DAM | Dated market prices |
| Plant protection, pest management, livestock guides | DAE / DLS | Treatments and schedules |

All are public Government of Bangladesh publications. The agent cites them by document name, and the client renders those names as a citation strip beneath the answer.

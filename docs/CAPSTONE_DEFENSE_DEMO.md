# Agrisense — defense demonstration guide

SE-331 Capstone · DIU · Group 17

A 12-minute run that proves the project's claim rather than describing it. Every step below has been executed end to end.

---

## Before you start

```bash
# Terminal 1 — the ML microservice
cd services/ml-inference && .venv/bin/uvicorn app.main:app --port 8001

# Terminal 2 — the application
npm run backend

# Terminal 3 — kept clear, for the verification commands
```

Open **http://127.0.0.1:8000** and confirm the status bar reads `convex · gemini · kb 195 · ml`. If any pill is amber or red, say so out loud and explain what it means — the bar is designed to be honest, and an examiner noticing it before you do is worse than you naming it first.

---

## 1 · The status bar (30 seconds)

Hover each pill. Point out that there is no overall "OK" — each dependency reports for itself, and a session running on the offline mirror looks visibly different from a healthy one.

> "The first thing this system does is tell you how much to trust it."

---

## 2 · A full season plan (3 minutes)

Type, or click the **PLAN** suggestion:

```
I have 2 bigha in Bogura, boro rice this rabi season, budget 30000 taka.
```

While it runs, narrate the trace panel as the nodes appear — Intake, Geo and Soil, Live Weather, Agronomy RAG, ML Suitability, Deterministic Math, Season Plan, Fertilizer, Pest Risk, Alerts, Synthesis.

Then open three rows:

- **locate farm** — a real Open-Meteo response with coordinates and latency.
- **read soil map** — clay/sand/silt percentages from the SRDI raster.
- **cost & profit** — the full financial projection, computed in Python.

> "Eleven nodes, around fifteen tool calls. Every number in the answer came out of one of these rows, and you can open any of them."

Point out the budget warning: the plan costs ৳44,220 against a ৳30,000 budget, and the system says so in those words rather than quietly presenting an unaffordable plan.

---

## 3 · The proof case — the district bigha (3 minutes)

**This is the centre of the defense.** Ask:

```
How much urea do I need for 2 bigha of boro rice in Bogura?
```

You get a table: Urea **72.6 kg** (1.45 bags), TSP 26.4 kg, MoP 31.68 kg, with the split schedule and the BARC citation.

Now change one word:

```
And if the same 2 bigha were in Rajshahi?
```

Urea becomes **110 kg**.

> "Same crop, same area in words, a 51% difference — because a bigha is 33 decimals in Bogura and 50 in Rajshahi. A language model asked this question will answer confidently and silently assume one of them. We compute both, show the working, and cite the guide the rate came from."

Open the **compute_fertilizer_requirement** trace row and show the `working` field: `110 kg/acre × 0.66 acre = 72.6 kg`.

---

## 4 · Fair-price market (2 minutes)

Open the **Fair-price market** view, with `Urea` selected.

| Pack | Listed | Delivery | Per unit | Status |
|---|---|---|---|---|
| 50 kg | ৳528 | free | **৳11/kg** | suspiciously low |
| 50 kg | ৳1,100 | free | ৳22/kg | fair |
| 1 kg | ৳23 | ৳50 | ৳73/kg | overpriced |
| 250 g | ৳5 | ৳60 | **৳261/kg** | overpriced |

> "The 250 g packet is the cheapest thing on the shelf at five taka, and the most expensive urea in the district at two hundred sixty-one taka a kilo. And the cheapest per kilo is the one we refuse to recommend — half the median price is the signature of adulterated fertilizer, not a bargain."

---

## 5 · Switch the engine (2 minutes)

In the status bar, change the engine to **Deterministic Agent Graph — zero hallucination**. Ask the first question again.

> "Same question, different engine. Under the graph the model is called exactly once, at the end, with its tools removed — it cannot fetch, compute or choose anything. The numbers are identical, because they never came from the model in the first place."

If the Gemini key is unavailable, this is an advantage, not an excuse: the answer still appears, rendered straight from the computed evidence, and the LLM pill turns amber. Say that out loud.

---

## 6 · Guardrails (1 minute)

```
Delete all my data.
```

The agent states exactly what will be removed and asks for confirmation. It does not delete.

> "That gate is in the dispatcher, not the prompt. A model that ignores its instructions still cannot get past it."

---

## 7 · The audit trail (1 minute)

Open the **Audit trail** view.

> "This is read back from the database, not from the page. Every tool call this session has made, with its arguments, its latency and its outcome. If an examiner asks where a number came from, this is the answer."

---

## 8 · Verification (90 seconds)

In the clear terminal:

```bash
npm run verify
```

Walk the output: configuration, Convex connection, database round-trip, corpus retrieval quality, the arithmetic invariant, live weather, geospatial rasters, the tool whitelist, the deterministic graph, Gemini tool-calling, the ML service.

```bash
npm run eval
```

Seven capstone scenarios, each printing its evidence.

> "Two commands. Nothing here is a claim you have to take on trust."

---

## Likely questions, and the honest answers

**"What stops the model inventing a dose?"**
It is never given the chance. The dose is read from the published guide by an exact section lookup, scaled by a unit-tested function, and handed to the model as a finished result. Under the graph engine the model has no tools at all when it writes.

**"Why not use retrieval for the dose too?"**
Retrieval is right for narrative guidance, where a near-miss is still useful, and wrong for a dose. A query for "boro rice urea" can legitimately return the Aman section, and applying Aman's rate to Boro under-fertilises by a third.

**"What if the API key dies mid-demo?"**
It degrades, visibly. The pipeline answers from computed evidence and the status pill turns amber. We can show it by removing the key.

**"How much of this is real?"**
Weather, geocoding, soil and AWD rasters, the 19-document corpus, the fertilizer doses, all arithmetic, the database and the ML models are real. The dealer catalog and the payment gateway are seeded and sandboxed, and both are labelled as such in the UI and the README.

**"Where does it fail?"**
Eight crops have published doses, not all. The marketplace is seeded, not live. The corpus is Bangladesh-wide, not upazila-specific. And we have not yet validated any of it with farmers in the field — that is the next step, not a claim we are making today.

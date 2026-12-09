# Agrisense — directives for AI coding assistants

**Project**: Agrisense — SE-331 Software Engineering Design Capstone
**Institution**: Daffodil International University, Department of Software Engineering
**Group**: 17 · **Supervisor**: Md. Rashedul Alam

Read this before changing anything. The project has a specific thesis, and most of its structure exists to defend that thesis. A change that is locally reasonable can quietly break it.

---

## 1. The thesis

An agent that must not hallucinate cannot be built out of prompts. It has to be built out of constraints.

So: **the language model handles language. Nothing else.** Every claim of fact and every calculation belongs to code that can be tested and cited.

## 2. The four invariants — never violate these

### 1. Zero LLM arithmetic
The model must never convert a unit, scale a dose, normalise a price, or total a cart — not even a calculation that looks trivial.

- Land conversion → `app/tools/landarea.py`
- Fertilizer quantities → `app/tools/fertilizer.py`
- Price normalisation and baskets → `app/tools/fairprice.py`
- Crop economics → `app/tools/finance.py`
- Dated calendars → `app/tools/season_plan.py`

If you add a calculation, it goes in a module under `app/tools/`, it gets tests, and the agent reaches it through a declared tool. Never through the prompt.

### 2. Approved server-side tools only
`app/agent/tools.py` is the complete list of actions the model can take. One dispatcher, one chokepoint. Adding a capability is a reviewable change to that file — never a prompt edit.

### 3. Traceable ground truth
Every tool call is logged with its arguments, its result, its latency and its outcome. If you add a path that produces a number the farmer sees, it must go through `db.log_trace`.

### 4. Mandatory confirmation
Nothing is charged or deleted without one explicit, current confirmation, enforced in the dispatcher. A prompt instruction is not enough — a model can ignore a prompt.

---

## 3. Where things live

| Concern | Module | Note |
|---|---|---|
| Configuration | `app/config.py` | The **only** place that reads `os.environ` |
| Persistence | `app/db.py` | The only place the rest of the backend touches storage |
| Convex transport | `app/convex_client.py` | Typed HTTP client, deploy-key auth |
| Gemini SDK | `app/agent/gemini.py` | The **only** module that imports `google.genai` |
| Tool whitelist | `app/agent/tools.py` | Schemas declared once, in JSON-Schema form |
| Deterministic pipeline | `app/agent/graph.py` | The fixed DAG |
| Bounded ReAct loop | `app/agent/loop.py` | With failover to the graph |
| Field extraction | `app/agent/intake.py` | Regex + gazetteer, never the model |
| Prompts | `app/agent/prompts.py` | Versioned; a change here is a behaviour change |

Keeping these boundaries is what makes the system testable without a network or an API key.

---

## 4. Rules that are easy to break by accident

**Bengali text and regular expressions.** Python's `\w` and `\b` exclude Bengali vowel signs, because they are combining marks. `বিঘা\b` never matches. Use the explicit character class in `intake.py` (`_WORD_CHARS`), and match Bengali aliases as substrings — the words inflect (`দিনাজপুরে` is `দিনাজপুর` plus a suffix).

**The district bigha.** 33 decimals in most districts, 50 in Rajshahi and Dinajpur. Always pass the district through to the land-area engine. Getting this wrong misstates every dose and cost by ~50%, silently.

**Convex `v.optional()` means absent, not null.** Sending an explicit JSON `null` fails the validator. Strip `None` at the call site — not globally, because `dashboard:updateTask` uses `null` deliberately to clear a field.

**Gemini's schema dialect.** Uppercase type names, a closed keyword set, and no `OBJECT` schema with zero properties. `gemini.to_function_declarations` handles the translation; declare tools in plain JSON Schema and let it convert.

**Falsy-value guards.** `item.get("qty") or 1` turns a legitimate `0` into `1`. Read the key explicitly and validate it.

**Doses come from the file, not from vector search.** Retrieval is right for narrative guidance and wrong for a dose: a query for "boro urea" can return the Aman section. `fertilizer.py` reads the exact section from `data/kb/fertilizer_guide.md`.

---

## 5. Degradation must be loud

The project runs in places where things fail. That is designed for — but a failure must never look like a success.

- Convex unreachable → SQLite mirror, and `/api/health` reports `degraded` with the error.
- Gemini unreachable → the deterministic graph answers from computed evidence, and the status pill turns amber.
- ML service down → the agent says so rather than substituting a guess.
- Corpus empty → retrieval returns an explicit error, not an empty result set.

When you add a dependency, add its honest status to `/api/health` too.

---

## 6. Working on this repository

```bash
npm test          # 208 unit tests — keep them passing
npm run verify    # every layer, per dependency
npm run eval      # the 7 capstone scenarios
```

- Python 3.12+. The code uses `X | None`, `match`-era syntax and `from __future__ import annotations`.
- New deterministic logic needs tests. New agent behaviour needs an eval scenario.
- Comments explain *why*, especially where a decision looks odd — the non-obvious trade-off is the thing worth writing down.
- Never commit `.env.local`, `backend/.chroma/`, `backend/*.sqlite3` or any `.venv`.

## 7. Scope

Agrisense helps a farmer plan and run a season: crops and livestock, weather, soil, inputs, costs, calendars, pests, and buying or selling. It declines everything else — and should decline in one line, in the farmer's language, then offer something concrete it *can* do.

# Agrisense — Convex data layer

SE-331 Capstone · DIU · Group 17

---

## The contract

The Python backend is a **server-side Convex client**. It authenticates with a deploy key and calls the named functions in this directory over the Convex HTTP API:

```
POST {CONVEX_URL}/api/query      {"path": "farms:getProfile", "args": {...}}
POST {CONVEX_URL}/api/mutation   {"path": "farms:saveProfile", "args": {...}}
```

It never touches the database directly. That is the point: **the argument validators in `schema.ts` and in each function are the single schema gate for every write in the system**, including every write the agent causes.

All functions are `internalQuery` / `internalMutation`. They are reachable only with the deploy key, which lives in `.env.local` and never reaches frontend code — the deployment URL is not a secret, so public mutations would let anyone write.

---

## Setup

```bash
npm install
npx convex dev --once                                               # schema + functions
npx convex deployment token create agrisense-backend --save-env .env.local
cd backend && .venv/bin/python -m scripts.seed_convex               # or: npm run seed
```

`npx convex data <table>` inspects rows from the terminal; `npx convex dashboard` opens the web UI.

---

## Tables

### Agent state

| Table | Holds | Index |
|---|---|---|
| `farmProfiles` | The agent's memory, one row per session | `by_session` |
| `messages` | Conversation history | `by_session_time` |
| `seasonPlans` | The persisted plan the alert watcher scores | `by_session` |
| `agentTraces` | The audit trail — one row per tool call | `by_session`, `by_turn` |
| `weatherAlerts` | Alerts computed against the saved plan | `by_session_active` |
| `dashboardStates` | Reactive dashboard state | `by_session` |

### Marketplace

| Table | Holds | Index |
|---|---|---|
| `sellers` | Input dealers | `by_district`, `by_verified` |
| `inputListings` | Offers, stored **already normalised** | `by_type`, `by_type_unit_price`, `by_seller` |
| `orderRequests` | Procurement, with `confirmedAt` recording consent | `by_session`, `by_status` |

### Reference

| Table | Holds | Index |
|---|---|---|
| `crops` | A queryable mirror of `backend/data/crops.json` | `by_key` |

---

## Design decisions worth defending

**Every profile field is optional.** Intake is incremental — a farmer gives their district in one message and their budget three messages later — and the row has to be valid at every step in between.

**Listings are stored normalised.** `pricePerUnit` and `priceStatus` are computed by the Python fair-price engine *before* insertion. Convex stores them; it does not derive them. Re-implementing the arithmetic in TypeScript would create a second place for it to drift, which invariant #1 forbids. It also means `by_type_unit_price` sorts offers by their *true* cost per kilogram — the comparison a farmer actually needs is the database's natural order.

**`crops.json` remains the authority.** The planner and the financial engine read the file directly; this table is a mirror populated by the seeder. One authority, mirrored — never two sources that can disagree about a yield.

**Traces store JSON strings, not objects.** `params` and `result` arrive JSON-encoded, so changing a tool's return shape can never invalidate historical log rows.

**There is no vector index here.** The agronomy corpus is embedded and searched in ChromaDB on the backend — locally, with no API key, working offline. A second, unused embedding store in Convex would be dead weight and would misrepresent the design.

**`resetSession` is exhaustive.** It deletes from all six session-scoped tables. A "delete my data" that leaves the trace log behind is not a deletion.

**An order cannot leave `pending` without consent.** `market:createOrder` throws unless `confirmed` is true — invariant #4 enforced in the data layer, not only in the prompt.

---

## A note on `null`

Convex's `v.optional(...)` means *this key may be absent*, not *this key may be null*. An explicit JSON `null` fails the validator.

The Python side therefore strips `None` **at the call site**, not globally in the client — `dashboard:updateTask` uses `null` deliberately to clear a field, and a blanket strip would silently break it.

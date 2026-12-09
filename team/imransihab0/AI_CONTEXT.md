# Workspace — Imranul Islam Sihab (`@imransihab0`)

**Role**: Team Lead — agent, deterministic engines, data layer, API
**ID**: 232-35-733 · Group 17 · SE-331 Capstone, DIU

Read [`/AGENTS.md`](../../AGENTS.md) first. It holds the four invariants and the traps that are easy to fall into. This file covers only what is specific to my slice.

## What I own

```
backend/app/agent/     graph.py · loop.py · gemini.py · tools.py · intake.py · prompts.py
backend/app/tools/     landarea · fairprice · fertilizer · finance · season_plan · pest · …
backend/app/           main.py · config.py · db.py · convex_client.py · state.py
backend/scripts/       seed_convex · verify_stack · evaluate_scenarios
convex/                schema.ts and every server-side function
```

## The two things I must not break

**The tool whitelist is a shared contract.** `tools.py` is what the frontend's trace panel renders and what the eval scenarios assert against. Adding or renaming a tool is a conversation with the team, not a quiet commit.

**The NDJSON event shape is the other contract.** `status`, `tool_call`, `tool_result`, `final`, `error`, with exactly one terminal event per turn. Both engines must produce the same shape, or the client renders one of them wrong.

## Working notes

- Anything that produces a number the farmer sees goes in `app/tools/`, gets tests, and reaches the agent as a declared tool. Never in a prompt.
- `gemini.py` is the only module allowed to import the Google SDK. Keeping it there is what lets the whole agent be tested without a key.
- Bengali regex: `\w` and `\b` exclude Bengali combining marks. Use `_WORD_CHARS` from `intake.py`, and substring-match Bengali aliases because the nouns inflect.
- Convex `v.optional()` rejects explicit `null`. Strip `None` at the call site, not globally.
- A tool error is returned *to the model* as data, so it can fix its arguments and retry inside the same turn. Never raise out of the dispatcher.

## Commands

```bash
npm test          # 208 tests
npm run verify    # every layer, per dependency
npm run eval      # the 7 capstone scenarios
npm run seed      # rebuild the Convex marketplace
npm run ingest    # rebuild the corpus
```

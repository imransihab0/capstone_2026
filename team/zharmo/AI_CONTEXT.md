# Workspace — Sharmarke Abdi Abdullahi (`@zharmo`)

**Role**: Frontend Engineer — client, live trace, offline shell, bilingual UI
**ID**: 232-35-808 · Group 17 · SE-331 Capstone, DIU

Read [`/AGENTS.md`](../../AGENTS.md) and [`/docs/FRONTEND_DESIGN.md`](../../docs/FRONTEND_DESIGN.md) first.

## What I own

```
public/
  index.html        the shell
  styles.css        the whole design system
  sw.js             offline shell cache
  js/  api · chat · trace · panels · markdown · i18n · app
```

No framework, no bundler, no build step — that is a project constraint, not an omission. The client is served by the same FastAPI process as the API.

## The contract I consume

The agent streams **NDJSON**, one JSON object per line:

```
{"type":"status",      "text":"…", "node":"GeoAndSoilNode"}
{"type":"tool_call",   "tool":"geocode_location", "params":{…}, "node":"…"}
{"type":"tool_result", "tool":"…", "ms":2599, "result":{…}, "outcome":"success"}
{"type":"final",       "content":"…", "stop_reason":"stop"}
```

Exactly one terminal event (`final` or `error`) per turn. If I need a new field, I ask — it is a shared contract with the backend.

## Rules I must not relax

**Escape before you format.** Agent replies are model output and therefore untrusted. `markdown.js` escapes first and only then adds tags it wrote itself. No raw HTML passthrough, no images, no links — a link would be an open redirect authored by a language model.

**The status bar must stay honest.** No aggregate "OK". Each dependency reports for itself, and the agent pill reads the *last real API outcome*, not merely whether a key is configured.

**Never cache `/api/`.** The service worker caches the shell only. A stale price or forecast is worse than no answer.

**Failures expand themselves** in the trace panel. A silent error in a collapsed row is how a broken demo passes for a working one.

## Working notes

- Decode the stream with `TextDecoder({stream: true})` — a chunk boundary can fall mid-character in a Bengali grapheme.
- Figures use `.num` / `.mono` with `tabular-nums`, always.
- Touch targets ≥ 44 px; the rail becomes a bottom tab bar below 720 px.
- Wrap `localStorage` in `try/catch` — it throws outright in some contexts.
- Bump `VERSION` in `sw.js` when shipping CSS or JS changes, or clients keep the old shell for a load.
- Watch CSS specificity: `.view[data-active="true"]` outranks a bare `.console`, so a base-class `display` silently wins on source order. Display belongs to the state rules.

## Commands

```bash
npm run backend      # serves the client at http://127.0.0.1:8000
node --check public/js/app.js
```

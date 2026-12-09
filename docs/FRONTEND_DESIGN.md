# Agrisense — frontend design specification

SE-331 Capstone · DIU · Group 17 · Owner: Sharmarke Abdi Abdullahi (`@zharmo`)

---

## 1. Philosophy

**The interface is an instrument, not a brochure.**

Three ideas drive every decision in `public/`:

1. **Numbers are the product.** Every figure a farmer acts on is set in tabular monospace, so columns align and digits never change width mid-update. Prose is set in the system sans. The distinction is not decorative — it tells the reader which parts of the screen are data.

2. **Provenance is a surface, not a log.** The agent's tool calls, their latencies and their source documents get their own visual language and their own panel. The project's claim is that its numbers are traceable; hiding the trace in a console would make that claim unfalsifiable.

3. **It has to survive a village.** No web fonts, no icon fonts, no CSS framework, no build step. Three files plus seven ES modules, served from the same origin as the API, cached by a service worker, legible on a 400 px phone in daylight.

---

## 2. Tokens

Defined once on `:root` in `public/styles.css`. A committed dark theme — chosen deliberately rather than inherited from the viewer, so every colour is painted explicitly and contrast is checked once.

```css
--bg:         #0b0f14;   /* ground            */
--bg-raised:  #111720;   /* cards, surfaces   */
--bg-sunken:  #080b10;   /* rails, headers    */
--line:       #1e2834;   /* hairline          */
--line-strong:#2c3845;

--ink:        #e8eef5;   /* body              */
--ink-dim:    #93a4b8;   /* secondary         */
--ink-faint:  #64748b;   /* labels, meta      */

--accent:     #4ade80;   /* signal green      */
--warn:       #fbbf24;
--danger:     #f87171;
--info:       #60a5fa;
```

Signal colours are **status, not decoration**: green means verified or healthy, amber means degraded or overpriced, red means failed or implausible. A colour never appears for emphasis alone.

### Type

| Role | Stack | Note |
|---|---|---|
| Prose | `-apple-system, "Segoe UI", Roboto, "Noto Sans Bengali", system-ui` | No web font: a font request is a round-trip a 2G link cannot spare |
| Figures | `ui-monospace, SFMono-Regular, Menlo, Consolas` | With `font-variant-numeric: tabular-nums` |
| Bengali | `"Noto Sans Bengali", "Hind Siliguri"` first when `html[lang="bn"]` | Plus slightly looser leading, which Bengali needs at the same size |

---

## 3. Layout

```
┌──────────────────────────────────────────────────────────────┐
│ AGRISENSE   ● convex ● gemini ● kb 195 ● ml   [engine] EN/বাং │  status bar
├────┬────────────────────────────────┬────────────────────────┤
│ ▣  │  conversation                  │  agent trace           │
│ ▦  │                                │  ● IntakeNode          │
│ ▤  │  …                             │    ✓ parse message 0ms │
│ ≡  │                                │  ● GeoAndSoilNode      │
│    ├────────────────────────────────┤    ✓ locate farm 2599ms│
│ ⓘ  │  composer                      │  …                     │
└────┴────────────────────────────────┴────────────────────────┘
```

Five views behind one icon rail: **Console**, **Season plan**, **Fair-price market**, **Audit trail**, **How it works**.

### The status bar is the honesty contract

Each dependency reports for itself. There is deliberately **no aggregate "ok"** — a session silently running on the offline fallback must not look like a healthy one.

| Pill | Green | Amber | Red |
|---|---|---|---|
| `convex` | Live deployment answering | Configured but falling back to SQLite | — |
| `gemini` / `llm error` | Last call succeeded | Last call failed — answers fall back to the graph | No API key configured |
| `kb` | *n* chunks ingested | — | Corpus empty |
| `ml` | Service reachable | Offline — agent reports rather than guesses |

The agent pill reads the **last real API outcome**, not merely whether a key is present: a key can authenticate while its project is not entitled to generate, and claiming health on configuration alone is exactly the dishonesty the bar exists to prevent.

---

## 4. The trace panel

Tool calls are grouped by the pipeline node that made them, which turns a flat log into something readable: under the deterministic engine the groups are the graph's nodes in order.

```
● GeoAndSoilNode
  │ ✓ locate farm                 2599 ms
  │ ✓ read soil map                  0 ms
  │ ✓ read AWD map                   0 ms
● LiveWeatherNode
  │ ✓ live forecast                667 ms
```

Each row expands to its arguments and its result. **Failures expand themselves** — a silent error in a collapsed row is how a broken demo gets mistaken for a working one.

Below 1080 px the panel becomes a slide-over sheet; the toggle lives in the status bar.

---

## 5. Component rules

**Tables.** Every table sits in an `overflow-x: auto` wrapper so a wide comparison scrolls itself rather than the page. A cell whose content is purely numeric is detected and right-aligned in tabular figures automatically.

**Citations.** A strip of source pills beneath an answer, built from what the knowledge-base calls actually returned — never from the model claiming a source. Web-sourced chunks render amber and labelled unverified.

**Agent controls.** The backend emits tokens (`[[BUTTON:…]]`, `[[CONFIRM_PAY:…]]`, `[[CALL:…]]`); the client strips them from the prose and renders real controls. The farmer never sees protocol.

**The confirmation dialog.** A payment token opens a Yes/No dialog that **does not pay**. On confirmation it sends an explicit confirmation *message*, so the charge is still made by the agent through its audited tool — one code path, one audit trail, for every payment.

**Touch targets** are at least 44 px. On narrow screens the icon rail moves to the bottom as a tab bar, where a thumb can reach it, with `env(safe-area-inset-bottom)` respected.

---

## 6. Rendering model output safely

Agent replies are model output, therefore untrusted input. `markdown.js` follows one absolute rule: **escape first, then add markup.** Every transformation runs over already-escaped text and can only introduce tags the module itself wrote.

Deliberately unsupported: raw HTML passthrough, images, and links — a link would be an open redirect authored by a language model.

---

## 7. Offline behaviour

The service worker caches the shell and serves it cache-first, revalidating in the background. **`/api/` is never cached**: a stale price or a stale forecast is worse than no answer, and currency is the entire point of the system.

With no cached shell and no network, the worker returns a plain explanatory response rather than a browser error page.

---

## 8. Accessibility

- Semantic landmarks (`header`, `nav`, `main`, `aside`) and a `role="log"` live region for the conversation.
- Every icon-only control carries an `aria-label`; the rail also shows a hover tooltip, because icons alone are a guessing game.
- `:focus-visible` is styled explicitly in the accent colour.
- `prefers-reduced-motion` disables animation and smooth scrolling.
- Body text meets WCAG AA against the ground; `--ink-faint` is reserved for non-essential labels.

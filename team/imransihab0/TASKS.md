# Tasks — Imranul Islam Sihab (`@imransihab0`)

## Done

- [x] Deterministic land-area engine, with the 33/50-decimal district bigha
- [x] Deterministic fair-price engine: per-common-unit pricing, median benchmarking, basket swaps
- [x] Deterministic fertilizer engine reading published BARC rates from the corpus
- [x] Convex schema, server-side functions, and a typed HTTP client
- [x] Convex-primary persistence with a SQLite mirror and *loud* degradation
- [x] Gemini adapter: schema translation, bounded tool-calling, honest error mapping
- [x] The deterministic Agent Graph — 11 nodes, synthesis with no tool surface
- [x] ReAct loop with failover to the graph when the model is unreachable
- [x] Deterministic intake for English, Bengali script and romanised Bengali
- [x] 28-tool whitelist with argument filtering and the confirmation gate
- [x] Audit trail: one row per tool call, surfaced live and read back from the database
- [x] FastAPI surface with per-dependency health reporting
- [x] `verify_stack` and the 7-scenario evaluation suite
- [x] 208 tests

## Next

- [ ] Expand published fertilizer doses beyond the current eight crops
- [ ] Upazila-level resolution for soil and AWD lookups, not district
- [ ] Persist `weatherAlerts` from the alert watcher rather than recomputing each poll
- [ ] A scenario covering the livestock path end to end
- [ ] Rate-limit `web_search` and cache its results per session

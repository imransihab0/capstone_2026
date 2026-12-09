# Workspace — Imtiaz Ibna Kamal (`@imtiazdeepto`)

**Role**: ML Engineer — datasets, four-algorithm comparison, inference microservice
**ID**: 232-35-680 · Group 17 · SE-331 Capstone, DIU

Read [`/AGENTS.md`](../../AGENTS.md) first.

## What I own

```
services/ml-inference/
  app/main.py        FastAPI routes and latency middleware
  app/pipeline.py    the trained pipelines
  app/schemas.py     request and response contracts
  tests/
```

## How my service is consumed

`backend/app/tools/mlservice.py` wraps my endpoints, and `predict_crop_suitability` is one of the agent's 28 whitelisted tools. In the deterministic Agent Graph it runs as the **SuitabilityNode**, fed temperature, humidity and rainfall from the live Open-Meteo forecast.

Two consequences I have to respect:

**My response schema is a contract.** `top_crop`, `alternative_crops`, `confidence_score`, `verdict`, `algorithm_used` are read by the agent and rendered by the client. Changing a field name breaks both.

**Being offline must stay detectable.** The wrapper reports `ml_service_unreachable` and the agent relays that rather than guessing. I must never return a default or a placeholder prediction to "be helpful" — a silently-defaulted ranking reads exactly like a real one, and that is the failure mode the whole project exists to prevent.

## Working notes

- Run on port **8001**; the backend owns 8000.
- macOS: XGBoost needs OpenMP — `brew install libomp`.
- Report the model actually used in `algorithm_used`. The agent cites it as a trained statistical model, not a language model, and that claim has to be true.
- Keep `GET /models/compare` current. It is the capstone's comparative-evaluation objective, and an examiner will ask for it.

## Commands

```bash
npm run ml                                        # start the service
cd services/ml-inference && .venv/bin/python -m pytest -q
curl http://127.0.0.1:8001/api/v1/models/compare
```

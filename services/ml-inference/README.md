# Agrisense — ML inference microservice

SE-331 Capstone · DIU · Group 17 · Owner: Imtiaz Ibna Kamal (`@imtiazdeepto`)

The capstone's four-algorithm comparative study, exposed over FastAPI. The agent treats it as one more whitelisted, deterministic tool — and reports it as offline rather than guessing when it is not running.

---

## Running it

```bash
cd services/ml-inference
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt

# macOS only: XGBoost links against the OpenMP runtime
brew install libomp

.venv/bin/uvicorn app.main:app --reload --port 8001
```

Or from the repository root: `npm run ml`.

Health check: <http://127.0.0.1:8001/api/v1/health> · Interactive docs: `/docs`

---

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/health` | Liveness and uptime |
| `POST` | `/api/v1/predict/crop-suitability` | Rank crops from soil nutrients and seasonal climate |
| `POST` | `/api/v1/predict/price-status` | Flag a price anomaly on an input listing |
| `GET` | `/api/v1/models/compare` | The cross-validated four-algorithm benchmark table |

```bash
curl -X POST http://127.0.0.1:8001/api/v1/predict/crop-suitability \
  -H 'Content-Type: application/json' \
  -d '{"soil_n":45,"soil_p":22,"soil_k":35,"soil_ph":6.5,
       "temperature":24,"humidity":78,"rainfall":120}'
```

---

## How the agent uses it

`backend/app/tools/mlservice.py` wraps these endpoints, and `predict_crop_suitability` is one of the 28 whitelisted tools. In the deterministic Agent Graph it is the **SuitabilityNode**, fed temperature, humidity and rainfall from the live Open-Meteo forecast.

Two rules the wrapper enforces:

- **A prediction is attributed as a trained statistical model, not a language model.** The agent is instructed to cite it that way.
- **An unreachable service is reported, never substituted.** The tool returns `ml_service_unreachable` with the command to start it, and the agent relays that rather than inventing a ranking. A silently-defaulted prediction would read exactly like a real one.

---

## Datasets, Training & Notebook

| Artifact | Purpose |
|---|---|
| `data/generate_datasets.py` | Deterministic generator (`SEED = 42`) calibrated to SRDI, BARC FRG, DAE/BRRI, BBS & BADC/DAM baselines |
| `data/crop_suitability_bd.csv` | **2,400 rows × 15 cols** (8 crops × 300 rows, 10 AEZs, 34 districts, 0 nulls) |
| `data/retail_input_prices_bd.csv` | **1,200 rows × 13 cols** (12 districts, 16 farm inputs; `fair` / `overpriced` / `suspiciously_low`) |
| `train.py` | Fits 80/20 stratified `ColumnTransformer` + `RandomForestClassifier` pipelines and saves compressed `.joblib` artifacts |
| `models/crop_suitability_rf.joblib` | Serialized crop suitability model + Q25–Q75 yield ranges |
| `models/price_status_rf.joblib` | Serialized price anomaly classifier (`PriceAnomalyRF-v1.2`) |
| `notebooks/train_and_evaluate.ipynb` | Executed notebook with 4-algorithm comparison, classification report, and confusion matrices |

```bash
python3 data/generate_datasets.py   # regenerate both Bangladesh CSV datasets
python3 train.py                      # retrain & serialize .joblib models
python3 tests/test_inference.py       # run all 7 ML unit tests
```

---

## The comparison

The capstone objective is a comparative evaluation, not a single model: Random Forest, XGBoost, logistic/linear regression and SVM, scored on cross-validated accuracy, precision, recall and F1. `GET /api/v1/models/compare` returns that table, and the agent will surface it when asked a methodology question — which is a question an examiner asks, not a farmer.

---

## Deploying to Render + Connecting to Vercel

1. On **Render**, create a **New Web Service** (or Blueprint via `/render.yaml`) connected to this repository:
   - **Root Directory**: `services/ml-inference`
   - **Environment / Runtime**: `Docker` (uses `services/ml-inference/Dockerfile`)
   - **Health Check Path**: `/api/v1/health`
2. Once deployed, open your **Vercel** project → **Settings → Environment Variables** and add the
   service's own URL. The deployed instance for this capstone is
   `https://ml-prediction-capstone-2026.onrender.com`:
   ```env
   ML_INFERENCE_URL=https://ml-prediction-capstone-2026.onrender.com/api/v1
   ```
   The `/api/v1` suffix is optional — `_ml_base_url()` in `backend/app/tools/mlservice.py`
   appends it when missing — but writing it in full keeps the variable self-explanatory.
3. Redeploy Vercel so the backend routes all live predictions to the Render `.joblib` microservice.

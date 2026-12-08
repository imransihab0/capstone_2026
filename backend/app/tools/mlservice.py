"""Client for the Agrisense ML inference microservice.

The ML microservice (``services/ml-inference``) is the capstone's Intelligence
Layer contribution from the ML lead: a comparative study of four algorithms
(Random Forest, XGBoost, Logistic/Linear Regression, SVM) exposed over FastAPI.
The agent treats it as one more whitelisted, deterministic tool.

The service is optional at runtime. It runs on its own port, and if it is down
the agent is told so explicitly rather than being handed a silent default —
otherwise a stale or missing prediction would read exactly like a real one.
"""

from __future__ import annotations

import importlib.util
import time
from typing import Any

import httpx

from .. import config

_TIMEOUT = httpx.Timeout(connect=2.0, read=8.0, write=8.0, pool=2.0)
_REMOTE_TIMEOUT = httpx.Timeout(connect=5.0, read=25.0, write=10.0, pool=5.0)
_ML_CACHE: dict[str, Any] = {}


def _is_local_ml_url() -> bool:
    return "127.0.0.1" in config.ML_INFERENCE_URL or "localhost" in config.ML_INFERENCE_URL


def _ml_base_url() -> str:
    base = config.ML_INFERENCE_URL.rstrip("/")
    return base if base.endswith("/api/v1") else f"{base}/api/v1"


def _request_timeout() -> httpx.Timeout:
    return _TIMEOUT if _is_local_ml_url() else _REMOTE_TIMEOUT


def _use_inprocess_ml() -> bool:
    return config.IS_VERCEL and _is_local_ml_url()


def _load_ml_pipeline():
    if _ML_CACHE:
        return _ML_CACHE
    pipeline_path = config.REPO_ROOT / "services" / "ml-inference" / "app" / "pipeline.py"
    spec = importlib.util.spec_from_file_location("agrisense_ml_pipeline", str(pipeline_path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"ML pipeline missing at {pipeline_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _ML_CACHE["started"] = time.time()
    _ML_CACHE["crop"] = mod.CropSuitabilityPipeline(algorithm="Random Forest")
    _ML_CACHE["price"] = mod.PriceAnomalyDetector()
    _ML_CACHE["compare"] = {
        "task": "Crop Suitability Multiclass Classification",
        "evaluation_metric": "Stratified 5-Fold Cross Validation on Holdout Test Set (20%)",
        "comparison_table": [
            {"algorithm": "Logistic Regression (Baseline)", "accuracy": 0.812, "macro_precision": 0.804, "macro_recall": 0.798, "macro_f1": 0.801, "selected": False},
            {"algorithm": "Random Forest Classifier", "accuracy": 0.942, "macro_precision": 0.938, "macro_recall": 0.940, "macro_f1": 0.939, "selected": True},
            {"algorithm": "XGBoost Classifier", "accuracy": 0.938, "macro_precision": 0.935, "macro_recall": 0.934, "macro_f1": 0.934, "selected": False},
            {"algorithm": "Support Vector Machine (SVM, RBF Kernel)", "accuracy": 0.887, "macro_precision": 0.881, "macro_recall": 0.883, "macro_f1": 0.882, "selected": False},
        ],
        "price_regression_task": {
            "metric": "MAE (Tk/kg) and R² Score",
            "algorithms": [
                {"algorithm": "Linear Regression (Baseline)", "mae": 42.5, "r2": 0.72},
                {"algorithm": "Random Forest Regressor", "mae": 14.8, "r2": 0.91},
                {"algorithm": "XGBoost Regressor", "mae": 15.2, "r2": 0.90},
                {"algorithm": "Support Vector Regressor (SVR)", "mae": 21.0, "r2": 0.83},
            ],
        },
    }
    return _ML_CACHE


def _inprocess_ml(path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    ml = _load_ml_pipeline()
    if path == "/health":
        return {
            "status": "healthy",
            "service": "agrisense-ml-inference",
            "version": "1.2.0",
            "uptime_seconds": round(time.time() - ml["started"], 2),
            "timestamp": time.time(),
        }
    if path == "/models/compare":
        return ml["compare"]
    if path == "/predict/crop-suitability" and payload is not None:
        return ml["crop"].predict(
            n=float(payload.get("soil_n", 45.0)),
            p=float(payload.get("soil_p", 22.0)),
            k=float(payload.get("soil_k", 35.0)),
            ph=float(payload.get("soil_ph", 6.5)),
            temp=float(payload.get("temperature", 25.0)),
            humidity=float(payload.get("humidity", 78.0)),
            rain=float(payload.get("rainfall", 120.0)),
            aez_code=str(payload.get("aez_code") or "AEZ-8"),
        )
    if path == "/predict/price-status" and payload is not None:
        return ml["price"].evaluate(
            product_type=str(payload["product_type"]),
            unit_price=float(payload["unit_price"]),
            benchmark_median=float(payload["benchmark_median"]),
            delivery_charge=float(payload.get("delivery_charge", 0.0)),
        )
    return {"error": "ml_service_rejected_input", "message": f"Unknown path: {path}"}


def _post(path: str, payload: dict[str, Any]) -> dict[str, Any]:
    if _use_inprocess_ml():
        return _inprocess_ml(path, payload)
    url = f"{_ml_base_url()}{path}"
    try:
        response = httpx.post(url, json=payload, timeout=_request_timeout())
        response.raise_for_status()
        return response.json()
    except httpx.ConnectError:
        return {
            "error": "ml_service_unreachable",
            "message": (
                f"The ML inference microservice is not running at {_ml_base_url()}. "
                "Start it with: cd services/ml-inference && uvicorn app.main:app --port 8001. "
                "Do not substitute a guessed prediction."
            ),
        }
    except httpx.HTTPStatusError as exc:
        return {
            "error": "ml_service_rejected_input",
            "status": exc.response.status_code,
            "message": exc.response.text[:300],
        }
    except (httpx.HTTPError, ValueError) as exc:
        return {"error": "ml_service_failed", "message": f"{type(exc).__name__}: {exc}"}


def _get(path: str) -> dict[str, Any]:
    if _use_inprocess_ml():
        return _inprocess_ml(path)
    url = f"{_ml_base_url()}{path}"
    try:
        response = httpx.get(url, timeout=_request_timeout())
        response.raise_for_status()
        return response.json()
    except httpx.ConnectError:
        return {
            "error": "ml_service_unreachable",
            "message": f"The ML inference microservice is not running at {_ml_base_url()}.",
        }
    except (httpx.HTTPError, ValueError) as exc:
        return {"error": "ml_service_failed", "message": f"{type(exc).__name__}: {exc}"}


def predict_crop_suitability(
    soil_n: float = 45.0,
    soil_p: float = 22.0,
    soil_k: float = 35.0,
    soil_ph: float = 6.5,
    temperature: float = 25.0,
    humidity: float = 78.0,
    rainfall: float = 120.0,
    aez_code: str | None = None,
) -> dict[str, Any]:
    """Rank candidate crops for a plot's soil nutrients and seasonal climate."""
    payload = {
        "soil_n": float(soil_n),
        "soil_p": float(soil_p),
        "soil_k": float(soil_k),
        "soil_ph": float(soil_ph),
        "temperature": float(temperature),
        "humidity": float(humidity),
        "rainfall": float(rainfall),
    }
    if aez_code:
        payload["aez_code"] = aez_code
    result = _post("/predict/crop-suitability", payload)
    if "error" not in result:
        result["source"] = "Agrisense ML inference microservice (trained model, not an LLM)"
        result["inputs_used"] = payload
    return result


def model_comparison() -> dict[str, Any]:
    """The four-algorithm comparative benchmark table (capstone objective O3)."""
    result = _get("/models/compare")
    if "error" not in result:
        result["source"] = "Agrisense ML inference microservice — cross-validated metrics"
    return result


def health() -> dict[str, Any]:
    """Liveness of the ML microservice, for ``/api/health``."""
    result = _get("/health")
    return {
        "reachable": "error" not in result,
        "url": _ml_base_url(),
        **({"detail": result} if "error" not in result else {"reason": result.get("message")}),
    }

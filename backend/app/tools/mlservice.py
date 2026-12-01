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

from typing import Any

import httpx

from .. import config

_TIMEOUT = httpx.Timeout(connect=2.0, read=8.0, write=8.0, pool=2.0)


def _post(path: str, payload: dict[str, Any]) -> dict[str, Any]:
    url = f"{config.ML_INFERENCE_URL}{path}"
    try:
        response = httpx.post(url, json=payload, timeout=_TIMEOUT)
        response.raise_for_status()
        return response.json()
    except httpx.ConnectError:
        return {
            "error": "ml_service_unreachable",
            "message": (
                f"The ML inference microservice is not running at {config.ML_INFERENCE_URL}. "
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
    url = f"{config.ML_INFERENCE_URL}{path}"
    try:
        response = httpx.get(url, timeout=_TIMEOUT)
        response.raise_for_status()
        return response.json()
    except httpx.ConnectError:
        return {
            "error": "ml_service_unreachable",
            "message": f"The ML inference microservice is not running at {config.ML_INFERENCE_URL}.",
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
        "url": config.ML_INFERENCE_URL,
        **({"detail": result} if "error" not in result else {"reason": result.get("message")}),
    }

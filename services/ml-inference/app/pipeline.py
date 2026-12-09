"""Inference Pipeline & Joblib Model Loader for Agrisense ML Service.

Loads pre-trained Random Forest pipelines serialized as .joblib artifacts:
- services/ml-inference/models/crop_suitability_rf.joblib
- services/ml-inference/models/price_status_rf.joblib

If scikit-learn / joblib are unavailable (e.g. ultra-slim serverless deploy),
falls back cleanly to calibrated BARC/BRRI agronomic bounds and reports the
fallback honestly in `algorithm_used`.

Author: Imtiaz Ibna Kamal (@imtiazdeepto)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple

try:
    import joblib
    import pandas as pd
except ImportError:
    joblib = None
    pd = None

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"


class CropSuitabilityPipeline:
    """Inference pipeline for crop suitability matching and yield estimation."""

    SUPPORTED_CROPS = [
        {
            "name": "Boro Rice (BRRI dhan28/29)",
            "n_opt": (40, 80),
            "p_opt": (20, 45),
            "k_opt": (30, 60),
            "ph_opt": (5.5, 7.2),
            "temp_opt": (20, 32),
            "rain_opt": (100, 250),
            "yield_range": "5.5 - 6.5 MT/ha",
        },
        {
            "name": "Aman Rice (BRRI dhan87)",
            "n_opt": (35, 70),
            "p_opt": (15, 35),
            "k_opt": (25, 50),
            "ph_opt": (5.5, 7.0),
            "temp_opt": (24, 34),
            "rain_opt": (180, 400),
            "yield_range": "4.8 - 5.8 MT/ha",
        },
        {
            "name": "Wheat (BARI Gom-33)",
            "n_opt": (50, 90),
            "p_opt": (25, 50),
            "k_opt": (35, 65),
            "ph_opt": (6.0, 7.5),
            "temp_opt": (15, 25),
            "rain_opt": (40, 100),
            "yield_range": "3.5 - 4.5 MT/ha",
        },
        {
            "name": "Hybrid Maize (BARI Hybrid Maize-9)",
            "n_opt": (60, 120),
            "p_opt": (30, 60),
            "k_opt": (40, 80),
            "ph_opt": (5.8, 7.5),
            "temp_opt": (22, 35),
            "rain_opt": (80, 200),
            "yield_range": "8.0 - 10.5 MT/ha",
        },
        {
            "name": "Potato (Diamant)",
            "n_opt": (50, 100),
            "p_opt": (30, 65),
            "k_opt": (45, 90),
            "ph_opt": (5.2, 6.8),
            "temp_opt": (15, 24),
            "rain_opt": (30, 80),
            "yield_range": "22.0 - 28.0 MT/ha",
        },
    ]

    def __init__(self, algorithm: str = "Random Forest"):
        self.algorithm = algorithm
        self.version = "1.2.0"
        self._artifact: Dict[str, Any] | None = None
        self.uses_joblib = False
        self._load_joblib()

    def _load_joblib(self) -> None:
        model_path = MODELS_DIR / "crop_suitability_rf.joblib"
        if joblib is not None and pd is not None and model_path.exists():
            self._artifact = joblib.load(model_path)
            self.version = str(self._artifact.get("model_version", self.version))
            self.algorithm = str(self._artifact.get("algorithm_used", self.algorithm))
            self.uses_joblib = True

    def _score_parameter(self, val: float, opt_range: Tuple[float, float]) -> float:
        low, high = opt_range
        if low <= val <= high:
            return 1.0
        dist = min(abs(val - low), abs(val - high))
        spread = (high - low) or 1.0
        return max(0.1, 1.0 - (dist / spread))

    def _soil_health_notes(self, n: float, ph: float) -> str:
        soil_notes: List[str] = []
        if ph < 5.5:
            soil_notes.append(
                "Acidic soil detected: Agricultural lime (dolomite) application recommended."
            )
        elif ph > 7.5:
            soil_notes.append(
                "Alkaline soil detected: Organic compost and Gypsum addition recommended."
            )
        else:
            soil_notes.append("Soil pH is optimal for target field crops.")

        if n < 40:
            soil_notes.append("Nitrogen levels are low: Ensure split application of Urea.")
        return " ".join(soil_notes)

    def predict(
        self,
        n: float,
        p: float,
        k: float,
        ph: float,
        temp: float,
        humidity: float,
        rain: float,
        aez_code: str = "AEZ-8",
    ) -> Dict[str, Any]:
        if self._artifact is not None and pd is not None:
            scored_crops = self._predict_with_joblib(
                n=n, p=p, k=k, ph=ph, temp=temp, humidity=humidity, rain=rain, aez_code=aez_code
            )
            algo_label = self.algorithm
        else:
            scored_crops = self._predict_fallback(
                n=n, p=p, k=k, ph=ph, temp=temp, rain=rain
            )
            algo_label = f"{self.algorithm} (BARC Agronomic Fallback)"

        scored_crops.sort(key=lambda x: x["confidence_score"], reverse=True)
        for rank, item in enumerate(scored_crops, start=1):
            item["suitability_rank"] = rank

        top = scored_crops[0]
        alternatives = scored_crops[1:3]

        if top["confidence_score"] >= 0.80:
            verdict = "Highly Suitable"
        elif top["confidence_score"] >= 0.45:
            verdict = "Moderately Suitable"
        else:
            verdict = "Marginally Suitable"

        return {
            "model_version": self.version,
            "algorithm_used": algo_label,
            "top_crop": top,
            "alternative_crops": alternatives,
            "verdict": verdict,
            "soil_health_notes": self._soil_health_notes(n=n, ph=ph),
        }

    def _predict_with_joblib(
        self,
        n: float,
        p: float,
        k: float,
        ph: float,
        temp: float,
        humidity: float,
        rain: float,
        aez_code: str,
    ) -> List[Dict[str, Any]]:
        assert self._artifact is not None and pd is not None
        row = pd.DataFrame(
            [
                {
                    "soil_n": float(n),
                    "soil_p": float(p),
                    "soil_k": float(k),
                    "soil_ph": float(ph),
                    "temperature": float(temp),
                    "humidity": float(humidity),
                    "rainfall": float(rain),
                    "aez_code": aez_code or "AEZ-8",
                }
            ]
        )
        pipeline = self._artifact["pipeline"]
        classes = self._artifact["classes"]
        yield_ranges = self._artifact.get("yield_ranges", {})
        probs = pipeline.predict_proba(row)[0]

        scored: List[Dict[str, Any]] = []
        for crop_name, prob in zip(classes, probs):
            scored.append(
                {
                    "crop_name": str(crop_name),
                    "confidence_score": round(float(prob), 4),
                    "predicted_yield_range": yield_ranges.get(crop_name, "3.5 - 6.5 MT/ha"),
                }
            )
        return scored

    def _predict_fallback(
        self, n: float, p: float, k: float, ph: float, temp: float, rain: float
    ) -> List[Dict[str, Any]]:
        scored_crops: List[Dict[str, Any]] = []
        for crop in self.SUPPORTED_CROPS:
            n_score = self._score_parameter(n, crop["n_opt"])
            p_score = self._score_parameter(p, crop["p_opt"])
            k_score = self._score_parameter(k, crop["k_opt"])
            ph_score = self._score_parameter(ph, crop["ph_opt"])
            temp_score = self._score_parameter(temp, crop["temp_opt"])
            rain_score = self._score_parameter(rain, crop["rain_opt"])

            total_score = (
                ph_score * 0.25
                + temp_score * 0.20
                + rain_score * 0.20
                + n_score * 0.15
                + p_score * 0.10
                + k_score * 0.10
            )
            confidence = min(0.99, max(0.40, round(total_score, 4)))
            scored_crops.append(
                {
                    "crop_name": crop["name"],
                    "confidence_score": confidence,
                    "predicted_yield_range": crop["yield_range"],
                }
            )
        return scored_crops


class PriceAnomalyDetector:
    """Evaluates unit prices against district benchmark medians using trained RF .joblib."""

    def __init__(self) -> None:
        self._artifact: Dict[str, Any] | None = None
        self.uses_joblib = False
        self._load_joblib()

    def _load_joblib(self) -> None:
        model_path = MODELS_DIR / "price_status_rf.joblib"
        if joblib is not None and pd is not None and model_path.exists():
            self._artifact = joblib.load(model_path)
            self.uses_joblib = True

    def evaluate(
        self,
        product_type: str,
        unit_price: float,
        benchmark_median: float,
        delivery_charge: float = 0.0,
    ) -> Dict[str, Any]:
        if benchmark_median <= 0:
            return {
                "product_type": product_type,
                "unit_price": unit_price,
                "benchmark_median": benchmark_median,
                "price_status": "fair",
                "variance_percentage": 0.0,
                "recommendation": "No benchmark historical data available.",
                "model_name": "PriceAnomalyRF-v1.2" if self.uses_joblib else "PriceAnomalyRuleEngine-v1",
            }

        diff = unit_price - benchmark_median
        variance_pct = round((diff / benchmark_median) * 100.0, 2)

        if self._artifact is not None and pd is not None:
            row = pd.DataFrame(
                [
                    {
                        "product_type": str(product_type).lower(),
                        "effective_unit_price_bdt": float(unit_price),
                        "benchmark_median_bdt": float(benchmark_median),
                        "variance_percentage": float(variance_pct),
                        "delivery_charge_bdt": float(delivery_charge or 0.0),
                    }
                ]
            )
            status = str(self._artifact["pipeline"].predict(row)[0])
            model_name = str(self._artifact.get("model_name", "PriceAnomalyRF-v1.2"))
        else:
            if variance_pct > 25.0:
                status = "overpriced"
            elif variance_pct < -40.0:
                status = "suspiciously_low"
            else:
                status = "fair"
            model_name = "PriceAnomalyRuleEngine-v1"

        if status == "overpriced":
            rec = (
                f"This listing is {variance_pct}% above the district median "
                f"(Tk {benchmark_median}/unit). Consider alternative sellers."
            )
        elif status == "suspiciously_low":
            rec = (
                f"Price is {abs(variance_pct)}% below normal rates. "
                "Verify product seal and packaging with the dealer before use."
            )
        else:
            rec = f"Price is within normal competitive range (variance: {variance_pct}%)."

        return {
            "product_type": product_type,
            "unit_price": unit_price,
            "benchmark_median": benchmark_median,
            "price_status": status,
            "variance_percentage": variance_pct,
            "recommendation": rec,
            "model_name": model_name,
        }

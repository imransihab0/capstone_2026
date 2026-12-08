"""Fast Training Script for Agrisense ML Models (.joblib artifacts).

Reads the prepared Bangladesh agricultural datasets:
- services/ml-inference/data/crop_suitability_bd.csv
- services/ml-inference/data/retail_input_prices_bd.csv

Trains production Random Forest pipelines on an 80/20 stratified split,
reports hold-out test accuracy and inference latency, and serializes:
- services/ml-inference/models/crop_suitability_rf.joblib
- services/ml-inference/models/price_status_rf.joblib

Usage:
    python3 services/ml-inference/train.py

Author: Imtiaz Ibna Kamal (@imtiazdeepto)
"""

from __future__ import annotations

import time
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"


def train_crop_model() -> dict:
    df = pd.read_csv(DATA_DIR / "crop_suitability_bd.csv")

    feature_cols = [
        "soil_n",
        "soil_p",
        "soil_k",
        "soil_ph",
        "temperature",
        "humidity",
        "rainfall",
        "aez_code",
    ]
    X = df[feature_cols]
    y = df["crop_label"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, stratify=y, random_state=42
    )

    num_cols = ["soil_n", "soil_p", "soil_k", "soil_ph", "temperature", "humidity", "rainfall"]
    cat_cols = ["aez_code"]

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), num_cols),
            ("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols),
        ]
    )

    pipeline = Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            (
                "classifier",
                RandomForestClassifier(
                    n_estimators=150,
                    max_depth=16,
                    min_samples_leaf=2,
                    random_state=42,
                    n_jobs=-1,
                ),
            ),
        ]
    )

    t0 = time.perf_counter()
    pipeline.fit(X_train, y_train)
    train_sec = time.perf_counter() - t0

    preds = pipeline.predict(X_test)
    acc = accuracy_score(y_test, preds)

    # Compute per-crop realistic yield range from dataset
    yield_ranges = {}
    for crop_name, grp in df.groupby("crop_label"):
        q25 = grp["expected_yield_mt_ha"].quantile(0.25)
        q75 = grp["expected_yield_mt_ha"].quantile(0.75)
        yield_ranges[crop_name] = f"{q25:.1f} - {q75:.1f} MT/ha"

    artifact = {
        "model_version": "1.2.0",
        "algorithm_used": "Random Forest Classifier (scikit-learn)",
        "feature_cols": feature_cols,
        "classes": list(pipeline.classes_),
        "yield_ranges": yield_ranges,
        "test_accuracy": round(float(acc), 4),
        "train_rows": len(X_train),
        "test_rows": len(X_test),
        "pipeline": pipeline,
    }

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = MODELS_DIR / "crop_suitability_rf.joblib"
    joblib.dump(artifact, out_path, compress=3)

    print(f"[Crop Model] Saved -> {out_path}")
    print(f"  Train/Test: {len(X_train)}/{len(X_test)} rows | Fit time: {train_sec:.2f}s | Test Accuracy: {acc:.4f}")
    return artifact


def train_price_model() -> dict:
    df = pd.read_csv(DATA_DIR / "retail_input_prices_bd.csv")

    feature_cols = [
        "product_type",
        "effective_unit_price_bdt",
        "benchmark_median_bdt",
        "variance_percentage",
        "delivery_charge_bdt",
    ]
    X = df[feature_cols]
    y = df["price_status"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, stratify=y, random_state=42
    )

    num_cols = [
        "effective_unit_price_bdt",
        "benchmark_median_bdt",
        "variance_percentage",
        "delivery_charge_bdt",
    ]
    cat_cols = ["product_type"]

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), num_cols),
            ("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols),
        ]
    )

    pipeline = Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            (
                "classifier",
                RandomForestClassifier(
                    n_estimators=100,
                    max_depth=12,
                    random_state=42,
                    n_jobs=-1,
                ),
            ),
        ]
    )

    t0 = time.perf_counter()
    pipeline.fit(X_train, y_train)
    train_sec = time.perf_counter() - t0

    preds = pipeline.predict(X_test)
    acc = accuracy_score(y_test, preds)

    artifact = {
        "model_version": "1.2.0",
        "model_name": "PriceAnomalyRF-v1.2",
        "feature_cols": feature_cols,
        "classes": list(pipeline.classes_),
        "test_accuracy": round(float(acc), 4),
        "train_rows": len(X_train),
        "test_rows": len(X_test),
        "pipeline": pipeline,
    }

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = MODELS_DIR / "price_status_rf.joblib"
    joblib.dump(artifact, out_path, compress=3)

    print(f"[Price Model] Saved -> {out_path}")
    print(f"  Train/Test: {len(X_train)}/{len(X_test)} rows | Fit time: {train_sec:.2f}s | Test Accuracy: {acc:.4f}")
    return artifact


def main() -> None:
    crop_art = train_crop_model()
    price_art = train_price_model()

    # Quick prediction smoke check
    sample_crop = pd.DataFrame([{
        "soil_n": 60.0,
        "soil_p": 30.0,
        "soil_k": 45.0,
        "soil_ph": 6.5,
        "temperature": 25.0,
        "humidity": 80.0,
        "rainfall": 150.0,
        "aez_code": "AEZ-8",
    }])
    probs = crop_art["pipeline"].predict_proba(sample_crop)[0]
    top_idx = probs.argmax()
    print(f"Smoke test crop prediction: {crop_art['classes'][top_idx]} (conf={probs[top_idx]:.4f})")


if __name__ == "__main__":
    main()

# Agrisense — Bangladesh Agricultural ML Datasets

**Owner**: Imtiaz Ibna Kamal (`@imtiazdeepto`) · ID `232-35-680` · SE-331 Group 17

Prepared tabular datasets calibrated to published Government of Bangladesh agronomic and market baselines for training and cross-validating the four-algorithm ML suite (Logistic/Linear Regression, Random Forest, XGBoost, SVM/SVR).

---

## 1. Provenance & Calibration Sources

| Domain | Source | Used For |
|---|---|---|
| **Soil pH & Nutrient Priors** | SRDI *Soil Fertility Atlas Bangladesh 2020* (`backend/data/kb/soil_fertility_atlas.md`) | Regional AEZ soil pH distributions (~71% acidic nationally) & texture classes |
| **Crop Nutrient Bounds** | BARC *Fertilizer Recommendation Guide* (`backend/data/kb/fertilizer_guide.md`, `frg_fertilizer_2024.md`) | Soil N, P, K, pH targets across 8 major Bangladeshi crops |
| **Seasonal Climate & Calendar** | DAE & BRRI Crop Production Guides (`backend/data/kb/crop_calendar.md`) | Rabi, Kharif-1, and Kharif-2 temperature, humidity, and rainfall regimes |
| **Yield Baselines** | BBS *Yearbook of Agricultural Statistics 2024* (`backend/data/kb/crop_yield_stats.md`) | National yield benchmarks converted to MT/ha |
| **Input Retail Prices** | BADC / DAE / DAM Reference Rates (`backend/data/input_prices.json`) | Fertilizer, seed, and pesticide prices in BDT/kg & delivery surcharges |

---

## 2. Dataset Files

### A. `crop_suitability_bd.csv` — **2,400 rows × 15 columns** (0 missing values)
Balanced multiclass classification dataset (**300 samples per crop**, 8 crops, **10 Agro-Ecological Zones**, **34 districts**):

- **Crops (`crop_label`)**: `Boro Rice (BRRI dhan28/29)`, `Aman Rice (BRRI dhan87)`, `Wheat (BARI Gom-33)`, `Hybrid Maize (BARI Hybrid Maize-9)`, `Potato (Diamant)`, `Mustard (BARI Sarisha-14)`, `Lentil (BARI Masur-8)`, `Jute (O-9897)`.
- **AEZs (`aez_code`)**: `AEZ-1`, `AEZ-3`, `AEZ-8`, `AEZ-9`, `AEZ-11`, `AEZ-13`, `AEZ-19`, `AEZ-20`, `AEZ-25`, `AEZ-28`.
- **Columns**:
  `sample_id`, `aez_code`, `aez_name`, `district`, `season`, `soil_texture`, `soil_n`, `soil_p`, `soil_k`, `soil_ph`, `temperature`, `humidity`, `rainfall`, `expected_yield_mt_ha`, `crop_label`.

### B. `retail_input_prices_bd.csv` — **1,200 rows × 13 columns** (0 missing values)
Retail agricultural input price anomaly & regression dataset across **12 Bangladesh districts** and **16 common farm inputs** (normalized to BDT/kg including delivery charges):

- **Classes (`price_status`)**:
  - `fair`: **740 rows** (within `[-40%, +25%]` of regional median)
  - `overpriced`: **296 rows** (`> +25%` above median)
  - `suspiciously_low`: **164 rows** (`< -40%` below median — adulteration/counterfeit risk signature)
- **Columns**:
  `listing_id`, `district`, `division`, `product_type`, `product_name`, `pack_size`, `pack_unit`, `listed_price_bdt`, `delivery_charge_bdt`, `effective_unit_price_bdt`, `benchmark_median_bdt`, `variance_percentage`, `price_status`.

---

## 3. Reproducing the Datasets

```bash
python3 services/ml-inference/data/generate_datasets.py
```

Seeded deterministically (`SEED = 42`) so all cross-validation splits and benchmark figures remain reproducible.

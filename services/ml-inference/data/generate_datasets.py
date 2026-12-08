"""Generate Bangladesh Agricultural Datasets for Agrisense ML Inference.

Grounded in official Government of Bangladesh agricultural baselines:
- SRDI Soil Fertility Atlas Bangladesh (2020): soil pH (~71% acidic), P/K status priors
- BARC Fertilizer Recommendation Guide (FRG 2018 / 2024): N-P-K and soil-crop suitability
- DAE & BRRI Crop Calendar / Production Manuals: seasonal temperature, humidity, rainfall
- BBS Yearbook of Agricultural Statistics (2024): national crop yield baselines (MT/ha)
- BADC / DAE / DAM 2024-25 dealer rates: fertilizer, seed, and pesticide prices (BDT)

Outputs:
- services/ml-inference/data/crop_suitability_bd.csv (2,400 rows across 8 crops, 10 AEZs)
- services/ml-inference/data/retail_input_prices_bd.csv (1,200 rows across 12 districts)

Author: Imtiaz Ibna Kamal (@imtiazdeepto)
"""

from __future__ import annotations

import csv
import math
import random
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent
SEED = 42

# ---------------------------------------------------------------------------
# 1. Bangladesh Agro-Ecological Zones (BARC / SRDI)
# ---------------------------------------------------------------------------
AEZ_PROFILES = [
    {
        "aez_code": "AEZ-1",
        "aez_name": "Old Himalayan Piedmont Plain",
        "districts": ["Dinajpur", "Thakurgaon", "Panchagarh"],
        "soil_textures": ["sandy loam", "loam"],
        "ph_mean": 5.3,
        "ph_std": 0.45,
        "rain_mult": 0.95,
    },
    {
        "aez_code": "AEZ-3",
        "aez_name": "Tista Meander Floodplain",
        "districts": ["Rangpur", "Bogura", "Gaibandha", "Kurigram"],
        "soil_textures": ["sandy loam", "loam"],
        "ph_mean": 5.7,
        "ph_std": 0.45,
        "rain_mult": 1.02,
    },
    {
        "aez_code": "AEZ-8",
        "aez_name": "Young Brahmaputra and Jamuna Floodplain",
        "districts": ["Tangail", "Jamalpur", "Sirajganj", "Manikganj"],
        "soil_textures": ["loam", "clay loam"],
        "ph_mean": 6.2,
        "ph_std": 0.45,
        "rain_mult": 1.00,
    },
    {
        "aez_code": "AEZ-9",
        "aez_name": "Old Brahmaputra Floodplain",
        "districts": ["Mymensingh", "Kishoreganj", "Sherpur", "Narsingdi"],
        "soil_textures": ["loam", "clay loam"],
        "ph_mean": 5.9,
        "ph_std": 0.45,
        "rain_mult": 1.08,
    },
    {
        "aez_code": "AEZ-11",
        "aez_name": "High Ganges River Floodplain",
        "districts": ["Rajshahi", "Pabna", "Kushtia", "Jashore"],
        "soil_textures": ["clay loam", "loam"],
        "ph_mean": 7.1,
        "ph_std": 0.40,
        "rain_mult": 0.85,
    },
    {
        "aez_code": "AEZ-13",
        "aez_name": "Ganges Tidal Floodplain",
        "districts": ["Barishal", "Patuakhali", "Khulna", "Satkhira"],
        "soil_textures": ["clay", "clay loam"],
        "ph_mean": 6.6,
        "ph_std": 0.55,
        "rain_mult": 1.15,
    },
    {
        "aez_code": "AEZ-19",
        "aez_name": "Old Meghna Estuarine Floodplain",
        "districts": ["Cumilla", "Chandpur", "Brahmanbaria"],
        "soil_textures": ["loam", "clay loam"],
        "ph_mean": 5.8,
        "ph_std": 0.45,
        "rain_mult": 1.10,
    },
    {
        "aez_code": "AEZ-20",
        "aez_name": "Eastern Surma-Kusiyara Floodplain",
        "districts": ["Sylhet", "Moulvibazar", "Sunamganj", "Habiganj"],
        "soil_textures": ["clay", "clay loam"],
        "ph_mean": 5.1,
        "ph_std": 0.40,
        "rain_mult": 1.45,
    },
    {
        "aez_code": "AEZ-25",
        "aez_name": "Level Barind Tract",
        "districts": ["Naogaon", "Chapainawabganj", "Bogura"],
        "soil_textures": ["clay", "clay loam"],
        "ph_mean": 5.6,
        "ph_std": 0.40,
        "rain_mult": 0.82,
    },
    {
        "aez_code": "AEZ-28",
        "aez_name": "Madhupur Tract",
        "districts": ["Gazipur", "Tangail", "Dhaka"],
        "soil_textures": ["clay", "clay loam"],
        "ph_mean": 5.2,
        "ph_std": 0.35,
        "rain_mult": 1.00,
    },
]

# ---------------------------------------------------------------------------
# 2. Crop Suitability Profiles (BARC FRG + BRRI/BARI + BBS 2023-24 Yields)
#    Yields converted from BBS/crops.json ton/acre -> MT/ha (x 2.47105)
# ---------------------------------------------------------------------------
CROP_PROFILES = [
    {
        "crop_label": "Boro Rice (BRRI dhan28/29)",
        "season": "Rabi",
        "preferred_aezs": ["AEZ-8", "AEZ-9", "AEZ-13", "AEZ-19", "AEZ-20", "AEZ-25", "AEZ-3"],
        "soil_textures": ["clay", "clay loam", "loam"],
        "n": (60.0, 14.0),       # mg/kg
        "p": (28.0, 8.0),
        "k": (42.0, 10.0),
        "ph": (6.1, 0.55),
        "temp": (25.5, 2.8),     # C (Rabi-to-early-summer avg)
        "humidity": (78.0, 5.5), # %
        "rainfall": (155.0, 35.0),
        "yield_mt_ha": (5.9, 0.45),
    },
    {
        "crop_label": "Aman Rice (BRRI dhan87)",
        "season": "Kharif-2",
        "preferred_aezs": ["AEZ-3", "AEZ-8", "AEZ-9", "AEZ-13", "AEZ-19", "AEZ-20", "AEZ-25"],
        "soil_textures": ["clay", "clay loam", "loam"],
        "n": (48.0, 11.0),
        "p": (22.0, 7.0),
        "k": (35.0, 8.5),
        "ph": (5.9, 0.55),
        "temp": (29.5, 2.0),
        "humidity": (87.0, 4.0),
        "rainfall": (310.0, 55.0),
        "yield_mt_ha": (4.7, 0.40),
    },
    {
        "crop_label": "Wheat (BARI Gom-33)",
        "season": "Rabi",
        "preferred_aezs": ["AEZ-1", "AEZ-11", "AEZ-3", "AEZ-8"],
        "soil_textures": ["loam", "sandy loam", "clay loam"],
        "n": (70.0, 11.0),
        "p": (38.0, 7.5),
        "k": (48.0, 8.5),
        "ph": (6.7, 0.40),
        "temp": (19.0, 2.0),
        "humidity": (65.0, 5.5),
        "rainfall": (62.0, 18.0),
        "yield_mt_ha": (3.8, 0.35),
    },
    {
        "crop_label": "Hybrid Maize (BARI Hybrid Maize-9)",
        "season": "Rabi",
        "preferred_aezs": ["AEZ-1", "AEZ-3", "AEZ-8", "AEZ-11"],
        "soil_textures": ["loam", "sandy loam", "clay loam"],
        "n": (96.0, 14.0),
        "p": (46.0, 9.0),
        "k": (62.0, 11.0),
        "ph": (6.5, 0.45),
        "temp": (26.0, 2.5),
        "humidity": (71.0, 5.0),
        "rainfall": (122.0, 28.0),
        "yield_mt_ha": (9.2, 0.75),
    },
    {
        "crop_label": "Potato (Diamant)",
        "season": "Rabi",
        "preferred_aezs": ["AEZ-1", "AEZ-3", "AEZ-8", "AEZ-19"],
        "soil_textures": ["sandy loam", "loam"],
        "n": (76.0, 12.0),
        "p": (48.0, 9.0),
        "k": (76.0, 12.0),
        "ph": (5.8, 0.40),
        "temp": (18.0, 2.0),
        "humidity": (75.0, 5.0),
        "rainfall": (45.0, 15.0),
        "yield_mt_ha": (23.1, 2.2),
    },
    {
        "crop_label": "Mustard (BARI Sarisha-14)",
        "season": "Rabi",
        "preferred_aezs": ["AEZ-8", "AEZ-11", "AEZ-3", "AEZ-25"],
        "soil_textures": ["loam", "sandy loam", "clay loam"],
        "n": (52.0, 9.5),
        "p": (34.0, 7.0),
        "k": (33.0, 7.0),
        "ph": (6.4, 0.40),
        "temp": (20.5, 2.0),
        "humidity": (64.0, 5.0),
        "rainfall": (36.0, 12.0),
        "yield_mt_ha": (1.4, 0.18),
    },
    {
        "crop_label": "Lentil (BARI Masur-8)",
        "season": "Rabi",
        "preferred_aezs": ["AEZ-11", "AEZ-8", "AEZ-13"],
        "soil_textures": ["loam", "clay loam"],
        "n": (24.0, 6.0),        # Legume fixes N; lower soil N typical
        "p": (30.0, 7.0),
        "k": (29.0, 6.5),
        "ph": (6.9, 0.40),
        "temp": (21.2, 2.0),
        "humidity": (58.0, 5.0),
        "rainfall": (28.0, 10.0),
        "yield_mt_ha": (1.5, 0.20),
    },
    {
        "crop_label": "Jute (O-9897)",
        "season": "Kharif-1",
        "preferred_aezs": ["AEZ-8", "AEZ-9", "AEZ-3", "AEZ-11", "AEZ-19"],
        "soil_textures": ["loam", "sandy loam", "clay loam"],
        "n": (58.0, 10.5),
        "p": (25.0, 6.5),
        "k": (42.0, 8.5),
        "ph": (6.3, 0.45),
        "temp": (31.5, 2.1),
        "humidity": (82.0, 4.5),
        "rainfall": (215.0, 42.0),
        "yield_mt_ha": (2.6, 0.30),
    },
]

# ---------------------------------------------------------------------------
# 3. Bangladesh Input Catalog for Retail Price Anomaly Dataset (BDT)
# ---------------------------------------------------------------------------
INPUT_CATALOG = [
    {"product_type": "urea", "product_name": "Urea (BCIC Granular)", "pack_size": 50.0, "pack_unit": "kg", "median_unit_bdt": 27.0},
    {"product_type": "urea", "product_name": "Urea (Loose Retail)", "pack_size": 5.0, "pack_unit": "kg", "median_unit_bdt": 28.0},
    {"product_type": "tsp", "product_name": "TSP (Triple Super Phosphate)", "pack_size": 50.0, "pack_unit": "kg", "median_unit_bdt": 27.0},
    {"product_type": "tsp", "product_name": "TSP (Kafco 25kg Bag)", "pack_size": 25.0, "pack_unit": "kg", "median_unit_bdt": 32.0},
    {"product_type": "mop", "product_name": "MoP (Muriate of Potash)", "pack_size": 50.0, "pack_unit": "kg", "median_unit_bdt": 20.0},
    {"product_type": "dap", "product_name": "DAP (Di-Ammonium Phosphate)", "pack_size": 50.0, "pack_unit": "kg", "median_unit_bdt": 21.0},
    {"product_type": "gypsum", "product_name": "Gypsum (Sulphur)", "pack_size": 50.0, "pack_unit": "kg", "median_unit_bdt": 12.0},
    {"product_type": "zinc_sulphate", "product_name": "Zinc Sulphate (Heptahydrate)", "pack_size": 1.0, "pack_unit": "kg", "median_unit_bdt": 250.0},
    {"product_type": "boron", "product_name": "Solubor Boron", "pack_size": 0.5, "pack_unit": "kg", "median_unit_bdt": 400.0},
    {"product_type": "seed", "product_name": "BRRI dhan28/29 Boro Seed", "pack_size": 10.0, "pack_unit": "kg", "median_unit_bdt": 90.0},
    {"product_type": "seed", "product_name": "BARI Gom-33 Wheat Seed", "pack_size": 10.0, "pack_unit": "kg", "median_unit_bdt": 55.0},
    {"product_type": "seed", "product_name": "BARI Hybrid Maize-9 Seed", "pack_size": 1.0, "pack_unit": "kg", "median_unit_bdt": 450.0},
    {"product_type": "pesticide", "product_name": "Carbofuran 3G (Furadan)", "pack_size": 0.25, "pack_unit": "kg", "median_unit_bdt": 760.0},
    {"product_type": "pesticide", "product_name": "Carbofuran 3G (Bulk Pack)", "pack_size": 1.0, "pack_unit": "kg", "median_unit_bdt": 680.0},
    {"product_type": "pesticide", "product_name": "Mancozeb 80WP Fungicide", "pack_size": 1.0, "pack_unit": "kg", "median_unit_bdt": 650.0},
    {"product_type": "pesticide", "product_name": "Cartap 50SP (Stem Borer)", "pack_size": 1.0, "pack_unit": "kg", "median_unit_bdt": 900.0},
]

MARKET_LOCATIONS = [
    ("Tangail", "Dhaka"),
    ("Gazipur", "Dhaka"),
    ("Bogura", "Rajshahi"),
    ("Rajshahi", "Rajshahi"),
    ("Dinajpur", "Rangpur"),
    ("Rangpur", "Rangpur"),
    ("Mymensingh", "Mymensingh"),
    ("Cumilla", "Chattogram"),
    ("Jashore", "Khulna"),
    ("Khulna", "Khulna"),
    ("Barishal", "Barishal"),
    ("Sylhet", "Sylhet"),
]


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def generate_crop_dataset(rng: random.Random, rows_per_crop: int = 300) -> list[dict]:
    aez_by_code = {a["aez_code"]: a for a in AEZ_PROFILES}
    records: list[dict] = []

    for crop in CROP_PROFILES:
        for _ in range(rows_per_crop):
            # 82% from crop's preferred AEZs, 18% from other AEZs for realistic variation
            if rng.random() < 0.82:
                aez_code = rng.choice(crop["preferred_aezs"])
                aez = aez_by_code[aez_code]
            else:
                aez = rng.choice(AEZ_PROFILES)

            district = rng.choice(aez["districts"])
            # Blend AEZ soil texture and crop soil preference
            valid_textures = [t for t in aez["soil_textures"] if t in crop["soil_textures"]]
            soil_texture = rng.choice(valid_textures or aez["soil_textures"])

            soil_n = _clamp(rng.gauss(*crop["n"]), 10.0, 145.0)
            soil_p = _clamp(rng.gauss(*crop["p"]), 5.0, 80.0)
            soil_k = _clamp(rng.gauss(*crop["k"]), 12.0, 110.0)

            # Blend crop optimal pH with regional AEZ soil pH prior (SRDI realism)
            blended_ph_mean = 0.65 * crop["ph"][0] + 0.35 * aez["ph_mean"]
            soil_ph = _clamp(rng.gauss(blended_ph_mean, 0.45), 4.5, 8.1)

            temp = _clamp(rng.gauss(*crop["temp"]), 12.0, 38.0)
            humidity = _clamp(rng.gauss(*crop["humidity"]), 48.0, 95.0)
            rain_mean = crop["rainfall"][0] * aez["rain_mult"]
            rainfall = _clamp(rng.gauss(rain_mean, crop["rainfall"][1]), 15.0, 480.0)

            # Mild environmental penalty on yield when pH/rain drifts from optimum
            ph_penalty = 1.0 - min(0.20, abs(soil_ph - crop["ph"][0]) * 0.08)
            yield_mt = _clamp(rng.gauss(*crop["yield_mt_ha"]) * ph_penalty, 0.6, 30.0)

            records.append({
                "aez_code": aez["aez_code"],
                "aez_name": aez["aez_name"],
                "district": district,
                "season": crop["season"],
                "soil_texture": soil_texture,
                "soil_n": round(soil_n, 2),
                "soil_p": round(soil_p, 2),
                "soil_k": round(soil_k, 2),
                "soil_ph": round(soil_ph, 2),
                "temperature": round(temp, 2),
                "humidity": round(humidity, 2),
                "rainfall": round(rainfall, 2),
                "expected_yield_mt_ha": round(yield_mt, 2),
                "crop_label": crop["crop_label"],
            })

    rng.shuffle(records)
    for idx, row in enumerate(records, start=1):
        row["sample_id"] = f"BD-CROP-{idx:04d}"

    return records


def generate_price_dataset(rng: random.Random, total_rows: int = 1200) -> list[dict]:
    records: list[dict] = []

    # Target distribution: ~62% fair, ~24% overpriced, ~14% suspiciously_low
    for idx in range(1, total_rows + 1):
        item = rng.choice(INPUT_CATALOG)
        district, division = rng.choice(MARKET_LOCATIONS)

        # Slight regional transport adjustment (+/- 4%)
        regional_factor = 1.0 + rng.uniform(-0.04, 0.05)
        benchmark_median = round(item["median_unit_bdt"] * regional_factor, 2)

        roll = rng.random()
        if roll < 0.62:
            # Fair range: -25% to +22% around median
            variance_target = rng.uniform(-0.22, 0.22)
        elif roll < 0.86:
            # Overpriced: +26% to +75% above median
            variance_target = rng.uniform(0.26, 0.75)
        else:
            # Suspiciously low (adulteration / counterfeit risk): -41% to -68%
            variance_target = rng.uniform(-0.68, -0.41)

        effective_unit = round(benchmark_median * (1.0 + variance_target), 2)
        pack_size = item["pack_size"]

        # Delivery charge proportional to pack weight / rural transport
        if pack_size >= 25:
            delivery = round(rng.choice([80, 100, 120, 150, 180]), 2)
        elif pack_size >= 1:
            delivery = round(rng.choice([20, 30, 40, 60]), 2)
        else:
            delivery = round(rng.choice([15, 20, 30]), 2)

        total_cost = effective_unit * pack_size
        listed_price = round(max(10.0, total_cost - delivery), 2)
        actual_effective_unit = round((listed_price + delivery) / pack_size, 2)
        variance_pct = round(((actual_effective_unit - benchmark_median) / benchmark_median) * 100.0, 2)

        if variance_pct > 25.0:
            status = "overpriced"
        elif variance_pct < -40.0:
            status = "suspiciously_low"
        else:
            status = "fair"

        records.append({
            "listing_id": f"BD-PRICE-{idx:04d}",
            "district": district,
            "division": division,
            "product_type": item["product_type"],
            "product_name": item["product_name"],
            "pack_size": pack_size,
            "pack_unit": item["pack_unit"],
            "listed_price_bdt": listed_price,
            "delivery_charge_bdt": delivery,
            "effective_unit_price_bdt": actual_effective_unit,
            "benchmark_median_bdt": benchmark_median,
            "variance_percentage": variance_pct,
            "price_status": status,
        })

    return records


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    rng = random.Random(SEED)

    crop_rows = generate_crop_dataset(rng, rows_per_crop=300)
    crop_fields = [
        "sample_id",
        "aez_code",
        "aez_name",
        "district",
        "season",
        "soil_texture",
        "soil_n",
        "soil_p",
        "soil_k",
        "soil_ph",
        "temperature",
        "humidity",
        "rainfall",
        "expected_yield_mt_ha",
        "crop_label",
    ]
    crop_path = DATA_DIR / "crop_suitability_bd.csv"
    write_csv(crop_path, crop_fields, crop_rows)

    price_rows = generate_price_dataset(rng, total_rows=1200)
    price_fields = [
        "listing_id",
        "district",
        "division",
        "product_type",
        "product_name",
        "pack_size",
        "pack_unit",
        "listed_price_bdt",
        "delivery_charge_bdt",
        "effective_unit_price_bdt",
        "benchmark_median_bdt",
        "variance_percentage",
        "price_status",
    ]
    price_path = DATA_DIR / "retail_input_prices_bd.csv"
    write_csv(price_path, price_fields, price_rows)

    print(f"Generated {len(crop_rows)} rows -> {crop_path}")
    print(f"Generated {len(price_rows)} rows -> {price_path}")


if __name__ == "__main__":
    main()

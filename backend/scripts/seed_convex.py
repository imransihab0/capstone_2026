"""Seed the Convex deployment from the project's data files.

    cd backend && .venv/bin/python -m scripts.seed_convex

Seeds three things:

* **crops** — a queryable mirror of ``data/crops.json``, which stays the
  authority that the planner and financial engine read directly.
* **sellers** — the dealer catalog from ``data/suppliers.json``.
* **inputListings** — one offer per seller per input, deliberately spread
  across *different pack sizes* so the fair-price comparison has something real
  to normalise. A 50 kg bag, a 10 kg sack and a 1 kg scoop of the same urea
  look incomparable to a farmer, which is exactly the problem the engine
  solves.

Every ``pricePerUnit`` and ``priceStatus`` written here is computed by
``app.tools.fairprice`` — the same engine the agent calls at runtime. Nothing
in this script does its own arithmetic, so the seeded marketplace cannot
disagree with a live comparison.

Idempotent: re-running updates rows in place rather than duplicating them.
"""

from __future__ import annotations

import json
import re
import sys
from statistics import median
from typing import Any

from app import config, convex_client
from app.tools import fairprice

#: Pack sizes to offer, keyed by (category, base unit) with a base-unit
#: fallback. Keyed by category as well as unit because the realistic packaging
#: differs sharply: urea is sold by the 50 kg bag, but nobody sells a 50 kg bag
#: of fungicide. A catalog with implausible packaging would undermine the very
#: comparison the marketplace is meant to demonstrate.
_PACK_VARIANTS_BY_CATEGORY: dict[tuple[str, str], list[tuple[float, str]]] = {
    ("fertilizers", "kg"): [(50, "kg"), (10, "kg"), (1, "kg"), (250, "g")],
    ("seeds", "kg"): [(5, "kg"), (1, "kg"), (500, "g"), (250, "g")],
    ("pesticides", "kg"): [(1, "kg"), (500, "g"), (250, "g"), (100, "g")],
    ("pesticides", "L"): [(1, "L"), (500, "ml"), (250, "ml"), (100, "ml")],
    ("livestock", "kg"): [(50, "kg"), (25, "kg"), (5, "kg"), (1, "kg")],
}

#: Used when a category has no specific entry above.
_PACK_VARIANTS: dict[str, list[tuple[float, str]]] = {
    "kg": [(10, "kg"), (1, "kg"), (500, "g"), (250, "g")],
    "L": [(1, "L"), (500, "ml"), (250, "ml"), (100, "ml")],
    "piece": [(1, "piece"), (2, "piece"), (5, "piece"), (10, "piece")],
}


def _variants_for(item: dict[str, Any]) -> list[tuple[float, str]]:
    """Plausible pack sizes for one catalog item."""
    specific = _PACK_VARIANTS_BY_CATEGORY.get((item["category"], item["base_unit"]))
    if specific:
        return specific
    return _PACK_VARIANTS.get(item["base_unit"], [(1, "piece")])

#: What each seller offers: (index into _PACK_VARIANTS, price multiplier).
#:
#: Paired explicitly rather than cycling two independent lists, because the
#: pairing is the point. Delivery is free on large packs and charged on small
#: ones, so a deep discount only survives normalisation on a large pack --
#: which is where real adulterated fertilizer actually shows up. Seller 4 is
#: therefore a large bag at roughly half price: the "suspiciously_low"
#: signature the fair-price engine must flag rather than recommend.
_SELLER_OFFERS: list[tuple[int, float]] = [
    (0, 1.00),  # large pack, market rate
    (1, 1.18),  # mid pack, premium dealer
    (2, 1.05),  # small pack
    (3, 0.95),  # smallest pack
    (0, 0.48),  # large pack at half price -> suspiciously low
    (1, 1.02),  # mid pack, market rate
]


def _without_none(payload: dict[str, Any]) -> dict[str, Any]:
    """Drop None-valued keys before sending.

    Convex's ``v.optional(...)`` means "this key may be absent", not "this key
    may be null" -- an explicit JSON null fails the validator. A blanket strip
    inside the client would be wrong (``dashboard:updateTask`` uses null
    deliberately, to clear a field), so optional fields are pruned here, at the
    call site that knows they are optional.
    """
    return {k: v for k, v in payload.items() if v is not None}


def _load(name: str) -> Any:
    path = config.DATA_DIR / name
    if not path.is_file():
        return None
    return json.loads(path.read_text())


def _seed_crops() -> int:
    data = _load("crops.json")
    crops = (data or {}).get("crops") or {}
    writes = 0
    for key, spec in crops.items():
        convex_client.mutation(
            "crops:upsert",
            {
                "key": key,
                "display": spec.get("display", key),
                "season": spec.get("season", ""),
                "sowingWindow": spec.get("sowing_window", ""),
                "durationDays": int(spec.get("duration_days", 0)),
                "waterNeed": spec.get("water_need", ""),
                "riskLevel": spec.get("risk_level", ""),
                "suitableSoils": list(spec.get("suitable_soils") or []),
                "yieldKgPerAcre": float(spec.get("yield_kg_per_acre", 0)),
            },
        )
        writes += 1
    return writes


def _seller_rows() -> list[dict[str, Any]]:
    """Dealers from data/suppliers.json, tolerating either file layout."""
    data = _load("suppliers.json") or {}
    raw = data.get("suppliers") if isinstance(data, dict) else data
    if isinstance(raw, dict):
        raw = list(raw.values())
    rows = []
    for index, entry in enumerate(raw or []):
        if not isinstance(entry, dict):
            continue
        name = entry.get("name") or entry.get("dealer") or f"Dealer {index + 1}"
        rows.append(
            {
                "name": name,
                "phone": str(entry.get("phone") or f"88018000000{index:02d}"),
                "district": entry.get("district") or entry.get("location") or "Dhaka",
                "upazila": entry.get("upazila"),
                "isVerified": bool(entry.get("verified", index % 2 == 0)),
                "rating": float(entry.get("rating") or 4.0),
            }
        )
    if not rows:  # suppliers.json absent or unreadable
        rows = [
            {"name": "Bogura Krishi Bhandar", "phone": "8801800000001",
             "district": "Bogura", "upazila": "Sadar", "isVerified": True, "rating": 4.5},
            {"name": "Rajshahi Agro Centre", "phone": "8801800000002",
             "district": "Rajshahi", "upazila": "Sadar", "isVerified": True, "rating": 4.2},
            {"name": "Haat Bazar Traders", "phone": "8801800000003",
             "district": "Bogura", "upazila": "Sherpur", "isVerified": False, "rating": 3.4},
        ]
    return rows


#: "50kg bag", "100ml", "1kg pack" -> a quantity and a unit.
_UNIT_QUANTITY = re.compile(
    r"(?P<qty>\d+(?:\.\d+)?)\s*(?P<unit>kg|kilogram|g|gram|l|litre|liter|ml)\b",
    re.IGNORECASE,
)
#: "per kg", "per set", "per dose" -> a single unit of that kind.
_UNIT_PER = re.compile(
    r"per\s+(?P<unit>kg|kilogram|g|gram|l|litre|liter|ml|set|dose|piece|bird|head)\b",
    re.IGNORECASE,
)


def _base_unit_price(spec: dict[str, Any]) -> tuple[float, str] | None:
    """Reduce a catalog entry to (price per base unit, base unit).

    The catalog states prices against whatever packaging the item is actually
    sold in -- "50kg bag", "100ml", "per set" -- so the quantity is parsed out
    of the unit string instead of assumed. An explicit ``per_kg`` field, where
    the catalog provides one, is trusted over the parse.

    Returns ``None`` for an entry that cannot be reduced, rather than guessing
    a price; the seeder then skips it.
    """
    price = spec.get("price_bdt") or spec.get("price") or spec.get("bdt")
    if not isinstance(price, (int, float)) or price <= 0:
        return None

    if isinstance(spec.get("per_kg"), (int, float)) and spec["per_kg"] > 0:
        return float(spec["per_kg"]), "kg"

    unit_text = str(spec.get("unit") or "")

    match = _UNIT_QUANTITY.search(unit_text)
    if match:
        quantity = float(match.group("qty"))
        if quantity <= 0:
            return None
        normalized = fairprice.normalize_pack_size(quantity, match.group("unit").lower()[:2].replace("li", "l"))
        if normalized["base_amount"] <= 0:
            return None
        return round(float(price) / normalized["base_amount"], 4), normalized["base_unit"]

    match = _UNIT_PER.search(unit_text)
    if match:
        unit = match.group("unit").lower()
        if unit.startswith(("kg", "kilogram")):
            return float(price), "kg"
        if unit in ("g", "gram"):
            return float(price) * 1000, "kg"
        if unit.startswith(("l", "litre", "liter")):
            return float(price), "L"
        if unit == "ml":
            return float(price) * 1000, "L"
        return float(price), "piece"

    return None


def _input_items() -> list[dict[str, Any]]:
    """Flatten data/input_prices.json into priced, base-unit-normalised items."""
    data = _load("input_prices.json") or {}
    items = []
    for category, entries in data.items():
        if category.startswith("_") or not isinstance(entries, dict):
            continue
        for key, spec in entries.items():
            if not isinstance(spec, dict):
                continue
            reduced = _base_unit_price(spec)
            if reduced is None:
                continue
            unit_price, base_unit = reduced
            items.append(
                {
                    "category": category,
                    "key": key,
                    "name": spec.get("name") or spec.get("display") or key.replace("_", " ").title(),
                    "brand": spec.get("brand") or "Generic",
                    "unit_price": unit_price,
                    "base_unit": base_unit,
                }
            )
    return items


def _seed_marketplace() -> dict[str, int]:
    # Rebuild rather than upsert: see market:clearListings for why.
    cleared = convex_client.mutation("market:clearListings", {})

    sellers = _seller_rows()
    seller_ids = []
    for seller in sellers:
        result = convex_client.mutation("market:upsertSeller", _without_none(seller))
        seller_ids.append(result["id"])

    items = _input_items()
    if not items:
        return {"sellers": len(seller_ids), "listings": 0, "cleared": cleared["deleted"]}

    listings_written = 0
    for item in items:
        variants = _variants_for(item)

        # Build every offer first so the median is taken across the whole
        # comparable set, which is what makes priceStatus meaningful.
        offers = []
        for index, seller_id in enumerate(seller_ids):
            variant_index, factor = _SELLER_OFFERS[index % len(_SELLER_OFFERS)]
            pack_size, pack_unit = variants[variant_index % len(variants)]
            base = fairprice.normalize_pack_size(pack_size, pack_unit)
            price = round(item["unit_price"] * base["base_amount"] * factor, 2)
            delivery = 0.0 if base["base_amount"] >= 25 else round(30 + index * 10, 2)
            offers.append(
                {
                    "seller_id": seller_id,
                    "listing": {
                        "id": f"{item['key']}-{index}",
                        "product_type": item["key"],
                        "product_name": item["name"],
                        "brand": item["brand"],
                        "pack_size": pack_size,
                        "pack_unit": pack_unit,
                        "price": price,
                        "delivery_charge": delivery,
                    },
                }
            )

        normalized = [fairprice.normalize_listing(o["listing"]) for o in offers]
        benchmark = round(median(n["price_per_unit"] for n in normalized), 2)

        for offer, norm in zip(offers, normalized):
            convex_client.mutation(
                "market:upsertListing",
                {
                    "sellerId": offer["seller_id"],
                    "productName": norm["product_name"],
                    "productType": norm["product_type"],
                    "brand": norm["brand"] or "Generic",
                    "packSize": norm["pack_size"],
                    "packUnit": norm["pack_unit"],
                    "price": norm["listed_price"],
                    "deliveryCharge": norm["delivery_charge"],
                    "baseAmount": norm["base_amount"],
                    "baseUnit": norm["base_unit"],
                    "pricePerUnit": norm["price_per_unit"],
                    "stockQuantity": 100,
                    "priceStatus": fairprice.classify_price(
                        norm["price_per_unit"], benchmark
                    ),
                },
            )
            listings_written += 1

    return {
        "sellers": len(seller_ids),
        "listings": listings_written,
        "cleared": cleared["deleted"],
    }


def main() -> int:
    if not config.CONVEX_ENABLED:
        print(
            "Convex is not configured. Run:\n"
            "  npx convex dev --once\n"
            "  npx convex deployment token create agrisense-backend --save-env .env.local",
            file=sys.stderr,
        )
        return 1

    health = convex_client.health()
    if not health["connected"]:
        print(f"Cannot reach Convex: {health.get('reason')}", file=sys.stderr)
        return 1
    print(f"Connected to {config.CONVEX_URL}")

    crops = _seed_crops()
    print(f"  crops          {crops:>4} rows")
    market = _seed_marketplace()
    print(f"  sellers        {market['sellers']:>4} rows")
    print(f"  inputListings  {market['listings']:>4} rows "
          f"(cleared {market['cleared']} stale)")

    after = convex_client.health()
    print("\nTable counts now:")
    for table, count in sorted((after.get("tables") or {}).items()):
        print(f"  {table:<16} {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

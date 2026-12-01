"""Deterministic fair-price normalisation engine.

CAPSTONE INVARIANT #1 — ZERO LLM ARITHMETIC.
Agricultural inputs in Bangladesh are sold in deliberately incomparable
packages: urea by the 50 kg bag, a pesticide by the 100 ml bottle, seed by the
250 g packet or a loose scoop — each with its own delivery charge. A farmer
cannot tell which is cheaper, and neither can a language model reliably.

This engine reduces every offer to one honest number:

    price per common unit = (listed price + delivery charge) / pack size in base units

and then flags offers that sit far from the median. A price far *above* the
median is overpricing; a price far *below* it is the classic signature of
adulterated or counterfeit fertilizer, which is why both tails are reported
rather than just the cheap one.
"""

from __future__ import annotations

import math
from statistics import median
from typing import Any

#: Pack unit -> (base unit, multiplier into that base unit).
_PACK_UNITS: dict[str, tuple[str, float]] = {
    "kg": ("kg", 1.0),
    "g": ("kg", 0.001),
    "gram": ("kg", 0.001),
    "l": ("L", 1.0),
    "litre": ("L", 1.0),
    "liter": ("L", 1.0),
    "ml": ("L", 0.001),
    "packet": ("piece", 1.0),
    "bag": ("piece", 1.0),
    "piece": ("piece", 1.0),
    "pcs": ("piece", 1.0),
    "dose": ("piece", 1.0),
}

#: Deviation from the median beyond which an offer is called out.
OVERPRICED_THRESHOLD = 0.25   # >25% above median
SUSPICIOUS_LOW_THRESHOLD = 0.40  # >40% below median


class FairPriceError(ValueError):
    """Raised for an unusable listing rather than guessing a price."""


def normalize_pack_size(pack_size: float, pack_unit: str) -> dict[str, Any]:
    """Reduce a pack size to a standard base unit (kg, L or piece)."""
    try:
        size = float(pack_size)
    except (TypeError, ValueError):
        raise FairPriceError(f"pack_size must be a number, got {pack_size!r}.") from None
    if not math.isfinite(size) or size <= 0:
        raise FairPriceError(f"pack_size must be a positive finite number (got {size}).")

    key = (pack_unit or "").strip().lower()
    if key not in _PACK_UNITS:
        raise FairPriceError(
            f"Unsupported pack unit {pack_unit!r}. Supported: "
            f"{', '.join(sorted(set(_PACK_UNITS)))}."
        )
    base_unit, factor = _PACK_UNITS[key]
    return {"base_amount": round(size * factor, 6), "base_unit": base_unit}


def normalize_listing(listing: dict[str, Any]) -> dict[str, Any]:
    """Compute one offer's true price per common unit, delivery included."""
    try:
        price = float(listing.get("price"))
    except (TypeError, ValueError):
        raise FairPriceError(
            f"Listing {listing.get('id', '?')!r} has a non-numeric price."
        ) from None
    if not math.isfinite(price) or price < 0:
        raise FairPriceError(f"Listing {listing.get('id', '?')!r} has an invalid price.")

    delivery = listing.get("delivery_charge") or listing.get("deliveryCharge") or 0
    try:
        delivery = max(0.0, float(delivery))
    except (TypeError, ValueError):
        delivery = 0.0

    pack = normalize_pack_size(
        listing.get("pack_size") or listing.get("packSize"),
        listing.get("pack_unit") or listing.get("packUnit") or "",
    )
    total_cost = round(price + delivery, 2)
    price_per_unit = round(total_cost / pack["base_amount"], 2)

    return {
        "id": listing.get("id"),
        "product_name": listing.get("product_name") or listing.get("productName"),
        "product_type": (listing.get("product_type") or listing.get("productType") or "").lower(),
        "brand": listing.get("brand"),
        "seller_name": listing.get("seller_name") or listing.get("sellerName"),
        "verified_seller": bool(
            listing.get("verified_seller") or listing.get("isVerifiedSeller")
        ),
        "pack_size": float(listing.get("pack_size") or listing.get("packSize")),
        "pack_unit": (listing.get("pack_unit") or listing.get("packUnit")),
        "listed_price": round(price, 2),
        "delivery_charge": round(delivery, 2),
        "total_cost": total_cost,
        "base_amount": pack["base_amount"],
        "base_unit": pack["base_unit"],
        "price_per_unit": price_per_unit,
        "price_basis": f"BDT {price_per_unit:g} per {pack['base_unit']} (delivery included)",
    }


def classify_price(price_per_unit: float, benchmark_median: float) -> str:
    """Label one unit price against the median of comparable offers."""
    if not benchmark_median or benchmark_median <= 0:
        return "unverified"
    deviation = (price_per_unit - benchmark_median) / benchmark_median
    if deviation > OVERPRICED_THRESHOLD:
        return "overpriced"
    if deviation < -SUSPICIOUS_LOW_THRESHOLD:
        return "suspiciously_low"
    return "fair"


def compare_listings(listings: list[dict[str, Any]]) -> dict[str, Any]:
    """Rank comparable offers by true per-unit cost and flag the outliers.

    Offers are grouped by base unit before taking a median: a price per kg and
    a price per litre are not comparable quantities, and averaging across them
    would manufacture a meaningless benchmark.
    """
    if not listings:
        return {"error": "No listings supplied to compare."}

    normalized, rejected = [], []
    for raw in listings:
        try:
            normalized.append(normalize_listing(raw))
        except FairPriceError as exc:
            rejected.append({"listing": raw.get("id", "?"), "reason": str(exc)})

    if not normalized:
        return {"error": "No usable listings.", "rejected": rejected}

    medians: dict[str, float] = {}
    for base_unit in {n["base_unit"] for n in normalized}:
        prices = [n["price_per_unit"] for n in normalized if n["base_unit"] == base_unit]
        medians[base_unit] = round(median(prices), 2)

    for n in normalized:
        n["benchmark_median"] = medians[n["base_unit"]]
        n["price_status"] = classify_price(n["price_per_unit"], n["benchmark_median"])

    normalized.sort(key=lambda n: (n["base_unit"], n["price_per_unit"]))
    cheapest = min(normalized, key=lambda n: n["price_per_unit"])
    trustworthy = [n for n in normalized if n["price_status"] in ("fair", "overpriced")]
    best_trustworthy = min(trustworthy, key=lambda n: n["price_per_unit"]) if trustworthy else None

    result: dict[str, Any] = {
        "ranked_listings": normalized,
        "benchmark_medians": medians,
        "cheapest_by_unit_price": cheapest["id"],
        "recommended": best_trustworthy["id"] if best_trustworthy else None,
        "flagged": [
            {"id": n["id"], "status": n["price_status"], "price_per_unit": n["price_per_unit"]}
            for n in normalized
            if n["price_status"] in ("overpriced", "suspiciously_low")
        ],
        "method": (
            "price_per_unit = (listed price + delivery) / pack size in base units; "
            f"status vs median: >+{int(OVERPRICED_THRESHOLD * 100)}% overpriced, "
            f"<-{int(SUSPICIOUS_LOW_THRESHOLD * 100)}% suspiciously low "
            "(possible adulteration — verify the seal before buying)"
        ),
        "computed_by": "deterministic fair-price engine (no LLM arithmetic)",
    }
    if rejected:
        result["rejected"] = rejected
    return result


def evaluate_basket(
    items: list[dict[str, Any]],
    budget_bdt: float,
    catalog: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Cost a procurement basket against a budget, and find cheaper swaps.

    When the basket is over budget the engine looks for a same-product-type
    offer with a lower true unit price, sizes the number of packs needed to
    cover the *same quantity*, and only proposes the swap if it actually saves
    money at that pack size.
    """
    if not items:
        return {"error": "Basket is empty."}
    try:
        budget = float(budget_bdt)
    except (TypeError, ValueError):
        raise FairPriceError("budget_bdt must be a number.") from None

    priced_items = []
    for item in items:
        # Read the key explicitly rather than with `or` chaining: a quantity of
        # 0 is falsy, so `a or b or 1` would silently cost a zero-quantity line
        # as one pack instead of rejecting it.
        raw_quantity = item.get("quantity_packs")
        if raw_quantity is None:
            raw_quantity = item.get("quantityRequested")
        if raw_quantity is None:
            raw_quantity = 1
        try:
            quantity = float(raw_quantity)
        except (TypeError, ValueError):
            raise FairPriceError(
                f"Basket item {item.get('id', '?')!r} has a non-numeric quantity."
            ) from None
        if not math.isfinite(quantity) or quantity <= 0:
            raise FairPriceError(
                f"Basket item {item.get('id', '?')!r} has quantity <= 0."
            )
        line = normalize_listing(item)
        line["quantity_packs"] = quantity
        line["line_total"] = round(line["total_cost"] * quantity, 2)
        line["total_base_amount"] = round(line["base_amount"] * quantity, 6)
        priced_items.append(line)

    total_cost = round(sum(i["line_total"] for i in priced_items), 2)
    variance = round(budget - total_cost, 2)

    outcome: dict[str, Any] = {
        "items": priced_items,
        "total_cost": total_cost,
        "budget_bdt": round(budget, 2),
        "within_budget": total_cost <= budget,
        "variance_bdt": variance,
        "variance_pct": round((variance / budget) * 100, 2) if budget > 0 else 0.0,
        "computed_by": "deterministic fair-price engine (no LLM arithmetic)",
    }

    if total_cost <= budget or not catalog:
        return outcome

    alternatives = []
    for line in priced_items:
        pool = []
        for raw in catalog:
            raw_type = (raw.get("product_type") or raw.get("productType") or "").lower()
            raw_id = raw.get("id")
            if raw_type != line["product_type"] or raw_id == line["id"]:
                continue
            try:
                pool.append(normalize_listing(raw))
            except FairPriceError:
                continue
        if not pool:
            continue
        pool.sort(key=lambda n: n["price_per_unit"])
        for candidate in pool:
            packs_needed = math.ceil(line["total_base_amount"] / candidate["base_amount"])
            candidate_total = round(candidate["total_cost"] * packs_needed, 2)
            if candidate_total >= line["line_total"]:
                continue
            savings = round(line["line_total"] - candidate_total, 2)
            alternatives.append({
                "replace": line["id"],
                "replace_name": line["product_name"],
                "with": candidate["id"],
                "with_name": candidate["product_name"],
                "packs_needed": packs_needed,
                "new_line_total": candidate_total,
                "savings_bdt": savings,
                "price_status": classify_price(
                    candidate["price_per_unit"],
                    median([p["price_per_unit"] for p in pool + [line]]),
                ),
                "trade_off": (
                    f"{candidate['brand'] or candidate['product_name']} at "
                    f"{candidate['pack_size']:g} {candidate['pack_unit']} costs BDT "
                    f"{candidate['price_per_unit']:g}/{candidate['base_unit']} "
                    f"vs BDT {line['price_per_unit']:g}/{line['base_unit']} — "
                    f"saves BDT {savings:g}, needs {packs_needed} packs."
                ),
            })
            break

    if alternatives:
        total_savings = round(sum(a["savings_bdt"] for a in alternatives), 2)
        outcome["cheaper_alternatives"] = alternatives
        outcome["potential_total_savings"] = total_savings
        outcome["revised_total"] = round(total_cost - total_savings, 2)
        outcome["fits_after_swaps"] = (total_cost - total_savings) <= budget
    return outcome

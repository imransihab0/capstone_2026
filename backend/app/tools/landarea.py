"""Deterministic land-area conversion engine.

CAPSTONE INVARIANT #1 — ZERO LLM ARITHMETIC.
Bangladeshi smallholdings are measured in local units (bigha, katha, decimal/
shotok) while every official agronomic recommendation — BARC's Fertilizer
Recommendation Guide, BRRI's variety manuals — is published per hectare. That
conversion is where a language model would silently invent a number, so it is
performed here, in unit-tested code, and the model is only ever handed the
result.

The bigha is not nationally standardised. The customary bigha is 33 decimals,
but large parts of Rajshahi and Dinajpur divisions trade on a 50-decimal bigha.
Getting this wrong misstates a farmer's fertilizer requirement by ~50%, so the
district variation is explicit in the signature rather than assumed.
"""

from __future__ import annotations

from typing import Any

#: Exact metric definitions (international survey values).
HECTARE_IN_SQ_METERS = 10_000.0
ACRE_IN_SQ_METERS = 4046.8564224
DECIMAL_IN_SQ_METERS = 40.468564224  # 1 decimal (shotok) = 1/100 acre

ACRE_TO_HECTARES = ACRE_IN_SQ_METERS / HECTARE_IN_SQ_METERS        # 0.40468564224
DECIMAL_TO_HECTARES = DECIMAL_IN_SQ_METERS / HECTARE_IN_SQ_METERS  # 0.0040468564224

#: 1 bigha = 20 katha, everywhere the unit is used.
KATHA_PER_BIGHA = 20

#: Decimals per bigha by district. Sourced from local land-record custom.
DISTRICT_BIGHA_VARIATIONS: dict[str, int] = {
    "standard": 33,
    "dinajpur": 50,
    "rajshahi": 50,
    "bogura": 33,
    "tangail": 33,
    "mymensingh": 33,
    "rangpur": 33,
    "comilla": 33,
    "cumilla": 33,
    "jashore": 33,
    "kushtia": 33,
    "sylhet": 33,
    "barishal": 33,
    "dhaka": 33,
    "khulna": 33,
    "chattogram": 40,
    "noakhali": 40,
}

SUPPORTED_UNITS = ("bigha", "katha", "decimal", "acre", "hectare")

#: Spellings a farmer or the agent may actually type, mapped to canonical units.
_UNIT_ALIASES: dict[str, str] = {
    "bigha": "bigha", "biga": "bigha", "bigah": "bigha", "বিঘা": "bigha",
    "katha": "katha", "kata": "katha", "kattha": "katha", "কাঠা": "katha",
    "decimal": "decimal", "decimals": "decimal", "shotok": "decimal",
    "shotangsho": "decimal", "satak": "decimal", "shatak": "decimal",
    "শতক": "decimal", "শতাংশ": "decimal",
    "acre": "acre", "acres": "acre", "একর": "acre",
    "hectare": "hectare", "hectares": "hectare", "ha": "hectare", "হেক্টর": "hectare",
}


class LandAreaError(ValueError):
    """Raised for an unusable area or unit, rather than guessing a value."""


def canonical_unit(unit: str) -> str:
    key = (unit or "").strip().lower()
    if key in _UNIT_ALIASES:
        return _UNIT_ALIASES[key]
    raise LandAreaError(
        f"Unsupported land unit {unit!r}. Supported: {', '.join(SUPPORTED_UNITS)}."
    )


def decimals_per_bigha(district: str | None = None, custom: float | None = None) -> float:
    """Resolve the local bigha size, preferring an explicit override."""
    if custom is not None:
        if custom <= 0:
            raise LandAreaError("customDecimalsPerBigha must be positive.")
        return float(custom)
    if district:
        return float(
            DISTRICT_BIGHA_VARIATIONS.get(
                district.strip().lower(), DISTRICT_BIGHA_VARIATIONS["standard"]
            )
        )
    return float(DISTRICT_BIGHA_VARIATIONS["standard"])


def _validate_amount(amount: Any, label: str) -> float:
    try:
        value = float(amount)
    except (TypeError, ValueError):
        raise LandAreaError(f"{label} must be a number, got {amount!r}.") from None
    if value != value or value in (float("inf"), float("-inf")):
        raise LandAreaError(f"{label} must be finite.")
    if value < 0:
        raise LandAreaError(f"{label} cannot be negative (got {value}).")
    return value


def normalize_to_hectares(
    amount: float,
    unit: str,
    district: str | None = None,
    custom_decimals_per_bigha: float | None = None,
    precision: int = 6,
) -> float:
    """Convert any supported local unit into hectares."""
    value = _validate_amount(amount, "Land area")
    if value == 0:
        return 0.0
    canonical = canonical_unit(unit)
    per_bigha = decimals_per_bigha(district, custom_decimals_per_bigha)

    if canonical == "hectare":
        hectares = value
    elif canonical == "acre":
        hectares = value * ACRE_TO_HECTARES
    elif canonical == "decimal":
        hectares = value * DECIMAL_TO_HECTARES
    elif canonical == "bigha":
        hectares = value * per_bigha * DECIMAL_TO_HECTARES
    else:  # katha
        hectares = value * (per_bigha / KATHA_PER_BIGHA) * DECIMAL_TO_HECTARES

    return round(hectares, precision)


def convert_hectares_to_unit(
    hectares: float,
    target_unit: str,
    district: str | None = None,
    custom_decimals_per_bigha: float | None = None,
    precision: int = 4,
) -> float:
    """Convert hectares back into a local unit (for display to the farmer)."""
    value = _validate_amount(hectares, "Hectares")
    if value == 0:
        return 0.0
    canonical = canonical_unit(target_unit)
    per_bigha = decimals_per_bigha(district, custom_decimals_per_bigha)

    if canonical == "hectare":
        result = value
    elif canonical == "acre":
        result = value / ACRE_TO_HECTARES
    elif canonical == "decimal":
        result = value / DECIMAL_TO_HECTARES
    elif canonical == "bigha":
        result = (value / DECIMAL_TO_HECTARES) / per_bigha
    else:  # katha
        result = (value / DECIMAL_TO_HECTARES) / (per_bigha / KATHA_PER_BIGHA)

    return round(result, precision)


def convert_land_area(
    amount: float,
    unit: str,
    district: str | None = None,
    custom_decimals_per_bigha: float | None = None,
) -> dict[str, Any]:
    """Agent-facing tool: normalise an area and express it in every unit.

    Returning *all* equivalents in one call means the agent never has to chain
    two conversions (and never has to do the second one itself).
    """
    canonical = canonical_unit(unit)
    per_bigha = decimals_per_bigha(district, custom_decimals_per_bigha)
    hectares = normalize_to_hectares(
        amount, canonical, district, custom_decimals_per_bigha
    )
    equivalents = {
        u: convert_hectares_to_unit(hectares, u, district, custom_decimals_per_bigha)
        for u in SUPPORTED_UNITS
    }
    return {
        "entered": {"amount": float(amount), "unit": canonical},
        "area_hectares": hectares,
        "area_acres": equivalents["acre"],
        "equivalents": equivalents,
        "square_meters": round(hectares * HECTARE_IN_SQ_METERS, 2),
        "bigha_basis": {
            "district": (district or "standard").lower(),
            "decimals_per_bigha": per_bigha,
            "note": (
                f"1 bigha = {per_bigha:g} decimals in this district. "
                "Rajshahi and Dinajpur customarily use a 50-decimal bigha; "
                "most other districts use 33."
            ),
        },
        "display": f"{amount:g} {canonical} ≈ {hectares:g} ha ({equivalents['acre']:g} acre)",
        "computed_by": "deterministic land-area engine (no LLM arithmetic)",
    }


def scale_per_hectare_rate(
    rate_per_hectare: float,
    area_amount: float,
    area_unit: str,
    district: str | None = None,
    nutrient: str | None = None,
) -> dict[str, Any]:
    """Apply an official per-hectare rate to a plot measured in local units.

    This is the single operation that turns "BARC says 250 kg urea per hectare"
    into "buy 33.5 kg for your 2-bigha plot" — the exact step a language model
    must never perform unaided.
    """
    rate = _validate_amount(rate_per_hectare, "Rate per hectare")
    hectares = normalize_to_hectares(area_amount, area_unit, district)
    total = round(rate * hectares, 3)
    return {
        "nutrient": nutrient or "input",
        "official_rate_per_hectare": rate,
        "plot": {
            "entered": f"{area_amount:g} {canonical_unit(area_unit)}",
            "area_hectares": hectares,
        },
        "total_required": total,
        "working": f"{rate:g} per ha × {hectares:g} ha = {total:g}",
        "computed_by": "deterministic land-area engine (no LLM arithmetic)",
    }

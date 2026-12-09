"""Tests for the deterministic land-area engine.

These guard invariant #1. A regression here silently misstates every
fertilizer dose and every cost in the system, so the district bigha variation
and the exact metric constants are pinned rather than approximated.
"""

import pytest

from app.tools import landarea as L


def test_metric_constants_are_exact():
    # 1 acre = 4046.8564224 m^2 by international definition.
    assert L.ACRE_TO_HECTARES == pytest.approx(0.40468564224, abs=1e-12)
    # 1 decimal (shotok) is one hundredth of an acre.
    assert L.DECIMAL_TO_HECTARES == pytest.approx(L.ACRE_TO_HECTARES / 100, abs=1e-12)


def test_standard_bigha_is_33_decimals():
    assert L.normalize_to_hectares(1, "bigha") == pytest.approx(0.133546, abs=1e-6)


def test_rajshahi_and_dinajpur_use_a_50_decimal_bigha():
    """The variation that matters most: a ~50% dose error if missed."""
    large = L.normalize_to_hectares(1, "bigha", district="Rajshahi")
    # Compared against the unrounded constants, not against the already-rounded
    # 33-decimal result, so the assertion does not re-measure the engine's own
    # documented 6-decimal rounding.
    assert large == pytest.approx(50 * L.DECIMAL_TO_HECTARES, abs=1e-6)
    assert L.normalize_to_hectares(1, "bigha", district="Dinajpur") == pytest.approx(large)
    standard = L.normalize_to_hectares(1, "bigha", district="Bogura")
    assert large / standard == pytest.approx(50 / 33, rel=1e-5)


def test_district_lookup_is_case_insensitive_and_falls_back_to_standard():
    assert L.decimals_per_bigha("RAJSHAHI") == 50
    assert L.decimals_per_bigha("Nowhere-upazila") == 33
    assert L.decimals_per_bigha(None) == 33


def test_twenty_katha_equals_one_bigha_in_every_district():
    for district in ("Bogura", "Rajshahi", "Chattogram"):
        assert L.normalize_to_hectares(20, "katha", district=district) == pytest.approx(
            L.normalize_to_hectares(1, "bigha", district=district)
        )


@pytest.mark.parametrize(
    ("amount", "unit"),
    [(2.5, "bigha"), (7, "katha"), (33, "decimal"), (1.5, "acre"), (0.4, "hectare")],
)
def test_conversion_round_trips(amount, unit):
    hectares = L.normalize_to_hectares(amount, unit, district="Bogura")
    back = L.convert_hectares_to_unit(hectares, unit, district="Bogura")
    assert back == pytest.approx(amount, rel=1e-4)


def test_bengali_and_romanised_unit_spellings_are_accepted():
    expected = L.normalize_to_hectares(1, "decimal")
    for spelling in ("shotok", "shatak", "Decimals", "শতক"):
        assert L.normalize_to_hectares(1, spelling) == pytest.approx(expected)


def test_zero_area_is_zero_not_an_error():
    assert L.normalize_to_hectares(0, "bigha") == 0.0
    assert L.convert_hectares_to_unit(0, "bigha") == 0.0


@pytest.mark.parametrize("bad", [-1, float("nan"), float("inf"), "two"])
def test_unusable_amounts_raise_rather_than_guess(bad):
    with pytest.raises(L.LandAreaError):
        L.normalize_to_hectares(bad, "bigha")


def test_unknown_unit_raises_and_names_the_supported_units():
    with pytest.raises(L.LandAreaError) as excinfo:
        L.normalize_to_hectares(1, "furlong")
    assert "bigha" in str(excinfo.value)


def test_convert_land_area_reports_the_bigha_basis_it_used():
    result = L.convert_land_area(2, "bigha", district="Rajshahi")
    assert result["bigha_basis"]["decimals_per_bigha"] == 50
    assert result["area_hectares"] == pytest.approx(0.404686, abs=1e-6)
    assert result["equivalents"]["acre"] == pytest.approx(1.0, rel=1e-4)
    assert "no LLM arithmetic" in result["computed_by"]


def test_scale_per_hectare_rate_shows_its_working():
    """The exact step a model must never perform unaided."""
    result = L.scale_per_hectare_rate(250, 2, "bigha", district="Bogura", nutrient="urea")
    assert result["total_required"] == pytest.approx(66.773, abs=1e-3)
    assert "0.267093" in result["working"]
    assert result["nutrient"] == "urea"


def test_scaling_is_district_sensitive():
    bogura = L.scale_per_hectare_rate(250, 1, "bigha", district="Bogura")
    rajshahi = L.scale_per_hectare_rate(250, 1, "bigha", district="Rajshahi")
    assert rajshahi["total_required"] > bogura["total_required"] * 1.4

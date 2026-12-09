"""Tests for the deterministic fertilizer engine.

This is the project's flagship calculation: an official published dose, scaled
to a plot measured in a local unit whose size depends on the district. A
regression here is the exact failure the whole architecture exists to prevent,
so the published figures are pinned against the shipped corpus.
"""

import pytest

from app.tools import fertilizer as F


def test_doses_are_parsed_for_the_shipped_crops():
    crops = F.supported_crops()
    assert {"boro_rice", "aman_rice", "wheat", "maize", "potato"} <= set(crops)


def test_boro_rice_matches_the_published_per_acre_dose():
    """Pinned to fertilizer_guide.md: Urea 110, TSP 40, MoP 48, Gypsum 24, Zn 4."""
    result = F.compute_fertilizer_requirement("boro_rice", 1, "acre")
    rates = {row["product"].lower(): row["kg_per_acre"] for row in result["requirements"]}
    assert rates["urea"] == 110
    assert rates["tsp"] == 40
    assert rates["mop"] == 48
    assert rates["gypsum"] == 24
    assert rates["zinc sulphate"] == 4


def test_one_acre_needs_exactly_the_published_rate():
    result = F.compute_fertilizer_requirement("boro_rice", 1, "acre")
    urea = next(r for r in result["requirements"] if r["product"].lower() == "urea")
    assert urea["total_kg"] == 110
    assert urea["bags_50kg"] == 2.2


def test_two_bigha_scales_correctly_in_a_33_decimal_district():
    result = F.compute_fertilizer_requirement("boro_rice", 2, "bigha", district="Bogura")
    assert result["plot"]["area_acres"] == pytest.approx(0.66, abs=0.01)
    urea = next(r for r in result["requirements"] if r["product"].lower() == "urea")
    assert urea["total_kg"] == pytest.approx(72.6, abs=0.1)


def test_the_same_plot_in_a_50_decimal_district_needs_more():
    """The failure this engine exists to prevent: ~50% under-fertilising."""
    bogura = F.compute_fertilizer_requirement("boro_rice", 2, "bigha", district="Bogura")
    rajshahi = F.compute_fertilizer_requirement("boro_rice", 2, "bigha", district="Rajshahi")
    urea_bogura = next(r for r in bogura["requirements"] if r["product"].lower() == "urea")
    urea_rajshahi = next(r for r in rajshahi["requirements"] if r["product"].lower() == "urea")
    assert urea_rajshahi["total_kg"] == pytest.approx(110.0, abs=0.5)
    assert urea_rajshahi["total_kg"] / urea_bogura["total_kg"] == pytest.approx(50 / 33, rel=1e-3)


@pytest.mark.parametrize("unit", ["bigha", "katha", "decimal", "acre", "hectare"])
def test_every_local_unit_is_accepted(unit):
    result = F.compute_fertilizer_requirement("wheat", 1, unit)
    assert "error" not in result
    assert result["plot"]["area_acres"] > 0


def test_a_single_product_can_be_requested():
    result = F.compute_fertilizer_requirement("boro_rice", 1, "acre", product="urea")
    assert len(result["requirements"]) == 1
    assert result["requirements"][0]["product"].lower() == "urea"


def test_product_aliases_resolve():
    for alias in ("urea", "Urea", "nitrogen", "ইউরিয়া"):
        result = F.compute_fertilizer_requirement("boro_rice", 1, "acre", product=alias)
        assert len(result["requirements"]) == 1, alias


def test_the_working_is_shown_for_every_line():
    """A number with no visible derivation is not auditable."""
    result = F.compute_fertilizer_requirement("boro_rice", 2, "bigha", district="Bogura")
    for row in result["requirements"]:
        assert "kg/acre" in row["working"] and "=" in row["working"]


def test_bag_counts_are_reported_because_farmers_buy_bags():
    result = F.compute_fertilizer_requirement("boro_rice", 1, "acre")
    urea = next(r for r in result["requirements"] if r["product"].lower() == "urea")
    assert urea["bags_50kg"] == pytest.approx(urea["total_kg"] / 50)


def test_the_application_schedule_comes_with_the_dose():
    """A dose without its split timing is incomplete and unsafe advice."""
    result = F.compute_fertilizer_requirement("boro_rice", 1, "acre")
    assert "split" in result["application_guidance"].lower()


def test_every_result_cites_its_published_source():
    result = F.compute_fertilizer_requirement("boro_rice", 1, "acre")
    assert "Fertilizer Recommendation Guide" in result["source"]
    assert "no LLM arithmetic" in result["computed_by"]


def test_an_unknown_crop_errors_rather_than_estimating():
    result = F.compute_fertilizer_requirement("banana", 1, "acre")
    assert "error" in result
    assert "Do not estimate" in result["error"]


def test_an_unlisted_product_errors_and_names_what_is_available():
    result = F.compute_fertilizer_requirement("boro_rice", 1, "acre", product="magnesium")
    assert "error" in result
    assert "Urea" in result["error"]


@pytest.mark.parametrize("bad", [0, -1])
def test_a_non_positive_area_errors(bad):
    assert "error" in F.compute_fertilizer_requirement("boro_rice", bad, "acre")


def test_an_unknown_unit_errors():
    assert "error" in F.compute_fertilizer_requirement("boro_rice", 1, "furlong")


@pytest.mark.parametrize(
    "text",
    [
        "how much urea do I need",
        "what fertilizer for my plot",
        "কত সার দিতে হবে",
        "koto sar lagbe",
    ],
)
def test_fertilizer_intent_is_detected(text):
    assert F.mentions_fertilizer(text)


def test_unrelated_questions_do_not_trigger_the_dose_path():
    assert not F.mentions_fertilizer("what is the weather tomorrow")

"""Tests for the deterministic fair-price engine.

The engine's whole purpose is to make incomparable packaging comparable, so the
cases below are built around packs that look cheap and are not, and packs that
look expensive and are not.
"""

import pytest

from app.tools import fairprice as F


def _listing(id_, pack_size, pack_unit, price, delivery=0, product_type="urea"):
    return {
        "id": id_,
        "product_type": product_type,
        "product_name": f"{product_type} {pack_size}{pack_unit}",
        "brand": "Test",
        "pack_size": pack_size,
        "pack_unit": pack_unit,
        "price": price,
        "delivery_charge": delivery,
    }


@pytest.mark.parametrize(
    ("size", "unit", "expected_amount", "expected_unit"),
    [
        (50, "kg", 50, "kg"),
        (250, "g", 0.25, "kg"),
        (1, "L", 1, "L"),
        (100, "ml", 0.1, "L"),
        (1, "packet", 1, "piece"),
        (5, "bag", 5, "piece"),
    ],
)
def test_pack_sizes_reduce_to_base_units(size, unit, expected_amount, expected_unit):
    result = F.normalize_pack_size(size, unit)
    assert result["base_amount"] == pytest.approx(expected_amount)
    assert result["base_unit"] == expected_unit


@pytest.mark.parametrize("bad", [0, -5, float("inf"), "a lot"])
def test_unusable_pack_size_raises(bad):
    with pytest.raises(F.FairPriceError):
        F.normalize_pack_size(bad, "kg")


def test_unknown_pack_unit_raises():
    with pytest.raises(F.FairPriceError):
        F.normalize_pack_size(1, "sack")


def test_delivery_is_included_in_the_unit_price():
    """A free-delivery bag and a cheap bag plus freight are not the same deal."""
    normalized = F.normalize_listing(_listing("a", 50, "kg", 1350, delivery=100))
    assert normalized["total_cost"] == 1450
    assert normalized["price_per_unit"] == 29.0


def test_a_small_pack_can_cost_far_more_per_kg_than_a_bag():
    bag = F.normalize_listing(_listing("bag", 50, "kg", 1100))
    scoop = F.normalize_listing(_listing("scoop", 1, "kg", 25, delivery=50))
    assert bag["price_per_unit"] == 22.0
    assert scoop["price_per_unit"] == 75.0


def test_negative_delivery_is_clamped_not_credited():
    normalized = F.normalize_listing(_listing("a", 1, "kg", 100, delivery=-500))
    assert normalized["delivery_charge"] == 0.0
    assert normalized["price_per_unit"] == 100.0


def test_camel_case_keys_are_accepted():
    normalized = F.normalize_listing(
        {
            "id": "x",
            "productType": "urea",
            "productName": "Urea",
            "packSize": 10,
            "packUnit": "kg",
            "price": 300,
            "deliveryCharge": 20,
        }
    )
    assert normalized["price_per_unit"] == 32.0


def test_a_missing_price_raises_rather_than_defaulting_to_zero():
    with pytest.raises(F.FairPriceError):
        F.normalize_listing({"id": "x", "pack_size": 1, "pack_unit": "kg"})


@pytest.mark.parametrize(
    ("price", "median", "expected"),
    [
        (22, 22, "fair"),
        (26, 22, "fair"),          # +18%, inside the band
        (28, 22, "overpriced"),    # +27%
        (14, 22, "fair"),          # -36%, inside the band
        (12, 22, "suspiciously_low"),  # -45%
        (22, 0, "unverified"),
    ],
)
def test_price_classification_bands(price, median, expected):
    assert F.classify_price(price, median) == expected


def test_comparison_ranks_by_true_unit_price_and_flags_both_tails():
    listings = [
        _listing("bag", 50, "kg", 1100),            # 22.00/kg  (median)
        _listing("mid", 10, "kg", 260, delivery=40),  # 30.00/kg  overpriced
        _listing("fake", 50, "kg", 520),            # 10.40/kg  suspiciously low
    ]
    result = F.compare_listings(listings)
    order = [row["id"] for row in result["ranked_listings"]]
    assert order == ["fake", "bag", "mid"]
    assert result["benchmark_medians"]["kg"] == 22.0
    statuses = {row["id"]: row["price_status"] for row in result["ranked_listings"]}
    assert statuses == {
        "fake": "suspiciously_low",
        "bag": "fair",
        "mid": "overpriced",
    }
    # The cheapest offer is NOT the recommendation when it is suspiciously low.
    assert result["cheapest_by_unit_price"] == "fake"
    assert result["recommended"] == "bag"


def test_medians_are_taken_per_base_unit_not_across_them():
    """A price per kg and a price per litre are not comparable quantities."""
    result = F.compare_listings(
        [
            _listing("solid", 1, "kg", 650, product_type="mancozeb"),
            _listing("liquid", 1, "L", 3500, product_type="mancozeb"),
        ]
    )
    assert result["benchmark_medians"] == {"kg": 650.0, "L": 3500.0}
    assert all(row["price_status"] == "fair" for row in result["ranked_listings"])


def test_an_unusable_listing_is_rejected_without_losing_the_rest():
    result = F.compare_listings(
        [_listing("good", 1, "kg", 100), {"id": "broken", "price": "free"}]
    )
    assert [row["id"] for row in result["ranked_listings"]] == ["good"]
    assert result["rejected"][0]["listing"] == "broken"


def test_empty_comparison_returns_an_error_not_an_empty_ranking():
    assert "error" in F.compare_listings([])


def test_basket_within_budget_reports_the_surplus():
    items = [dict(_listing("bag", 50, "kg", 1100), quantity_packs=2)]
    result = F.evaluate_basket(items, budget_bdt=3000)
    assert result["total_cost"] == 2200
    assert result["within_budget"] is True
    assert result["variance_bdt"] == 800
    assert "cheaper_alternatives" not in result


def test_basket_over_budget_proposes_a_swap_sized_to_the_same_quantity():
    # 100 kg wanted as 100 x 1 kg scoops at 40/kg = 4000, over a 2500 budget.
    items = [dict(_listing("scoop", 1, "kg", 40), quantity_packs=100)]
    catalog = [_listing("bag", 50, "kg", 1100)]  # 22/kg, needs 2 bags
    result = F.evaluate_basket(items, budget_bdt=2500, catalog=catalog)

    assert result["within_budget"] is False
    swap = result["cheaper_alternatives"][0]
    assert swap["replace"] == "scoop"
    assert swap["with"] == "bag"
    assert swap["packs_needed"] == 2
    assert swap["new_line_total"] == 2200
    assert swap["savings_bdt"] == 1800
    assert result["fits_after_swaps"] is True


def test_no_swap_is_proposed_when_the_alternative_is_not_actually_cheaper():
    """Pack sizing can erase a better unit price."""
    items = [dict(_listing("small", 1, "kg", 30), quantity_packs=1)]
    # Cheaper per kg, but only sold in a 50 kg bag: 1100 to replace 30.
    catalog = [_listing("bag", 50, "kg", 1100)]
    result = F.evaluate_basket(items, budget_bdt=10, catalog=catalog)
    assert result["within_budget"] is False
    assert "cheaper_alternatives" not in result


def test_basket_rejects_a_non_positive_quantity():
    with pytest.raises(F.FairPriceError):
        F.evaluate_basket([dict(_listing("a", 1, "kg", 10), quantity_packs=0)], 100)


def test_empty_basket_returns_an_error():
    assert "error" in F.evaluate_basket([], 1000)

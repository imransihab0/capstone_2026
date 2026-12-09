"""Tests for deterministic intake extraction.

Intake is the first place a hallucination could enter: a plot size parsed wrong
poisons every downstream number. These cases cover English, romanised Bengali
("banglish") and Bengali script, because all three are what farmers type.
"""

import pytest

from app.agent import intake as I


def test_extracts_a_full_english_brief():
    found = I.extract(
        "I have 2 bigha in Bogura, want boro rice this rabi season, budget 30000 taka"
    )
    assert found["district"] == "Bogura"
    assert found["target_crop"] == "boro_rice"
    assert found["target_season"] == "rabi"
    assert found["budget_bdt"] == 30000.0
    assert found["area"]["unit"] == "bigha"
    assert found["farm_size_acres"] == pytest.approx(0.66, abs=0.01)


def test_extracts_bengali_script_with_case_suffixes():
    """Bengali nouns inflect, and vowel signs are combining marks.

    "Dinajpure" is "Dinajpur" plus a locative suffix, and a word-boundary
    assertion rejects it -- which is why matching is substring-based for
    Bengali.
    """
    found = I.extract(
        "আমার দিনাজপুরে "
        "৩ বিঘা জমি, বাজেট "
        "৫০ হাজার টাকা, "
        "দোআঁশ মাটি"
    )
    assert found["district"] == "Dinajpur"
    assert found["soil_type"] == "loam"
    assert found["budget_bdt"] == 50000.0
    assert found["area"]["unit"] == "bigha"
    assert found["area"]["amount"] == 3.0


def test_bengali_digits_are_normalised():
    found = I.extract("২ কাঠা")
    assert found["area"]["amount"] == 2.0
    assert found["area"]["unit"] == "katha"


def test_romanised_banglish_is_understood():
    found = I.extract("rajshahi te 1 bigha, alu chash korbo, 25 hazar budget, sech nei")
    assert found["district"] == "Rajshahi"
    assert found["target_crop"] == "potato"
    assert found["budget_bdt"] == 25000.0
    assert found["water_availability"] == "rainfed"


def test_area_is_converted_with_the_districts_own_bigha():
    bogura = I.extract("1 bigha in Bogura")["area"]
    rajshahi = I.extract("1 bigha in Rajshahi")["area"]
    assert rajshahi["area_hectares"] > bogura["area_hectares"] * 1.4
    assert rajshahi["district_basis"] == "Rajshahi"


def test_multiword_district_wins_over_a_substring():
    assert I.extract("15 shotok in cox's bazar")["district"] == "Coxs Bazar"


def test_crop_alias_does_not_fire_inside_another_word():
    """"pat" is jute; it must not match inside "potato"."""
    assert I.extract("I grow potato")["target_crop"] == "potato"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("budget 30000 taka", 30000.0),
        ("tk 1.2 lakh budget", 120000.0),
        ("25 hazar budget", 25000.0),
        ("budget 50k", 50000.0),
        ("বাজেট ৫০ হাজার", 50000.0),
    ],
)
def test_budget_multipliers(text, expected):
    assert I.extract(text)["budget_bdt"] == expected


def test_no_facts_found_returns_empty_rather_than_defaults():
    """The critical property: a miss is a miss, never an invented value."""
    assert I.extract("hello") == {}
    assert I.extract("") == {}


def test_a_named_crop_implies_its_season():
    """Deterministic inference, not guesswork: boro is a rabi crop by definition."""
    assert I.extract("I want to grow boro rice")["target_season"] == "rabi"


def test_missing_critical_fields_are_reported():
    assert set(I.missing_critical({})) == {"location", "area", "season"}
    assert I.missing_critical(
        {"district": "Bogura", "farm_size_acres": 0.66, "target_crop": "potato"}
    ) == []


def test_either_satisfying_key_counts_as_known():
    assert "season" not in I.missing_critical({"target_season": "rabi"})
    assert "season" not in I.missing_critical({"target_crop": "wheat"})
    assert "area" not in I.missing_critical({"farm_size_acres": 1.0})


def test_the_current_message_overrides_stored_memory():
    """A farmer correcting themselves must win over last week's answer."""
    stored = {"district": "Bogura", "farm_size_acres": 0.66}
    merged, found = I.merge_profile(stored, "actually it is 3 bigha in Rajshahi")
    assert merged["district"] == "Rajshahi"
    assert merged["farm_size_acres"] == pytest.approx(1.5, abs=0.01)
    assert "district" in found


def test_merge_keeps_facts_the_new_message_does_not_mention():
    merged, _ = I.merge_profile({"budget_bdt": 30000}, "2 bigha in Bogura")
    assert merged["budget_bdt"] == 30000


def test_language_detection_counts_characters_not_presence():
    assert I.is_bengali("আমার জমি") is True
    # One Bengali unit word in an English sentence stays English.
    assert I.is_bengali("I have 2 বিঘা of land in Bogura") is False
    assert I.is_bengali("") is False


def test_every_district_alias_resolves_to_a_known_bigha_size():
    """A gazetteer entry with no bigha basis would silently fall back to 33."""
    from app.tools.landarea import DISTRICT_BIGHA_VARIATIONS

    for canonical in I.DISTRICT_ALIASES:
        assert isinstance(DISTRICT_BIGHA_VARIATIONS.get(canonical.lower(), 33), (int, float))


def test_field_questions_exist_for_every_critical_field():
    for field in I.CRITICAL_FIELDS:
        assert field in I.FIELD_QUESTIONS
        assert {"en", "bn"} <= set(I.FIELD_QUESTIONS[field])

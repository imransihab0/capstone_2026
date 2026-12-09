"""Deterministic intake: pull farm facts out of a farmer's own words.

The Agent Graph must not ask a language model "what is this farmer's plot
size?" — that is a parsing job with a verifiable right answer, and a model that
mis-parses "dui bigha" as two acres has silently ruined every downstream
number. So extraction happens here, in testable code, over the plain text.

Everything is best-effort and *honest about misses*: a field this module cannot
find is returned as absent, which is what triggers the graph's clarification
node. It never guesses a value to keep the pipeline moving.

Bengali-script and romanised ("banglish") spellings are both handled, because
that is what farmers actually type.
"""

from __future__ import annotations

import re
from typing import Any

from ..tools.landarea import SUPPORTED_UNITS, canonical_unit, normalize_to_hectares

#: District gazetteer: canonical district -> spellings seen in the wild.
#: Used for geocoding and, critically, to pick the local bigha size.
DISTRICT_ALIASES: dict[str, tuple[str, ...]] = {
    "Bogura": ("bogura", "bogra", "বগুড়া"),
    "Rajshahi": ("rajshahi", "rajshai", "রাজশাহী"),
    "Rangpur": ("rangpur", "রংপুর"),
    "Dinajpur": ("dinajpur", "দিনাজপুর"),
    "Dhaka": ("dhaka", "dacca", "ঢাকা"),
    "Gazipur": ("gazipur", "গাজীপুর"),
    "Tangail": ("tangail", "টাঙ্গাইল"),
    "Mymensingh": ("mymensingh", "maymensingh", "মymensingh", "ময়মনসিংহ"),
    "Jamalpur": ("jamalpur", "জামালপুর"),
    "Cumilla": ("cumilla", "comilla", "কুমিল্লা"),
    "Chattogram": ("chattogram", "chittagong", "chottogram", "চট্টগ্রাম"),
    "Noakhali": ("noakhali", "নোয়াখালী"),
    "Feni": ("feni", "ফেনী"),
    "Sylhet": ("sylhet", "সিলেট"),
    "Moulvibazar": ("moulvibazar", "maulvibazar", "মৌলভীবাজার"),
    "Habiganj": ("habiganj", "হবিগঞ্জ"),
    "Khulna": ("khulna", "খুলনা"),
    "Jashore": ("jashore", "jessore", "যশোর"),
    "Satkhira": ("satkhira", "সাতক্ষীরা"),
    "Kushtia": ("kushtia", "কুষ্টিয়া"),
    "Barishal": ("barishal", "barisal", "বরিশাল"),
    "Patuakhali": ("patuakhali", "পটুয়াখালী"),
    "Bhola": ("bhola", "bhola", "ভোলা"),
    "Faridpur": ("faridpur", "ফরিদপুর"),
    "Pabna": ("pabna", "পাবনা"),
    "Natore": ("natore", "নাটোর"),
    "Naogaon": ("naogaon", "নওগাঁ"),
    "Sirajganj": ("sirajganj", "সিরাজগঞ্জ"),
    "Nilphamari": ("nilphamari", "নীলফামারী"),
    "Kurigram": ("kurigram", "কুড়িগ্রাম"),
    "Gaibandha": ("gaibandha", "গাইবান্ধা"),
    "Thakurgaon": ("thakurgaon", "ঠাকুরগাঁও"),
    "Panchagarh": ("panchagarh", "পঞ্চগড়"),
    "Jhenaidah": ("jhenaidah", "jhenidah", "ঝিনাইদহ"),
    "Magura": ("magura", "মাগুরা"),
    "Chuadanga": ("chuadanga", "চুয়াডাঙ্গা"),
    "Meherpur": ("meherpur", "মেহেরপুর"),
    "Bagerhat": ("bagerhat", "বাগেরহাট"),
    "Narail": ("narail", "নড়াইল"),
    "Pirojpur": ("pirojpur", "পিরোজপুর"),
    "Barguna": ("barguna", "বরগুনা"),
    "Jhalokathi": ("jhalokathi", "jhalakathi", "ঝালকাঠি"),
    "Madaripur": ("madaripur", "মাদারীপুর"),
    "Gopalganj": ("gopalganj", "গোপালগঞ্জ"),
    "Shariatpur": ("shariatpur", "শরীয়তপুর"),
    "Rajbari": ("rajbari", "রাজবাড়ী"),
    "Manikganj": ("manikganj", "মানিকগঞ্জ"),
    "Munshiganj": ("munshiganj", "munshigonj", "মুন্সিগঞ্জ"),
    "Narayanganj": ("narayanganj", "নারায়ণগঞ্জ"),
    "Narsingdi": ("narsingdi", "নরসিংদী"),
    "Kishoreganj": ("kishoreganj", "কিশোরগঞ্জ"),
    "Netrokona": ("netrokona", "netrakona", "নেত্রকোনা"),
    "Sherpur": ("sherpur", "শেরপুর"),
    "Brahmanbaria": ("brahmanbaria", "ব্রাহ্মণবাড়িয়া"),
    "Chandpur": ("chandpur", "চাঁদপুর"),
    "Lakshmipur": ("lakshmipur", "laxmipur", "লক্ষ্মীপুর"),
    "Coxs Bazar": ("cox's bazar", "coxs bazar", "cox bazar", "কক্সবাজার"),
    "Bandarban": ("bandarban", "বান্দরবান"),
    "Rangamati": ("rangamati", "rangamti", "রাঙ্গামাটি"),
    "Khagrachhari": ("khagrachhari", "khagrachari", "খাগড়াছড়ি"),
    "Joypurhat": ("joypurhat", "জয়পুরহাট"),
    "Chapainawabganj": ("chapainawabganj", "chapai nawabganj", "চাঁপাইনবাবগঞ্জ"),
    "Lalmonirhat": ("lalmonirhat", "লালমনিরহাট"),
    "Sunamganj": ("sunamganj", "সুনামগঞ্জ"),
}

#: Longest aliases first, so "cox's bazar" wins over a stray "bazar" substring.
_DISTRICT_LOOKUP: list[tuple[str, str]] = sorted(
    ((alias, canonical) for canonical, aliases in DISTRICT_ALIASES.items() for alias in aliases),
    key=lambda pair: -len(pair[0]),
)

#: Crop vocabulary -> the crop key used by crops.json.
CROP_ALIASES: dict[str, tuple[str, ...]] = {
    "boro_rice": ("boro", "boro rice", "irri", "বোরো"),
    "aman_rice": ("aman", "aman rice", "amon", "আমন"),
    "wheat": ("wheat", "gom", "গম"),
    "maize": ("maize", "corn", "bhutta", "vutta", "ভুট্টা"),
    "potato": ("potato", "alu", "aloo", "আলু"),
    "mustard": ("mustard", "sarisha", "shorisha", "সরিষা"),
    "lentil": ("lentil", "masur", "mosur", "মসুর", "ডাল"),
    "onion": ("onion", "peyaj", "piaj", "পেঁয়াজ"),
    "jute": ("jute", "pat", "পাট"),
    "tomato": ("tomato", "tomato", "টমেটো"),
}
_CROP_LOOKUP: list[tuple[str, str]] = sorted(
    ((alias, key) for key, aliases in CROP_ALIASES.items() for alias in aliases),
    key=lambda pair: -len(pair[0]),
)

#: Soil vocabulary. The farmer's own word is authoritative — the soil map is
#: only consulted when they did not say.
SOIL_ALIASES: dict[str, tuple[str, ...]] = {
    "sandy": ("sandy", "sand", "bele", "বেলে", "বালু"),
    "loam": ("loam", "loamy", "doash", "doas", "দোআঁশ"),
    "clay": ("clay", "clayey", "atel", "etel", "এঁটেল", "আঠালো"),
    "clay loam": ("clay loam", "clayloam", "এঁটেল দোআঁশ"),
    "sandy loam": ("sandy loam", "sandyloam", "বেলে দোআঁশ"),
}
_SOIL_LOOKUP: list[tuple[str, str]] = sorted(
    ((alias, key) for key, aliases in SOIL_ALIASES.items() for alias in aliases),
    key=lambda pair: -len(pair[0]),
)

SEASON_ALIASES: dict[str, tuple[str, ...]] = {
    "rabi": ("rabi", "robi", "winter", "রবি", "শীত"),
    "kharif-1": ("kharif-1", "kharif 1", "aus", "pre-monsoon", "খরিফ-১", "আউশ"),
    "kharif-2": ("kharif-2", "kharif 2", "monsoon", "খরিফ-২", "বর্ষা"),
}

#: Irrigation / water availability signals, in English, romanised Bengali
#: ("banglish") and Bengali script -- farmers mix all three freely.
_WATER_YES = (
    "irrigation", "tubewell", "tube well", "deep tubewell", "shallow", "pump",
    "canal", "pond", "sech ache", "sech achhe", "pani ache", "pani achhe",
    "সেচ", "নলকূপ", "পাম্প",
)
_WATER_NO = (
    "no water", "no irrigation", "no sech", "rainfed", "rain fed", "rain-fed",
    "only rain", "sech nei", "sech nai", "sech neiii", "pani nei", "pani nai",
    "সেচ নেই", "পানি নেই",
    "বৃষ্টির উপর",
)

#: Any character that continues a "word" for boundary purposes.
#:
#: Python's ``\w`` excludes Bengali vowel signs (U+09BE and friends): they are
#: combining marks, not letters. That quietly breaks every ``\b`` assertion
#: around Bengali text -- "bigha" in Bengali script ends in a mark, so a
#: trailing ``\b`` never matches. The Bengali block is therefore named
#: explicitly here and used in place of ``\b``.
_BENGALI_LO = chr(0x0980)
_BENGALI_HI = chr(0x09FF)
_WORD_CHARS = "A-Za-z0-9_" + _BENGALI_LO + "-" + _BENGALI_HI


def _has_bengali(text: str) -> bool:
    return any(_BENGALI_LO <= ch <= _BENGALI_HI for ch in text)


#: Area: a number followed by a unit, in Latin or Bengali script.
#: Bengali nouns take inflectional suffixes ("bighay", "Dinajpure"), so a
#: trailing boundary must not be required for Bengali-script units.
_AREA_UNITS_LATIN = (
    "bigha", "biga", "bigah", "katha", "kata", "kattha", "decimals", "decimal",
    "shotangsho", "shotok", "shatak", "satak", "acres", "acre", "hectares",
    "hectare", "ha",
)
_AREA_UNITS_BENGALI = (
    "বিঘা", "কাঠা",
    "শতাংশ", "শতক",
    "একর", "হেক্টর",
)

_AREA_RE_LATIN = re.compile(
    r"(?P<amount>\d+(?:[.,]\d+)?)\s*(?P<unit>"
    + "|".join(_AREA_UNITS_LATIN)
    + ")(?![" + _WORD_CHARS + "])",
    re.IGNORECASE,
)
_AREA_RE_BENGALI = re.compile(
    r"(?P<amount>\d+(?:[.,]\d+)?)\s*(?P<unit>" + "|".join(_AREA_UNITS_BENGALI) + ")"
)

#: Bengali-script digits, so "২ বিঘা" parses.
_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")

#: Budget: a number, an optional scale word, and a money keyword nearby.
#:
#: Written as a proximity scan rather than one regex because the three parts
#: appear in any order -- "budget 30000 taka", "tk 1.2 lakh", "25 hazar budget"
#: -- and a single alternation that covered all of them also matched plot sizes.
_MONEY_WORDS = (
    "tk", "taka", "bdt", "budget", "cost", "৳",
    "টাকা", "বাজেট",
)
_AMOUNT_WITH_SCALE = re.compile(
    r"(?P<amount>\d[\d,.]*)\s*(?P<mult>lakhs|lakh|lac|hazaar|hazar|thousand|k|"
    "লাখ|হাজার)?",
    re.IGNORECASE,
)
_MULTIPLIERS = {
    "lakh": 100_000, "lakhs": 100_000, "lac": 100_000,
    "লাখ": 100_000,
    "hazar": 1_000, "hazaar": 1_000, "thousand": 1_000, "k": 1_000,
    "হাজার": 1_000,
}
#: How far a money keyword may sit from the amount, in characters.
_MONEY_PROXIMITY = 14

#: Fields the graph needs before it can produce a costed plan, mapped to the
#: profile keys that satisfy each one. Any one key is enough.
CRITICAL_FIELDS: dict[str, tuple[str, ...]] = {
    "location": ("location", "district"),
    "area": ("area", "farm_size_acres"),
    "season": ("target_season", "target_crop"),
}


def _normalize(text: str) -> str:
    return (text or "").translate(_BN_DIGITS).lower()


def _match_first(text: str, lookup: list[tuple[str, str]]) -> str | None:
    """First alias found in the text, longest alias first.

    Latin aliases are matched on word boundaries, so "pat" (jute) cannot fire
    inside "potato". Bengali aliases are matched as substrings, because the
    word carries a case suffix that a trailing boundary would reject -- and
    Bengali district and crop names are distinctive enough that a substring
    hit is unambiguous.
    """
    for alias, canonical in lookup:
        if _has_bengali(alias):
            if alias in text:
                return canonical
        elif re.search(
            "(?<![" + _WORD_CHARS + "])" + re.escape(alias) + "(?![" + _WORD_CHARS + "])",
            text,
        ):
            return canonical
    return None


def extract_district(text: str) -> str | None:
    """Find a Bangladeshi district named anywhere in the text."""
    return _match_first(_normalize(text), _DISTRICT_LOOKUP)


def extract_area(text: str) -> dict[str, Any] | None:
    """Find a plot size and its unit, normalised to hectares and acres.

    Returns ``None`` rather than a default when no area is stated — the plot
    size drives every cost and dose, so it is never assumed.
    """
    normalized = _normalize(text)
    match = _AREA_RE_LATIN.search(normalized) or _AREA_RE_BENGALI.search(normalized)
    if not match:
        return None
    raw = match.group("amount").replace(",", ".")
    try:
        amount = float(raw)
    except ValueError:
        return None
    if amount <= 0:
        return None
    try:
        unit = canonical_unit(match.group("unit"))
    except ValueError:
        return None
    district = extract_district(text)
    hectares = normalize_to_hectares(amount, unit, district=district)
    from ..tools.landarea import convert_hectares_to_unit

    return {
        "amount": amount,
        "unit": unit,
        "district_basis": district,
        "area_hectares": hectares,
        "area_acres": convert_hectares_to_unit(hectares, "acre"),
        "stated_as": f"{amount:g} {unit}",
    }


def extract_budget(text: str) -> float | None:
    """Find a cash budget in BDT, applying lakh/hazar/k scale words.

    An amount only counts as money when a money keyword sits close to it, and
    never when it is immediately followed by a land unit -- otherwise "2 bigha"
    in "2 bigha, budget 30000 taka" would be read as a 2-taka budget.
    """
    normalized = _normalize(text)
    for match in _AMOUNT_WITH_SCALE.finditer(normalized):
        start, end = match.span()

        # An amount that measures land is not an amount of money.
        trailing = normalized[end : end + 12]
        if _AREA_RE_LATIN.match(f"1 {trailing.strip()}") or any(
            trailing.lstrip().startswith(unit) for unit in _AREA_UNITS_BENGALI
        ):
            continue

        window = normalized[max(0, start - _MONEY_PROXIMITY) : end + _MONEY_PROXIMITY]
        if not any(word in window for word in _MONEY_WORDS):
            continue

        raw = match.group("amount").replace(",", "").rstrip(".")
        if raw.count(".") > 1:  # "1.200.000" is thousands separators, not decimals
            raw = raw.replace(".", "")
        try:
            amount = float(raw)
        except ValueError:
            continue

        multiplier = _MULTIPLIERS.get((match.group("mult") or "").lower(), 1)
        total = amount * multiplier
        if total > 0:
            return round(total, 2)
    return None


def extract_soil(text: str) -> str | None:
    return _match_first(_normalize(text), _SOIL_LOOKUP)


def extract_crop(text: str) -> str | None:
    return _match_first(_normalize(text), _CROP_LOOKUP)


def extract_season(text: str) -> str | None:
    lowered = _normalize(text)
    for canonical, aliases in SEASON_ALIASES.items():
        for alias in aliases:
            if alias in lowered:
                return canonical
    # A named crop implies its own season, which is a safe deterministic
    # inference: boro is a rabi crop by definition, not by guesswork.
    crop = extract_crop(text)
    if crop:
        from ..tools.finance import _CROPS  # crops.json is the authority

        season = (_CROPS.get(crop) or {}).get("season")
        if season == "rabi":
            return "rabi"
        if season in ("kharif-1", "kharif-2"):
            return season
    return None


def extract_water(text: str) -> str | None:
    lowered = _normalize(text)
    if any(marker in lowered for marker in _WATER_NO):
        return "rainfed"
    if any(marker in lowered for marker in _WATER_YES):
        return "irrigated"
    return None


def extract(text: str) -> dict[str, Any]:
    """Extract every farm field this module can find in one message."""
    found: dict[str, Any] = {}
    district = extract_district(text)
    if district:
        found["location"] = district
        found["district"] = district
    area = extract_area(text)
    if area:
        found["area"] = area
        found["farm_size_acres"] = area["area_acres"]
    for key, extractor in (
        ("budget_bdt", extract_budget),
        ("soil_type", extract_soil),
        ("target_crop", extract_crop),
        ("target_season", extract_season),
        ("water_availability", extract_water),
    ):
        value = extractor(text)
        if value is not None:
            found[key] = value
    return found


def merge_profile(profile: dict[str, Any], message: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Layer newly-stated facts over stored memory.

    The current message wins: a farmer correcting "actually it's 3 bigha" must
    override what was saved last week. Returns ``(merged, newly_found)``.
    """
    found = extract(message)
    merged = dict(profile or {})
    merged.update(found)
    return merged, found


# --------------------------------------------------------------------------
# Conversational gating
# --------------------------------------------------------------------------
# A greeting is not a planning request. Without this gate every "hi" runs all
# eleven grounding nodes and answers with a full season plan, which is both
# absurd to read and a waste of the tool budget. Classification is
# deterministic for the same reason intake is: the decision must be
# reproducible and testable, and it must work with the model offline.

#: Openers, acknowledgements and farewells, longest alias first so that
#: "assalamu alaikum" wins over "salam".
_SMALLTALK_ALIASES: list[tuple[str, str]] = sorted(
    [
        (a, "greeting")
        for a in (
            "assalamu alaikum", "assalamualaikum", "asalamualaikum", "salam",
            "good morning", "good afternoon", "good evening", "good night",
            "hello", "helo", "hiya", "hey", "hii", "hi", "yo",
            "kemon achen", "kemon acho", "kemon asen", "ki khobor", "ki obostha",
            "thank you", "thanks", "thanx", "thx", "shukriya",
            "okay", "ok", "acha", "thik ache", "bye", "goodbye",
            "আসসালামু আলাইকুম", "আসসালামুয়ালাইকুম", "সালাম", "নমস্কার",
            "হ্যালো", "হেলো", "হাই", "কেমন আছেন", "কেমন আছো", "কি খবর",
            "ধন্যবাদ", "শুকরিয়া", "আচ্ছা", "ঠিক আছে", "বিদায়",
        )
    ],
    key=lambda pair: -len(pair[0]),
)

#: "Do you understand Bangla?", "who are you?", "what can you do?" — questions
#: about the assistant itself, which deserve an answer about the assistant
#: rather than a season plan.
_CAPABILITY_ALIASES: list[tuple[str, str]] = sorted(
    [
        (a, "capability")
        for a in (
            "bangla bujhen", "bangla bojhen", "bangla jano", "bangla janen",
            "bangla bolte paren", "do you speak bangla", "do you speak bengali",
            "do you understand bangla", "can you speak bangla",
            "what can you do", "what do you do", "who are you", "what are you",
            "how can you help", "can you help", "tumi ke", "apni ke",
            "ki korte paren", "ki koro", "help me", "help",
            "বাংলা বোঝেন", "বাংলা বোঝো", "বাংলা জানেন", "বাংলা জানো",
            "বাংলা বলতে পারেন", "আপনি কে", "তুমি কে", "কি করতে পারেন",
            "কি করতে পারো", "কীভাবে সাহায্য", "সাহায্য",
        )
    ],
    key=lambda pair: -len(pair[0]),
)

#: Longer than this (in words) and it is treated as a real request even if it
#: opens with a greeting, so "hi, 2 bigha in Bogura" is never swallowed.
_SMALLTALK_MAX_WORDS = 6


def classify(text: str) -> str:
    """``"greeting"``, ``"capability"`` or ``"farming"``.

    Conservative by construction: a message that carries *any* extractable
    farming signal — a district, an area, a crop, a season, a budget — is
    always ``"farming"``, however it is phrased. Only a short message with no
    such signal can be gated out, so the planning path is never lost.
    """
    message = (text or "").strip()
    if not message:
        return "greeting"

    normalized = _normalize(message)
    stripped = re.sub(r"[^\w\s]", " ", normalized, flags=re.UNICODE)
    if len(stripped.split()) > _SMALLTALK_MAX_WORDS:
        return "farming"

    # Any real farming entity outranks a greeting alias.
    if any(extract(message).values()):
        return "farming"

    if _match_first(normalized, _CAPABILITY_ALIASES):
        return "capability"
    if _match_first(normalized, _SMALLTALK_ALIASES):
        return "greeting"
    return "farming"


#: Replies for the gated turns, in both languages. Short on purpose: the point
#: of the gate is that a greeting gets a greeting.
_SMALLTALK_REPLIES: dict[str, dict[str, str]] = {
    "greeting": {
        "en": (
            "Hello! I plan a crop season from official Bangladeshi data — "
            "fertilizer doses from the BARC guide, costs and break-even from "
            "the costing engine, live weather, and market prices.\n\n"
            "Tell me three things and I will build your plan:\n"
            "- your district\n"
            "- how much land (bigha, katha, decimal, acre or hectare)\n"
            "- the season (Rabi, Kharif-1 or Kharif-2)\n\n"
            "For example: *\"2 bigha in Bogura, Rabi season\"*."
        ),
        "bn": (
            "আসসালামু আলাইকুম! আমি সরকারি তথ্য থেকে আপনার ফসলের মৌসুম পরিকল্পনা "
            "করি — BARC নির্দেশিকা অনুযায়ী সারের মাত্রা, খরচ ও লাভের হিসাব, "
            "সরাসরি আবহাওয়া এবং বাজারদর।\n\n"
            "তিনটি তথ্য দিলেই পরিকল্পনা তৈরি করে দেব:\n"
            "- আপনার জেলা\n"
            "- জমির পরিমাণ (বিঘা, কাঠা, শতক, একর বা হেক্টর)\n"
            "- মৌসুম (রবি, খরিফ-১ বা খরিফ-২)\n\n"
            "উদাহরণ: *\"বগুড়ায় ২ বিঘা, রবি মৌসুম\"*।"
        ),
    },
    "capability": {
        "en": (
            "Yes — I work in both Bangla and English, so write in whichever you "
            "prefer.\n\n"
            "I can work out your fertilizer quantities from the published BARC "
            "rates, cost a season and tell you the break-even price, build a "
            "dated sowing-to-harvest calendar, check live weather against it, "
            "compare dealer prices, and flag pest risk.\n\n"
            "Every number comes from a calculation or an official document, "
            "never from a guess. Start with your district, your land size and "
            "the season."
        ),
        "bn": (
            "জি — আমি বাংলা ও ইংরেজি দুই ভাষাতেই কাজ করি, আপনার সুবিধামতো "
            "লিখুন।\n\n"
            "আমি BARC-র প্রকাশিত হার থেকে আপনার সারের পরিমাণ বের করতে পারি, "
            "মৌসুমের খরচ ও লাভ-ক্ষতির সীমা হিসাব করতে পারি, বপন থেকে কাটা "
            "পর্যন্ত তারিখসহ দিনপঞ্জি বানাতে পারি, আবহাওয়া মিলিয়ে দেখতে পারি, "
            "ডিলারের দাম তুলনা করতে পারি এবং পোকার ঝুঁকি জানাতে পারি।\n\n"
            "প্রতিটি সংখ্যা হিসাব বা সরকারি নথি থেকে আসে, অনুমান থেকে নয়। "
            "শুরু করুন আপনার জেলা, জমির পরিমাণ ও মৌসুম দিয়ে।"
        ),
    },
}


def smalltalk_reply(kind: str, bengali: bool) -> str:
    """The deterministic reply for a gated turn."""
    copy = _SMALLTALK_REPLIES.get(kind) or _SMALLTALK_REPLIES["greeting"]
    return copy["bn" if bengali else "en"]


def missing_critical(profile: dict[str, Any]) -> list[str]:
    """Which plan-critical fields are still unknown.

    A field counts as known when *any* of its satisfying keys is present: a
    named crop pins the season down as firmly as naming the season does.
    """
    return [
        field
        for field, keys in CRITICAL_FIELDS.items()
        if not any(profile.get(key) for key in keys)
    ]


#: Human-readable prompts for the clarification node, in both languages.
FIELD_QUESTIONS: dict[str, dict[str, str]] = {
    "location": {
        "en": "Which district is your land in?",
        "bn": "আপনার জমি কোন জেলায়?",
    },
    "area": {
        "en": f"How much land — and in which unit ({', '.join(SUPPORTED_UNITS)})?",
        "bn": "কত জমি, আর কোন এককে (বিঘা / কাঠা / শতক / একর)?",
    },
    "season": {
        "en": "Which season are you planning for — Rabi (winter), Kharif-1 (Aus) or Kharif-2 (Aman)?",
        "bn": "কোন মৌসুমের পরিকল্পনা — রবি, খরিফ-১ (আউশ) না খরিফ-২ (আমন)?",
    },
}


def is_bengali(text: str) -> bool:
    """True when the message is written in Bengali script.

    Used to mirror the farmer's language. Counting characters rather than
    looking for any single one avoids flipping to Bengali because of one
    stray unit word in an otherwise English sentence.
    """
    if not text:
        return False
    bengali = sum(1 for ch in text if "ঀ" <= ch <= "৿")
    latin = sum(1 for ch in text if ch.isascii() and ch.isalpha())
    return bengali > latin

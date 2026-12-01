"""Deterministic fertilizer requirement engine.

CAPSTONE INVARIANT #1 — ZERO LLM ARITHMETIC.
This closes the loop the project exists to close: an official per-acre dose,
scaled to the farmer's plot in their own land unit, with the working shown.

**Why the dose is read from the file and not from vector search.** Retrieval is
the right tool for narrative guidance, where a near-miss is still useful. It is
the wrong tool for a dose: a query for "boro rice urea" can legitimately return
the Aman section, and a farmer applying Aman's 75 kg/acre to Boro under-fertilises
by a third. So the dose comes from an exact section lookup in
``data/kb/fertilizer_guide.md`` — the same published document the agent cites —
and the vector store is left to do what it is good at.

Every number returned here was multiplied in Python. The language model's only
job is to read it aloud.
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

from ..config import KB_DIR
from . import landarea

#: The published source these doses come from, cited with every result.
SOURCE_FILE = "fertilizer_guide.md"
SOURCE_CITATION = (
    "BARC Fertilizer Recommendation Guide, via fertilizer_guide.md "
    "(Bangladesh Agricultural Research Council, barc.gov.bd)"
)

#: Section heading -> crop key, matching crops.json.
_SECTION_TO_CROP = {
    "boro rice": "boro_rice",
    "aman rice": "aman_rice",
    "wheat": "wheat",
    "maize": "maize",
    "potato": "potato",
    "mustard": "mustard",
    "lentil": "lentil",
    "onion": "onion",
    "jute": "jute",
    "tomato": "tomato",
}

#: "Per acre: Urea 110 kg, TSP 40 kg, Zinc sulphate 4 kg."
_PER_ACRE_LINE = re.compile(r"per\s+acre\s*:\s*(?P<body>[^\n]+)", re.IGNORECASE)
#: One "Urea 110 kg" item inside that line.
_PRODUCT = re.compile(
    r"(?P<name>[A-Za-z][A-Za-z\s()./-]*?)\s*(?P<qty>\d+(?:\.\d+)?)\s*(?P<unit>kg|g)\b",
    re.IGNORECASE,
)

#: Common spellings a farmer or the agent may use for one product.
#:
#: Matched on whole words, never as substrings, and no single-letter entries:
#: an "n" alias for urea would match "Zinc sulphate" and "magnesium" alike,
#: which is how a request for urea quietly returns the wrong product.
_PRODUCT_ALIASES = {
    "urea": ("urea", "\u0987\u0989\u09b0\u09bf\u09df\u09be", "nitrogen"),
    "tsp": ("tsp", "triple super phosphate", "\u099f\u09bf\u098f\u09b8\u09aa\u09bf", "phosphate"),
    "mop": ("mop", "muriate of potash", "\u098f\u09ae\u0993\u09aa\u09bf", "potash", "potassium"),
    "dap": ("dap",),
    "gypsum": ("gypsum", "\u099c\u09bf\u09aa\u09b8\u09be\u09ae", "sulphur", "sulfur"),
    "zinc sulphate": ("zinc", "zinc sulphate", "zinc sulfate", "\u099c\u09bf\u0982\u0995"),
    "boron": ("boron", "boric", "\u09ac\u09cb\u09b0\u09a8"),
}


def _alias_matches(alias: str, text: str) -> bool:
    """Whole-word (or whole-phrase) match, so aliases cannot bleed."""
    return re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", text) is not None


class FertilizerError(ValueError):
    """Raised when a dose cannot be established, rather than estimated."""


@lru_cache(maxsize=1)
def _sections() -> dict[str, dict[str, Any]]:
    """Parse ``fertilizer_guide.md`` into one record per crop.

    Cached: the file is a shipped asset that does not change at runtime, and
    the parse runs on every dose question.
    """
    path = KB_DIR / SOURCE_FILE
    if not path.is_file():
        return {}

    parsed: dict[str, dict[str, Any]] = {}
    blocks = path.read_text(errors="ignore").split("\n## ")
    for index, block in enumerate(blocks):
        if index == 0:
            continue  # the document preamble, not a crop section
        lines = block.split("\n")
        heading = lines[0].strip()
        body = "\n".join(lines[1:]).strip()

        key = None
        lowered = heading.lower()
        for name, crop_key in _SECTION_TO_CROP.items():
            if lowered.startswith(name):
                key = crop_key
                break
        if key is None:
            continue

        match = _PER_ACRE_LINE.search(body)
        if not match:
            continue

        products = []
        for product in _PRODUCT.finditer(match.group("body")):
            name = " ".join(product.group("name").split()).strip(" ,.;")
            if not name:
                continue
            quantity = float(product.group("qty"))
            if product.group("unit").lower() == "g":
                quantity /= 1000.0
            products.append({"product": name, "kg_per_acre": round(quantity, 3)})

        if not products:
            continue

        # Everything after the dose line is the application schedule.
        guidance = body[match.end() :].strip()
        parsed[key] = {
            "heading": heading,
            "products": products,
            "application_guidance": guidance,
        }
    return parsed


def supported_crops() -> list[str]:
    return sorted(_sections())


def compute_fertilizer_requirement(
    crop: str,
    area_amount: float,
    area_unit: str = "acre",
    district: str | None = None,
    product: str | None = None,
) -> dict[str, Any]:
    """Scale the official per-acre dose to this farmer's plot.

    ``area_unit`` is whatever the farmer actually said — bigha, katha, decimal,
    acre or hectare — and the district selects the local bigha size, because
    2 bigha is 0.66 acre in Bogura and 1.0 acre in Rajshahi.
    """
    key = (crop or "").strip().lower().replace(" ", "_")
    sections = _sections()
    if key not in sections:
        return {
            "error": (
                f"No published fertilizer dose for '{crop}' in {SOURCE_FILE}. "
                f"Available: {', '.join(supported_crops())}. Do not estimate one."
            )
        }

    try:
        hectares = landarea.normalize_to_hectares(area_amount, area_unit, district=district)
        acres = landarea.convert_hectares_to_unit(hectares, "acre", district=district)
    except landarea.LandAreaError as exc:
        return {"error": str(exc)}
    if acres <= 0:
        return {"error": "Plot area must be greater than zero."}

    section = sections[key]
    wanted = _resolve_product(product) if product else None
    if product and wanted is None:
        return {
            "error": (
                f"'{product}' is not a fertilizer this engine knows. "
                f"{section['heading']} lists: "
                f"{', '.join(p['product'] for p in section['products'])}."
            )
        }

    rows = []
    for entry in section["products"]:
        canonical = _canonical_product(entry["product"])
        if wanted and canonical != wanted:
            continue
        total = round(entry["kg_per_acre"] * acres, 2)
        rows.append(
            {
                "product": entry["product"],
                "kg_per_acre": entry["kg_per_acre"],
                "total_kg": total,
                "working": f"{entry['kg_per_acre']:g} kg/acre × {acres:g} acre = {total:g} kg",
                # 50 kg is the standard bag; farmers buy in bags, not kilograms.
                "bags_50kg": round(total / 50, 2),
            }
        )

    if not rows:
        return {
            "error": (
                f"'{product}' is not in the published dose for {section['heading']}. "
                f"That section lists: "
                f"{', '.join(p['product'] for p in section['products'])}."
            )
        }

    return {
        "crop": section["heading"],
        "crop_key": key,
        "plot": {
            "stated_as": f"{area_amount:g} {landarea.canonical_unit(area_unit)}",
            "area_acres": acres,
            "area_hectares": hectares,
            "district_bigha_basis": landarea.decimals_per_bigha(district),
        },
        "requirements": rows,
        "total_kg_all_products": round(sum(r["total_kg"] for r in rows), 2),
        "application_guidance": section["application_guidance"],
        "source": SOURCE_CITATION,
        "computed_by": "deterministic fertilizer engine (no LLM arithmetic)",
    }


def _canonical_product(name: str) -> str:
    """Map a published product name onto a canonical key."""
    lowered = (name or "").lower()
    # Longest alias first, so "zinc sulphate" is not shadowed by "zinc".
    for canonical, aliases in _PRODUCT_ALIASES.items():
        for alias in sorted(aliases, key=len, reverse=True):
            if _alias_matches(alias, lowered):
                return canonical
    return lowered


def _resolve_product(product: str) -> str | None:
    """Map what the farmer asked for onto a canonical key.

    Returns None for a product this engine does not know, so the caller can
    say so rather than quietly returning a different fertilizer.
    """
    lowered = (product or "").strip().lower()
    if not lowered:
        return None
    for canonical, aliases in _PRODUCT_ALIASES.items():
        for alias in sorted(aliases, key=len, reverse=True):
            if _alias_matches(alias, lowered):
                return canonical
    return None


#: Words that signal the farmer is asking about fertilizer, in all three of the
#: scripts they write in. Used by the Agent Graph to decide whether to run its
#: fertilizer node.
_DOSE_SIGNALS = (
    "urea", "fertilizer", "fertiliser", "tsp", "mop", "potash", "dap",
    "gypsum", "zinc", "boron", "dose", "dosage", "how much",
    "সার", "ইউরিয়া", "কত সার", "মাত্রা",
    "sar", "shar", "koto sar",
)


def mentions_fertilizer(text: str) -> bool:
    lowered = (text or "").lower()
    return any(signal in lowered for signal in _DOSE_SIGNALS)

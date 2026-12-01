"""Crop disease and pest diagnosis from a farmer's photo (Gemini vision).

A farmer photographs an affected leaf; Gemini describes what is visibly wrong
with it. The result is deliberately framed as a *visual assessment*, never a
diagnosis: the agent is instructed to ground the treatment and dosage against
the pest knowledge base on the follow-up turn, because an image model has no
business naming a chemical dose.
"""

from __future__ import annotations

from typing import Any

from ..agent import gemini

_INSTRUCTION = """You are a plant pathologist working with Bangladeshi smallholder crops. Study the farmer's photo and reply in at most six short lines:

1. Crop and plant part visible (say "unclear" if you cannot tell).
2. Most likely disease or pest — give the English name and the common Bengali name.
3. Your confidence: low / medium / high. Be honest. If the photo is blurry, too dark, cropped, or is not a plant at all, say exactly that and ask for a clearer photo instead of guessing.
4. The symptoms you can actually SEE in THIS photo — the spot colour, shape, pattern, distribution. Never describe a symptom that is not visible in the image.
5. One immediate action the farmer can take today.
6. One line of prevention for next season.

Do NOT state a chemical dose, concentration, or price — those are looked up from the official knowledge base, not from a photograph. You may name an active ingredient class only when the visible evidence clearly warrants it.

Reply in the farmer's language: Bengali if their note is Bengali, otherwise English.

End with exactly one line:
"⚠️ এটি ছবি দেখে AI-এর প্রাথমিক ধারণা, ল্যাব পরীক্ষা নয় — নিশ্চিত হতে স্থানীয় কৃষি অফিস/DAE-তে দেখান।"
(or its English equivalent if you answered in English).

Never claim a certainty you do not have."""

_DEFAULT_NOTE = "আমার ফসলের পাতা/গাছ দেখে রোগ বা পোকা শনাক্ত করুন।"


def diagnose_leaf(image_data_url: str, note: str = "") -> dict[str, Any]:
    """Assess a crop photo. ``image_data_url`` is a base64 ``data:`` URI."""
    result = gemini.diagnose_image(
        image_data_url=image_data_url,
        question=note or _DEFAULT_NOTE,
        instruction=_INSTRUCTION,
    )
    if "error" in result:
        return {
            "error": result["error"],
            "advice_for_agent": (
                "Tell the farmer the photo could not be analysed and ask them to "
                "describe the symptoms in words instead. Do not invent a diagnosis."
            ),
        }
    result["source"] = "AI visual assessment (Gemini vision) — not a laboratory test"
    result["grounding_required"] = (
        "Look up treatment and dose with search_knowledge_base / assess_pest_risk "
        "before telling the farmer what to apply."
    )
    return result

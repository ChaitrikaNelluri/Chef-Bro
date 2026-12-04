"""Food-image analysis.

The model is asked for strict JSON and told explicitly what it cannot know. Confidence is
clamped and every uncertainty is surfaced, because a photo cannot reveal quantities, hidden
ingredients, spices or allergens.
"""

from __future__ import annotations

import logging

from app.ai.provider import ChatProvider, Message, build_vision_provider

logger = logging.getLogger("chefbro.vision")

VISION_SYSTEM = (
    "You are a careful culinary vision assistant. Identify only what is clearly visible. "
    "Return JSON only. Never guess quantities, hidden ingredients, spices, oils or allergens."
)

VISION_PROMPT = """Analyse this food photograph. Return JSON with this exact shape:
{
  "dish": "name of the prepared dish if it is a cooked dish, else null",
  "ingredients": [{"name": "lowercase ingredient", "confidence": 0.0-1.0, "note": "why"}],
  "uncertainties": ["short statements about what cannot be determined"]
}

Rules:
- Include only items you can see; maximum 12.
- Use confidence below 0.6 when the item is partially hidden or ambiguous.
- If it is a cooked dish, list visible components (not every ingredient in the recipe).
- Never include nutrition values.
- Always add these uncertainties when relevant: quantities unknown, hidden ingredients unknown,
  possible allergens cannot be verified."""


def _clamp(value) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.5
    return max(0.0, min(1.0, round(number, 2)))


def normalise_analysis(payload: dict) -> dict:
    raw_items = payload.get("ingredients") or []
    items: list[dict] = []
    seen: set[str] = set()
    for item in raw_items[:12]:
        if isinstance(item, str):
            name, confidence, note = item, 0.6, None
        elif isinstance(item, dict):
            name = str(item.get("name") or "").strip().lower()
            confidence = _clamp(item.get("confidence", 0.6))
            note = item.get("note")
        else:
            continue
        if not name or name in seen:
            continue
        seen.add(name)
        items.append(
            {
                "name": name[:80],
                "confidence": confidence,
                "note": (str(note)[:200] if note else None),
            }
        )

    uncertainties = [str(item)[:200] for item in (payload.get("uncertainties") or [])][:6]
    if not any("quantit" in text.lower() for text in uncertainties):
        uncertainties.append("Exact quantities cannot be determined from a photo.")
    if not any("allergen" in text.lower() for text in uncertainties):
        uncertainties.append("Allergens and hidden ingredients cannot be verified from a photo.")

    dish = payload.get("dish")
    return {
        "dish": str(dish)[:120] if dish else None,
        "candidates": items,
        "uncertainties": uncertainties,
    }


async def analyze_image(data_uri: str, *, provider: ChatProvider | None = None) -> dict:
    provider = provider or build_vision_provider()
    payload = await provider.complete_json(
        [
            Message(role="system", content=VISION_SYSTEM),
            Message(role="user", content=VISION_PROMPT, images=[data_uri]),
        ]
    )
    analysis = normalise_analysis(payload)
    analysis["model"] = getattr(provider, "model", "unknown")
    return analysis

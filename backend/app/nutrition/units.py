"""Unit handling for ingredient quantities.

Volume units are converted with a density of 1 g/ml, which is only exact for water. Callers
must treat the result as approximate for oils, syrups and powders — `APPROXIMATE_UNITS` is
exposed so the calculator can flag those numbers.
"""

from __future__ import annotations

from dataclasses import dataclass

# grams per one unit for mass units
MASS_UNITS: dict[str, float] = {
    "g": 1.0,
    "gram": 1.0,
    "grams": 1.0,
    "kg": 1000.0,
    "mg": 0.001,
    "oz": 28.3495,
    "lb": 453.592,
}

# millilitres per one unit
VOLUME_UNITS: dict[str, float] = {
    "ml": 1.0,
    "millilitre": 1.0,
    "l": 1000.0,
    "litre": 1000.0,
    "tsp": 5.0,
    "teaspoon": 5.0,
    "tbsp": 15.0,
    "tablespoon": 15.0,
    "cup": 240.0,
    "cups": 240.0,
}

COUNT_UNITS = {"piece", "pieces", "pc", "clove", "cloves", "slice", "slices", "unit", "units"}

APPROXIMATE_UNITS = set(VOLUME_UNITS) | COUNT_UNITS

ALIASES: dict[str, str] = {
    "grams": "g",
    "gram": "g",
    "gms": "g",
    "kgs": "kg",
    "millilitres": "ml",
    "milliliters": "ml",
    "mililiter": "ml",
    "teaspoons": "tsp",
    "tsps": "tsp",
    "tablespoons": "tbsp",
    "tbsps": "tbsp",
    "cups": "cup",
    "pieces": "piece",
    "pcs": "piece",
    "cloves": "clove",
    "slices": "slice",
    "units": "unit",
    "litres": "l",
    "liters": "l",
    "liter": "l",
}


def normalise_unit(unit: str | None) -> str:
    if not unit:
        return "g"
    key = unit.strip().lower().rstrip(".")
    return ALIASES.get(key, key)


def normalise_name(name: str) -> str:
    return " ".join(name.strip().lower().split())


@dataclass(frozen=True)
class GramConversion:
    grams: float
    approximate: bool
    unit: str


def to_grams(
    quantity: float,
    unit: str | None,
    *,
    grams_per_unit: dict | None = None,
    fallback_grams_per_piece: float = 100.0,
) -> GramConversion:
    """Convert a quantity to grams using food-specific weights when available."""
    norm = normalise_unit(unit)
    per_unit = {normalise_unit(k): float(v) for k, v in (grams_per_unit or {}).items()}
    if per_unit and norm in per_unit:
        # An explicit weight from the food table is a measured value; volume units still assume
        # a density of 1 g/ml, so those stay flagged as approximate.
        return GramConversion(
            round(quantity * per_unit[norm], 2), norm in VOLUME_UNITS, norm
        )
    if norm in MASS_UNITS:
        return GramConversion(round(quantity * MASS_UNITS[norm], 2), False, norm)
    if norm in VOLUME_UNITS:
        return GramConversion(round(quantity * VOLUME_UNITS[norm], 2), True, norm)
    if norm in COUNT_UNITS:
        weight = per_unit.get("piece", fallback_grams_per_piece)
        return GramConversion(round(quantity * weight, 2), True, norm)
    # Unknown unit: treat as grams but be explicit that it is approximate.
    return GramConversion(round(quantity, 2), True, norm)


def humanise(grams: float) -> str:
    if grams >= 1000:
        return f"{grams / 1000:.1f} kg"
    return f"{grams:.0f} g"

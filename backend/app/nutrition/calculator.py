"""Deterministic nutrition calculation.

Rule: a number is only ever produced by multiplying a stored per-100 g composition value by a
gram weight. There is no model involvement and no macro-to-calorie derivation, so every output
is reproducible and auditable. When composition data is missing the result says so via
`coverage`, `missing` and `approximate` instead of guessing.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.catalog import Food, Recipe, RecipeIngredient
from app.nutrition.units import normalise_name, to_grams

NUTRIENT_UNITS: dict[str, str] = {
    "calories": "kcal",
    "protein_g": "g",
    "carbs_g": "g",
    "fat_g": "g",
    "fiber_g": "g",
    "sugar_g": "g",
    "sodium_mg": "mg",
    "potassium_mg": "mg",
    "calcium_mg": "mg",
    "iron_mg": "mg",
    "vitamin_c_mg": "mg",
}

DEFAULT_NUTRIENTS = ("calories", "protein_g", "carbs_g", "fat_g", "fiber_g", "sugar_g", "sodium_mg")


@dataclass
class NutritionOutcome:
    totals: dict[str, float]
    per_serving: dict[str, float]
    units: dict[str, str]
    coverage: float
    missing: list[str]
    approximate: bool
    servings: int
    total_grams: float
    ingredient_details: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "totals": self.totals,
            "per_serving": self.per_serving,
            "units": self.units,
            "coverage": self.coverage,
            "missing": self.missing,
            "approximate": self.approximate,
            "servings": self.servings,
            "total_grams": self.total_grams,
        }


def _round(value: float) -> float:
    return round(value, 2)


def compute_from_foods(
    components: Sequence[tuple[str, float, Food | None, bool]],
    *,
    servings: int = 1,
    extra_nutrients: Iterable[str] = (),
) -> NutritionOutcome:
    """components: (display name, grams, matched food or None, approximate weight)."""
    nutrients = list(DEFAULT_NUTRIENTS) + [n for n in extra_nutrients if n not in DEFAULT_NUTRIENTS]
    totals: dict[str, float] = defaultdict(float)
    total_grams = 0.0
    covered_grams = 0.0
    missing: list[str] = []
    approximate = False
    details: list[dict] = []

    for name, grams, food, approx_weight in components:
        total_grams += grams
        approximate = approximate or approx_weight
        if food is None or not food.nutrients:
            missing.append(name)
            details.append({"name": name, "grams": round(grams, 2), "matched": None, "coverage": 0})
            continue
        edible_factor = max(0.0, min(1.0, float(food.edible_portion or 1.0)))
        edible_grams = grams * edible_factor
        if edible_grams <= 0:
            missing.append(name)
            continue
        covered_grams += edible_grams
        for row in food.nutrients:
            if row.nutrient in nutrients:
                totals[row.nutrient] += float(row.amount_per_100g) * edible_grams / 100.0
        details.append(
            {
                "name": name,
                "grams": round(grams, 2),
                "matched": food.name,
                "coverage": 1,
            }
        )

    coverage = round(covered_grams / total_grams, 3) if total_grams > 0 else 0.0
    safe_servings = max(1, servings)
    ordered_totals = {n: _round(totals[n]) for n in nutrients}
    per_serving = {n: _round(totals[n] / safe_servings) for n in nutrients}
    return NutritionOutcome(
        totals=ordered_totals,
        per_serving=per_serving,
        units={n: NUTRIENT_UNITS.get(n, "") for n in nutrients},
        coverage=coverage,
        missing=missing,
        approximate=approximate or coverage < 1.0,
        servings=safe_servings,
        total_grams=round(total_grams, 2),
        ingredient_details=details,
    )


def food_is_approximate_weight(approximate: bool) -> bool:
    return approximate


async def load_food_index(session: AsyncSession, names: Iterable[str]) -> dict[str, Food]:
    """Map normalised name/alias -> Food for the requested names."""
    wanted = {normalise_name(n) for n in names if n}
    if not wanted:
        return {}
    foods = (
        (await session.execute(select(Food).options(selectinload(Food.nutrients)))).scalars().all()
    )
    index: dict[str, Food] = {}
    for food in foods:
        index[normalise_name(food.name)] = food
        for alias in food.aliases or []:
            index.setdefault(normalise_name(str(alias)), food)
    return {name: index[name] for name in wanted if name in index}


def find_food(index: dict[str, Food], name: str) -> Food | None:
    """Exact match, then word-level containment ("roma tomato" -> "tomato")."""
    key = normalise_name(name)
    if key in index:
        return index[key]
    words = [w for w in key.replace(",", " ").split() if len(w) > 2]
    for word in words:
        if word in index:
            return index[word]
    return None


async def calculate_items(
    session: AsyncSession,
    items: Sequence[tuple[str, float | None, float | None, str | None]],
    *,
    servings: int = 1,
) -> NutritionOutcome:
    """items: (food name, grams, quantity, unit)."""
    index = await load_food_index(session, [item[0] for item in items])
    components: list[tuple[str, float, Food | None, bool]] = []
    for name, grams, quantity, unit in items:
        food = find_food(index, name)
        if grams is not None:
            components.append((name, float(grams), food, False))
            continue
        conversion = to_grams(
            float(quantity or 0),
            unit,
            grams_per_unit=food.grams_per_unit if food else None,
        )
        components.append((name, conversion.grams, food, conversion.approximate))
    return compute_from_foods(components, servings=servings)


async def calculate_recipe(session: AsyncSession, recipe: Recipe) -> NutritionOutcome:
    components: list[tuple[str, float, Food | None, bool]] = []
    index = await load_food_index(
        session, [ing.name for ing in recipe.ingredients]
    )
    for ingredient in recipe.ingredients:
        food = find_food(index, ingredient.name)
        if food is None and ingredient.food_id is not None:
            by_id = await session.execute(select(Food).where(Food.id == ingredient.food_id))
            food = by_id.scalar_one_or_none()
        grams = float(ingredient.grams or 0.0)
        approximate = False
        if grams <= 0:
            conversion = to_grams(
                float(ingredient.quantity),
                ingredient.unit,
                grams_per_unit=food.grams_per_unit if food else None,
            )
            grams = conversion.grams
            approximate = conversion.approximate
        components.append((ingredient.name, grams, food, approximate))
    return compute_from_foods(components, servings=recipe.servings or 1)


def ingredient_grams(ingredient: RecipeIngredient, food: Food | None) -> tuple[float, bool]:
    if ingredient.grams:
        return float(ingredient.grams), False
    conversion = to_grams(
        float(ingredient.quantity),
        ingredient.unit,
        grams_per_unit=food.grams_per_unit if food else None,
    )
    return conversion.grams, conversion.approximate


async def recipe_nutrition_map(
    session: AsyncSession, recipe_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, dict]:
    """Cached per-serving nutrition for list endpoints."""
    from app.models.catalog import RecipeNutrition

    if not recipe_ids:
        return {}
    rows = (
        (
            await session.execute(
                select(RecipeNutrition).where(RecipeNutrition.recipe_id.in_(list(recipe_ids)))
            )
        )
        .scalars()
        .all()
    )
    return {
        row.recipe_id: {"per_serving": row.per_serving, "coverage": row.coverage} for row in rows
    }

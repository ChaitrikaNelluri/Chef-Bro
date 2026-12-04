"""Nutrition endpoints' business logic.

Daily/weekly totals come from meal-plan items and meal logs, using the cached per-serving
nutrition of each recipe (recomputed when needed). No value here is model-generated.
"""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.catalog import Food, Recipe
from app.models.kitchen import MealLog
from app.models.user import User
from app.nutrition.calculator import NUTRIENT_UNITS, calculate_items
from app.repositories import kitchen as kitchen_repo
from app.repositories import recipes as recipes_repo
from app.schemas.nutrition import (
    DailyNutrition,
    FoodOut,
    FoodSearchResponse,
    MealNutrition,
    NutritionRequest,
    NutritionResult,
    WeeklyNutrition,
)
from app.services import recipes as recipes_service

# Generic adult reference values, used only when the user has not set targets.
# These are general wellness references, not personalised medical advice.
DEFAULT_REFERENCE_TARGETS: dict[str, float] = {
    "calories": 2000.0,
    "protein_g": 60.0,
    "carbs_g": 250.0,
    "fat_g": 70.0,
    "fiber_g": 28.0,
    "sugar_g": 50.0,
    "sodium_mg": 2000.0,
}

MEAL_ORDER = ["breakfast", "snack", "lunch", "snack", "dinner"]


async def calculate(session: AsyncSession, payload: NutritionRequest) -> NutritionResult:
    outcome = await calculate_items(
        session,
        [(item.food, item.grams, item.quantity, item.unit) for item in payload.items],
        servings=payload.servings,
    )
    return NutritionResult(**outcome.as_dict())


def _targets(user: User) -> dict[str, float]:
    configured = (user.preferences.nutrition_targets if user.preferences else {}) or {}
    targets = {
        key: float(value) for key, value in configured.items() if isinstance(value, int | float)
    }
    return targets or dict(DEFAULT_REFERENCE_TARGETS)


async def _recipe_per_serving(session: AsyncSession, recipe: Recipe) -> dict[str, float]:
    if recipe.nutrition and recipe.nutrition.per_serving:
        return dict(recipe.nutrition.per_serving)
    await recipes_service.recalculate_recipe_nutrition(session, recipe)
    refreshed = await recipes_repo.get(session, recipe.id)
    return dict(refreshed.nutrition.per_serving) if refreshed and refreshed.nutrition else {}


async def daily(session: AsyncSession, user: User, day: date) -> DailyNutrition:
    plans = await kitchen_repo.plans_in_range(session, user.id, day, day)
    meals: list[MealNutrition] = []
    totals: dict[str, float] = {}
    covered_grams = 0.0
    planned_grams = 0.0

    for plan in plans:
        for item in plan.items:
            if item.plan_date != day:
                continue
            recipe = await recipes_repo.get(session, item.recipe_id)
            if recipe is None:
                continue
            per_serving = await _recipe_per_serving(session, recipe)
            scaled = {key: round(value * item.servings, 2) for key, value in per_serving.items()}
            for key, value in scaled.items():
                totals[key] = round(totals.get(key, 0.0) + value, 2)
            planned_grams += 1
            if per_serving:
                covered_grams += 1
            meals.append(
                MealNutrition(
                    meal_type=item.meal_type,
                    recipe_id=recipe.id,
                    name=recipe.name,
                    servings=item.servings,
                    nutrients=scaled,
                )
            )

    logs = await kitchen_repo.logs_between(session, user.id, day, day)
    for log in logs:
        nutrients = {key: float(value) for key, value in (log.nutrients or {}).items()}
        for key, value in nutrients.items():
            totals[key] = round(totals.get(key, 0.0) + value, 2)
        meals.append(
            MealNutrition(
                meal_type=log.meal_type,
                recipe_id=log.recipe_id,
                name=log.name,
                servings=log.servings,
                nutrients=nutrients,
            )
        )

    targets = _targets(user)
    remaining = {
        key: round(max(0.0, target - totals.get(key, 0.0)), 2) for key, target in targets.items()
    }
    coverage = round(covered_grams / planned_grams, 3) if planned_grams else (1.0 if logs else 0.0)
    return DailyNutrition(
        date=day,
        totals={key: totals.get(key, 0.0) for key in NUTRIENT_UNITS},
        targets=targets,
        remaining=remaining,
        meals=meals,
        coverage=coverage,
    )


async def weekly(session: AsyncSession, user: User, start: date) -> WeeklyNutrition:
    days = [await daily(session, user, start + timedelta(days=offset)) for offset in range(7)]
    keys = set()
    for day in days:
        keys.update(day.totals)
    averages = {
        key: round(sum(day.totals.get(key, 0.0) for day in days) / 7, 2) for key in sorted(keys)
    }
    return WeeklyNutrition(start=start, days=days, averages=averages)


async def log_meal(
    session: AsyncSession,
    user: User,
    *,
    day: date,
    meal_type: str,
    name: str,
    servings: int,
    recipe_id=None,
    nutrients: dict | None = None,
) -> MealLog:
    if nutrients is None and recipe_id is not None:
        recipe = await recipes_repo.get(session, recipe_id)
        if recipe is not None:
            per_serving = await _recipe_per_serving(session, recipe)
            nutrients = {key: round(value * servings, 2) for key, value in per_serving.items()}
    log = MealLog(
        user_id=user.id,
        log_date=day,
        meal_type=meal_type,
        recipe_id=recipe_id,
        name=name[:160],
        servings=servings,
        nutrients=nutrients or {},
    )
    session.add(log)
    await session.commit()
    return log


async def search_foods(session: AsyncSession, query: str, limit: int = 20) -> FoodSearchResponse:
    stmt = select(Food).order_by(Food.name)
    if query:
        like = f"%{query.strip().lower()}%"
        stmt = stmt.where(or_(func.lower(Food.name).like(like), Food.category.like(like)))
    foods = (await session.execute(stmt.limit(limit))).scalars().all()
    items = []
    for food in foods:
        items.append(
            FoodOut(
                id=food.id,
                name=food.name,
                category=food.category,
                default_unit=food.default_unit,
                per_100g={row.nutrient: row.amount_per_100g for row in food.nutrients},
                units={key: NUTRIENT_UNITS.get(key, "") for key in NUTRIENT_UNITS},
                source=food.source,
            )
        )
    return FoodSearchResponse(items=items)

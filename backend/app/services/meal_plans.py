"""Meal planning.

Generation is a deterministic greedy pass over the ranked candidate list: for each slot pick the
best-scoring recipe that (a) passes safety filters, (b) has not been used in the plan, and (c) was
not used in the previous two days at the same meal type — the variety rule. Deterministic means
the same inputs produce the same plan, which matters for tests and demos.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.recommendations.engine import RecommendationContext, score_recipe
from app.core.errors import NotFoundError, ValidationAppError
from app.models.kitchen import MealPlan, MealPlanItem
from app.models.user import User
from app.repositories import kitchen as kitchen_repo
from app.repositories import recipes as recipes_repo
from app.schemas.kitchen import (
    MealPlanCreate,
    MealPlanItemIn,
    MealPlanItemOut,
    MealPlanItemUpdate,
    MealPlanOut,
    MealPlanUpdate,
)
from app.services import recipes as recipes_service
from app.services import serializers
from app.services import users as users_service

SLOT_DEFAULT_TIMES = {"breakfast": "08:00", "lunch": "13:00", "snack": "17:00", "dinner": "20:00"}


def _plan_out(
    plan: MealPlan, recipes_by_id: dict, nutrition_preview: dict | None = None
) -> MealPlanOut:
    items = []
    ordered = sorted(
        plan.items,
        key=lambda row: (row.plan_date, SLOT_DEFAULT_TIMES.get(row.meal_type, "00:00")),
    )
    for item in ordered:
        recipe = recipes_by_id.get(item.recipe_id)
        if recipe is None:
            continue
        items.append(
            MealPlanItemOut(
                id=item.id,
                plan_date=item.plan_date,
                meal_type=item.meal_type,
                servings=item.servings,
                is_completed=item.is_completed,
                recipe=serializers.recipe_summary(recipe),
            )
        )
    return MealPlanOut(
        id=plan.id,
        name=plan.name,
        start_date=plan.start_date,
        end_date=plan.end_date,
        status=plan.status,
        items=items,
        nutrition_preview=nutrition_preview or {},
    )


async def _load_recipes(session: AsyncSession, plan: MealPlan) -> dict:
    ids = {item.recipe_id for item in plan.items}
    rows = await recipes_repo.many_by_ids(session, list(ids))
    return {row.id: row for row in rows}


async def _nutrition_preview(session: AsyncSession, plan: MealPlan, recipes_by_id: dict) -> dict:
    days = max(1, (plan.end_date - plan.start_date).days + 1)
    totals: dict[str, float] = {}
    for item in plan.items:
        recipe = recipes_by_id.get(item.recipe_id)
        if recipe is None or recipe.nutrition is None:
            continue
        for key, value in (recipe.nutrition.per_serving or {}).items():
            totals[key] = round(totals.get(key, 0.0) + float(value) * item.servings, 2)
    return {key: round(value / days, 1) for key, value in totals.items()}


async def list_plans(
    session: AsyncSession, user: User, start: date | None = None, end: date | None = None
) -> list[MealPlanOut]:
    plans = await kitchen_repo.plans_in_range(session, user.id, start, end)
    result = []
    for plan in plans:
        recipes_by_id = await _load_recipes(session, plan)
        result.append(_plan_out(plan, recipes_by_id, await _nutrition_preview(session, plan, recipes_by_id)))
    return result


async def get_plan(session: AsyncSession, user: User, plan_id: uuid.UUID) -> MealPlanOut:
    plan = await kitchen_repo.plan(session, user.id, plan_id)
    if plan is None:
        raise NotFoundError("Meal plan not found")
    recipes_by_id = await _load_recipes(session, plan)
    return _plan_out(plan, recipes_by_id, await _nutrition_preview(session, plan, recipes_by_id))


async def create_plan(session: AsyncSession, user: User, payload: MealPlanCreate) -> MealPlanOut:
    end_date = payload.start_date + timedelta(days=payload.days - 1)
    existing = await kitchen_repo.plans_in_range(session, user.id, payload.start_date, end_date)
    if any(plan.start_date == payload.start_date and plan.end_date == end_date for plan in existing):
        raise ValidationAppError(
            "A plan already exists for this range. Open it instead of creating a duplicate."
        )

    plan = MealPlan(
        user_id=user.id,
        name=payload.name or f"Plan {payload.start_date.isoformat()}",
        start_date=payload.start_date,
        end_date=end_date,
        status="active",
    )
    session.add(plan)
    await session.flush()

    if payload.items:
        for entry in payload.items:
            if entry.plan_date < plan.start_date or entry.plan_date > plan.end_date:
                raise ValidationAppError("Plan items must fall inside the plan date range")
            recipe = await recipes_repo.get(session, entry.recipe_id)
            if recipe is None:
                raise NotFoundError("Recipe in plan not found")
            if not recipes_service.is_allowed(user, recipe):
                raise ValidationAppError(
                    f"{recipe.name} conflicts with your allergies or dietary pattern"
                )
            session.add(
                MealPlanItem(
                    plan_id=plan.id,
                    plan_date=entry.plan_date,
                    meal_type=entry.meal_type,
                    recipe_id=entry.recipe_id,
                    servings=entry.servings,
                )
            )
        await session.commit()
        return await get_plan(session, user, plan.id)

    await _generate_items(session, user, plan, payload.meal_types)
    await session.commit()
    return await get_plan(session, user, plan.id)


async def _generate_items(
    session: AsyncSession, user: User, plan: MealPlan, meal_types: list[str]
) -> None:
    candidates = [
        recipe
        for recipe in await recipes_repo.all_for_ranking(session)
        if recipes_service.is_allowed(user, recipe)
    ]
    if not candidates:
        raise ValidationAppError(
            "No recipes match your dietary pattern and allergies yet. Add a few recipes or relax "
            "your filters in preferences."
        )

    pantry = {item.name.lower() for item in await kitchen_repo.pantry_items(session, user.id)}
    prefs = user.preferences
    profile = user.profile
    used: set[uuid.UUID] = set()
    recent_by_slot: dict[str, list[uuid.UUID]] = {slot: [] for slot in meal_types}
    days = (plan.end_date - plan.start_date).days + 1

    for offset in range(days):
        current = plan.start_date + timedelta(days=offset)
        for slot in meal_types:
            context = RecommendationContext(
                available_ingredients=pantry,
                preferred_cuisines=list((prefs.preferred_cuisines if prefs else []) or []),
                dietary_pattern=(prefs.dietary_pattern if prefs else "omnivore"),
                meal_type=slot,
                max_minutes=(prefs.max_prep_minutes if prefs else None),
                budget_per_serving=(
                    (profile.daily_food_budget / 3)
                    if profile and profile.daily_food_budget
                    else None
                ),
                skill=(profile.cooking_experience if profile else "beginner") or "beginner",
            )
            scored = sorted(
                (
                    score_recipe(recipe, context)
                    for recipe in candidates
                    if slot in (recipe.meal_types or ["dinner"])
                ),
                key=lambda item: -item.score,
            )
            choice = None
            for entry in scored:
                recipe_id = entry.recipe.id
                if recipe_id in used:
                    continue
                if recipe_id in recent_by_slot[slot][-4:]:
                    continue
                choice = entry.recipe
                break
            if choice is None and scored:
                choice = scored[0].recipe
            if choice is None:
                continue
            used.add(choice.id)
            recent_by_slot[slot].append(choice.id)
            session.add(
                MealPlanItem(
                    plan_id=plan.id,
                    plan_date=current,
                    meal_type=slot,
                    recipe_id=choice.id,
                    servings=max(1, int((profile.household_size if profile else 1) or 1)),
                )
            )
    await session.flush()


async def update_plan(
    session: AsyncSession, user: User, plan_id: uuid.UUID, payload: MealPlanUpdate
) -> MealPlanOut:
    plan = await kitchen_repo.plan(session, user.id, plan_id)
    if plan is None:
        raise NotFoundError("Meal plan not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(plan, field, value)
    await session.commit()
    return await get_plan(session, user, plan_id)


async def delete_plan(session: AsyncSession, user: User, plan_id: uuid.UUID) -> None:
    plan = await kitchen_repo.plan(session, user.id, plan_id)
    if plan is None:
        raise NotFoundError("Meal plan not found")
    await session.delete(plan)
    await session.commit()


async def add_item(
    session: AsyncSession, user: User, plan_id: uuid.UUID, payload: MealPlanItemIn
) -> MealPlanOut:
    plan = await kitchen_repo.plan(session, user.id, plan_id)
    if plan is None:
        raise NotFoundError("Meal plan not found")
    if payload.plan_date < plan.start_date or payload.plan_date > plan.end_date:
        raise ValidationAppError("Item date must be inside the plan range")
    recipe = await recipes_repo.get(session, payload.recipe_id)
    if recipe is None:
        raise NotFoundError("Recipe not found")
    if not recipes_service.is_allowed(user, recipe):
        raise ValidationAppError(f"{recipe.name} conflicts with your allergies or dietary pattern")
    session.add(
        MealPlanItem(
            plan_id=plan.id,
            plan_date=payload.plan_date,
            meal_type=payload.meal_type,
            recipe_id=payload.recipe_id,
            servings=payload.servings,
        )
    )
    await session.commit()
    return await get_plan(session, user, plan_id)


async def update_item(
    session: AsyncSession,
    user: User,
    plan_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: MealPlanItemUpdate,
) -> MealPlanOut:
    item = await kitchen_repo.plan_item(session, user.id, plan_id, item_id)
    if item is None:
        raise NotFoundError("Meal plan item not found")
    data = payload.model_dump(exclude_unset=True)
    if "recipe_id" in data and data["recipe_id"] != item.recipe_id:
        recipe = await recipes_repo.get(session, data["recipe_id"])
        if recipe is None:
            raise NotFoundError("Recipe not found")
        if not recipes_service.is_allowed(user, recipe):
            raise ValidationAppError(
                f"{recipe.name} conflicts with your allergies or dietary pattern"
            )
    for field, value in data.items():
        setattr(item, field, value)
    await session.commit()
    return await get_plan(session, user, plan_id)


async def delete_item(
    session: AsyncSession, user: User, plan_id: uuid.UUID, item_id: uuid.UUID
) -> MealPlanOut:
    item = await kitchen_repo.plan_item(session, user.id, plan_id, item_id)
    if item is None:
        raise NotFoundError("Meal plan item not found")
    await session.delete(item)
    await session.commit()
    return await get_plan(session, user, plan_id)


async def current_plan(session: AsyncSession, user: User) -> MealPlanOut | None:
    today = users_service.today_for(user)
    plans = await kitchen_repo.plans_in_range(session, user.id, today, today)
    if not plans:
        return None
    plan = plans[0]
    recipes_by_id = await _load_recipes(session, plan)
    return _plan_out(plan, recipes_by_id, await _nutrition_preview(session, plan, recipes_by_id))

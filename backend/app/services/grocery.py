"""Grocery lists.

Generation aggregates what a meal plan needs, subtracts what the pantry already holds, and keeps
only the shortfall. Quantities are compared in grams (units differ between recipes and pantry),
then converted back into the recipe's unit for display.

Cost estimates are only produced when pricing data exists. This project has no price source
configured, so items carry `estimated_cost: None` and the list total is 0 — the UI must say
"pricing unavailable" rather than show an invented number.
"""

from __future__ import annotations

import uuid
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.models.catalog import Food
from app.models.kitchen import GroceryList, PantryItem
from app.models.user import User
from app.nutrition.units import normalise_name, to_grams
from app.repositories import kitchen as kitchen_repo
from app.schemas.kitchen import (
    GroceryItemIn,
    GroceryItemUpdate,
    GroceryListCreate,
    GroceryListOut,
    GroceryListSummary,
    GroceryListUpdate,
)
from app.services import recipes as recipes_service
from app.services import serializers


async def list_lists(session: AsyncSession, user: User) -> list[GroceryListSummary]:
    rows = await kitchen_repo.grocery_lists(session, user.id)
    return [
        GroceryListSummary(
            id=row.id,
            name=row.name,
            status=row.status,
            item_count=len(row.items),
            purchased_count=sum(1 for item in row.items if item.is_purchased),
        )
        for row in rows
    ]


async def get_list(session: AsyncSession, user: User, list_id: uuid.UUID) -> GroceryListOut:
    row = await kitchen_repo.grocery_list(session, user.id, list_id)
    if row is None:
        raise NotFoundError("Grocery list not found")
    return serializers.grocery_out(row)


async def _pantry_by_name(session: AsyncSession, user: User) -> dict[str, list[PantryItem]]:
    rows = await kitchen_repo.pantry_items(session, user.id)
    index: dict[str, list[PantryItem]] = defaultdict(list)
    for item in rows:
        index[normalise_name(item.name)].append(item)
    return index


async def _food_index(session: AsyncSession) -> dict[str, Food]:
    foods = (await session.execute(select(Food))).scalars().all()
    return {normalise_name(food.name): food for food in foods}


async def create_list(
    session: AsyncSession, user: User, payload: GroceryListCreate
) -> GroceryListOut:
    row = GroceryList(
        user_id=user.id,
        name=(payload.name or "Grocery list")[:120],
        meal_plan_id=payload.meal_plan_id,
    )
    session.add(row)
    await session.flush()

    if payload.meal_plan_id:
        plan = await kitchen_repo.plan(session, user.id, payload.meal_plan_id)
        if plan is None:
            raise NotFoundError("Meal plan not found")
        await _fill_from_plan(session, user, row, plan)

    await session.commit()
    return await get_list(session, user, row.id)


async def _fill_from_plan(session: AsyncSession, user: User, row: GroceryList, plan) -> None:
    foods = await _food_index(session)
    pantry = await _pantry_by_name(session, user)

    required_grams: dict[str, float] = defaultdict(float)
    units: dict[str, str] = {}
    display_names: dict[str, str] = {}
    categories: dict[str, str] = {}
    grams_per_unit: dict[str, float] = {}

    for item in plan.items:
        recipe = await recipes_service.recipes_repo.get(session, item.recipe_id)
        if recipe is None:
            continue
        factor = (item.servings or 1) / max(1, recipe.servings or 1)
        for ingredient in recipe.ingredients:
            key = normalise_name(ingredient.name)
            if not key:
                continue
            food = foods.get(key)
            grams = float(ingredient.grams or 0) * factor
            if grams <= 0:
                grams = to_grams(
                    float(ingredient.quantity) * factor,
                    ingredient.unit,
                    grams_per_unit=food.grams_per_unit if food else None,
                ).grams
            required_grams[key] += grams
            units.setdefault(key, (ingredient.unit or "g").lower())
            display_names.setdefault(key, ingredient.name)
            categories.setdefault(key, food.category if food else "other")
            if food and key not in grams_per_unit:
                conversion = to_grams(1, ingredient.unit, grams_per_unit=food.grams_per_unit)
                grams_per_unit[key] = conversion.grams or 1.0

    for key, needed in required_grams.items():
        available = 0.0
        for pantry_item in pantry.get(key, []):
            food = foods.get(key)
            available += to_grams(
                float(pantry_item.quantity),
                pantry_item.unit,
                grams_per_unit=food.grams_per_unit if food else None,
            ).grams
        remaining = needed - available
        if remaining <= 0.01:
            continue
        unit = units[key]
        per_unit = grams_per_unit.get(key) or 1.0
        quantity = round(remaining / per_unit if per_unit else remaining, 2)
        await kitchen_repo.merge_grocery_item(
            session,
            row.id,
            name=display_names[key],
            unit=unit,
            quantity=quantity,
            category=categories[key],
            food_id=foods[key].id if key in foods else None,
        )


async def update_list(
    session: AsyncSession, user: User, list_id: uuid.UUID, payload: GroceryListUpdate
) -> GroceryListOut:
    row = await kitchen_repo.grocery_list(session, user.id, list_id)
    if row is None:
        raise NotFoundError("Grocery list not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    await session.commit()
    return await get_list(session, user, list_id)


async def delete_list(session: AsyncSession, user: User, list_id: uuid.UUID) -> None:
    row = await kitchen_repo.grocery_list(session, user.id, list_id)
    if row is None:
        raise NotFoundError("Grocery list not found")
    await session.delete(row)
    await session.commit()


async def add_item(
    session: AsyncSession, user: User, list_id: uuid.UUID, payload: GroceryItemIn
) -> GroceryListOut:
    row = await kitchen_repo.grocery_list(session, user.id, list_id)
    if row is None:
        raise NotFoundError("Grocery list not found")
    foods = await _food_index(session)
    food = foods.get(normalise_name(payload.name))
    await kitchen_repo.merge_grocery_item(
        session,
        row.id,
        name=payload.name.strip(),
        unit=payload.unit,
        quantity=payload.quantity,
        category=payload.category if payload.category != "other" else (food.category if food else "other"),
        food_id=food.id if food else None,
        estimated_cost=payload.estimated_cost,
    )
    await session.commit()
    return await get_list(session, user, list_id)


async def update_item(
    session: AsyncSession,
    user: User,
    list_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: GroceryItemUpdate,
) -> GroceryListOut:
    row = await kitchen_repo.grocery_list(session, user.id, list_id)
    if row is None:
        raise NotFoundError("Grocery list not found")
    item = await kitchen_repo.grocery_item(session, list_id, item_id)
    if item is None:
        raise NotFoundError("Grocery list item not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, field, value)
    await session.commit()
    return await get_list(session, user, list_id)


async def delete_item(
    session: AsyncSession, user: User, list_id: uuid.UUID, item_id: uuid.UUID
) -> GroceryListOut:
    item = await kitchen_repo.grocery_item(session, list_id, item_id)
    if item is None:
        raise NotFoundError("Grocery list item not found")
    await session.delete(item)
    await session.commit()
    return await get_list(session, user, list_id)

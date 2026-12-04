"""Pantry management.

Expiry dates are only ever what the user typed — nothing is inferred from a food type. Alerts
are derived from those dates and from the user's low-stock thresholds.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.models.catalog import Food
from app.models.kitchen import PantryItem
from app.models.user import User
from app.nutrition.units import normalise_name
from app.repositories import kitchen as kitchen_repo
from app.repositories import recipes as recipes_repo
from app.schemas.kitchen import (
    PantryAlerts,
    PantryItemIn,
    PantryItemOut,
    PantryItemUpdate,
    PantrySuggestion,
)
from app.services import recipes as recipes_service
from app.services import serializers

EXPIRING_WINDOW_DAYS = 3


async def _food_map(session: AsyncSession, names: set[str]) -> dict[str, Food]:
    if not names:
        return {}
    foods = (await session.execute(select(Food))).scalars().all()
    return {normalise_name(food.name): food for food in foods}


async def _out(session: AsyncSession, item: PantryItem) -> PantryItemOut:
    category = "other"
    if item.food_id:
        food = (await session.execute(select(Food).where(Food.id == item.food_id))).scalar_one_or_none()
        category = food.category if food else "other"
    return serializers.pantry_out(item, today=date.today(), category=category)


async def list_items(session: AsyncSession, user: User) -> list[PantryItemOut]:
    items = await kitchen_repo.pantry_items(session, user.id)
    return [await _out(session, item) for item in items]


async def add_item(session: AsyncSession, user: User, payload: PantryItemIn) -> PantryItemOut:
    food = None
    foods = await _food_map(session, {normalise_name(payload.name)})
    food = foods.get(normalise_name(payload.name))
    item = PantryItem(user_id=user.id, **{**payload.model_dump(), "name": payload.name.strip()})
    if food is not None:
        item.food_id = food.id
        if item.unit == "g" and payload.unit == "g":
            item.unit = food.default_unit or "g"
    session.add(item)
    await session.commit()
    await session.refresh(item)
    return await _out(session, item)


async def update_item(
    session: AsyncSession, user: User, item_id: uuid.UUID, payload: PantryItemUpdate
) -> PantryItemOut:
    item = await kitchen_repo.pantry_item(session, user.id, item_id)
    if item is None:
        raise NotFoundError("Pantry item not found")
    data = payload.model_dump(exclude_unset=True)
    consumed = data.pop("consumed", None)
    for field, value in data.items():
        setattr(item, field, value)
    if consumed is True:
        item.consumed_at = datetime.now(UTC)
    elif consumed is False:
        item.consumed_at = None
    await session.commit()
    await session.refresh(item)
    return await _out(session, item)


async def delete_item(session: AsyncSession, user: User, item_id: uuid.UUID) -> None:
    item = await kitchen_repo.pantry_item(session, user.id, item_id)
    if item is None:
        raise NotFoundError("Pantry item not found")
    await session.delete(item)
    await session.commit()


async def alerts(session: AsyncSession, user: User) -> PantryAlerts:
    today = date.today()
    items = await kitchen_repo.pantry_items(session, user.id)
    expired = [item for item in items if item.expiry_date and item.expiry_date < today]
    soon = [
        item
        for item in items
        if item.expiry_date
        and today <= item.expiry_date <= today + timedelta(days=EXPIRING_WINDOW_DAYS)
    ]
    low = [
        item
        for item in items
        if item.low_stock_threshold is not None and item.quantity <= item.low_stock_threshold
    ]
    return PantryAlerts(
        expiring_soon=[await _out(session, item) for item in soon],
        expired=[await _out(session, item) for item in expired],
        low_stock=[await _out(session, item) for item in low],
    )


async def suggestions(session: AsyncSession, user: User, limit: int = 10) -> list[PantrySuggestion]:
    pantry = [normalise_name(item.name) for item in await kitchen_repo.pantry_items(session, user.id)]
    if not pantry:
        return []
    available = set(pantry)
    results: list[PantrySuggestion] = []
    for recipe in await recipes_repo.all_for_ranking(session):
        if not recipes_service.is_allowed(user, recipe):
            continue
        required = [normalise_name(ing.name) for ing in recipe.ingredients if not ing.optional]
        if not required:
            continue
        matched = [name for name in required if name in available]
        missing = [name for name in required if name not in available]
        coverage = round(len(matched) / len(required), 3)
        if coverage < 0.5:
            continue
        results.append(
            PantrySuggestion(
                recipe=serializers.recipe_summary(recipe),
                coverage=coverage,
                matched_ingredients=matched,
                missing_ingredients=missing,
            )
        )
    results.sort(key=lambda item: (-item.coverage, item.recipe.total_minutes))
    return results[:limit]


async def pantry_quantities(session: AsyncSession, user: User) -> list[PantryItem]:
    return await kitchen_repo.pantry_items(session, user.id)


async def count(session: AsyncSession, user: User) -> int:
    return int(
        (
            await session.execute(
                select(func.count(PantryItem.id)).where(
                    PantryItem.user_id == user.id, PantryItem.consumed_at.is_(None)
                )
            )
        ).scalar_one()
    )

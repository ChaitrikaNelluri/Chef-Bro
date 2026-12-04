"""Pantry, meal plan, meal log and grocery queries."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.kitchen import (
    GroceryList,
    GroceryListItem,
    MealLog,
    MealPlan,
    MealPlanItem,
    PantryItem,
)


# --- pantry -----------------------------------------------------------------
async def pantry_items(
    session: AsyncSession, user_id: uuid.UUID, *, include_consumed: bool = False
) -> list[PantryItem]:
    stmt = select(PantryItem).where(PantryItem.user_id == user_id)
    if not include_consumed:
        stmt = stmt.where(PantryItem.consumed_at.is_(None))
    stmt = stmt.order_by(PantryItem.expiry_date.is_(None), PantryItem.expiry_date, PantryItem.name)
    return list((await session.execute(stmt)).scalars().all())


async def pantry_item(
    session: AsyncSession, user_id: uuid.UUID, item_id: uuid.UUID
) -> PantryItem | None:
    return (
        await session.execute(
            select(PantryItem).where(PantryItem.id == item_id, PantryItem.user_id == user_id)
        )
    ).scalar_one_or_none()


# --- meal plans -------------------------------------------------------------
def _plan_stmt():
    return select(MealPlan).options(selectinload(MealPlan.items))


async def plan(session: AsyncSession, user_id: uuid.UUID, plan_id: uuid.UUID) -> MealPlan | None:
    # populate_existing: the same session may already hold this plan with a stale items collection
    # after a mutation, and the caller is about to serialise it.
    stmt = (
        _plan_stmt()
        .where(MealPlan.id == plan_id, MealPlan.user_id == user_id)
        .execution_options(populate_existing=True)
    )
    return (await session.execute(stmt)).scalars().unique().one_or_none()


async def plans_in_range(
    session: AsyncSession, user_id: uuid.UUID, start: date | None, end: date | None
) -> list[MealPlan]:
    stmt = _plan_stmt().where(MealPlan.user_id == user_id)
    if start:
        stmt = stmt.where(MealPlan.end_date >= start)
    if end:
        stmt = stmt.where(MealPlan.start_date <= end)
    stmt = stmt.order_by(MealPlan.start_date.desc())
    return list((await session.execute(stmt)).scalars().unique().all())


async def plan_item(
    session: AsyncSession, user_id: uuid.UUID, plan_id: uuid.UUID, item_id: uuid.UUID
) -> MealPlanItem | None:
    return (
        await session.execute(
            select(MealPlanItem)
            .join(MealPlan, MealPlan.id == MealPlanItem.plan_id)
            .where(
                MealPlanItem.id == item_id,
                MealPlanItem.plan_id == plan_id,
                MealPlan.user_id == user_id,
            )
        )
    ).scalar_one_or_none()


# --- meal logs --------------------------------------------------------------
async def logs_between(
    session: AsyncSession, user_id: uuid.UUID, start: date, end: date
) -> list[MealLog]:
    return list(
        (
            await session.execute(
                select(MealLog)
                .where(MealLog.user_id == user_id, MealLog.log_date >= start, MealLog.log_date <= end)
                .order_by(MealLog.log_date)
            )
        )
        .scalars()
        .all()
    )


# --- grocery ----------------------------------------------------------------
def _grocery_stmt():
    return select(GroceryList).options(selectinload(GroceryList.items))


async def grocery_lists(session: AsyncSession, user_id: uuid.UUID) -> list[GroceryList]:
    return list(
        (
            await session.execute(
                _grocery_stmt()
                .where(GroceryList.user_id == user_id)
                .order_by(GroceryList.created_at.desc())
            )
        )
        .scalars()
        .unique()
        .all()
    )


async def grocery_list(
    session: AsyncSession, user_id: uuid.UUID, list_id: uuid.UUID
) -> GroceryList | None:
    stmt = (
        _grocery_stmt()
        .where(GroceryList.id == list_id, GroceryList.user_id == user_id)
        .execution_options(populate_existing=True)
    )
    return (await session.execute(stmt)).scalars().unique().one_or_none()


async def grocery_item(
    session: AsyncSession, list_id: uuid.UUID, item_id: uuid.UUID
) -> GroceryListItem | None:
    return (
        await session.execute(
            select(GroceryListItem).where(
                GroceryListItem.id == item_id, GroceryListItem.list_id == list_id
            )
        )
    ).scalar_one_or_none()


async def merge_grocery_item(
    session: AsyncSession,
    list_id: uuid.UUID,
    *,
    name: str,
    unit: str,
    quantity: float,
    category: str,
    food_id: uuid.UUID | None = None,
    estimated_cost: float | None = None,
) -> GroceryListItem:
    """Add or merge by (list, name, unit) so a plan cannot create duplicate lines."""
    existing = (
        await session.execute(
            select(GroceryListItem).where(
                GroceryListItem.list_id == list_id,
                func.lower(GroceryListItem.name) == name.lower(),
                GroceryListItem.unit == unit,
            )
        )
    ).scalar_one_or_none()
    if existing:
        existing.quantity = round(float(existing.quantity) + quantity, 2)
        if estimated_cost is not None:
            existing.estimated_cost = round(float(existing.estimated_cost or 0) + estimated_cost, 2)
        if existing.category == "other" and category != "other":
            existing.category = category
        await session.flush()
        return existing
    row = GroceryListItem(
        list_id=list_id,
        name=name,
        unit=unit,
        quantity=round(quantity, 2),
        category=category,
        food_id=food_id,
        estimated_cost=estimated_cost,
    )
    session.add(row)
    await session.flush()
    return row


async def plan_items_with_recipes(
    session: AsyncSession, plan: MealPlan
) -> list[MealPlanItem]:
    """MealPlanItem rows with their recipe + ingredients eagerly loaded (avoids N+1)."""
    ids: Sequence[uuid.UUID] = [item.id for item in plan.items]
    if not ids:
        return []
    rows = (
        await session.execute(
            select(MealPlanItem)
            .where(MealPlanItem.id.in_(list(ids)))
            .order_by(MealPlanItem.plan_date, MealPlanItem.meal_type)
        )
    ).scalars().all()
    return list(rows)

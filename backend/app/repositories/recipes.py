"""Recipe queries. Every read that exposes user state takes `user_id` explicitly."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.catalog import Recipe, RecipeNutrition, RecipeRating, SavedRecipe


def _base() -> Select:
    return select(Recipe).options(
        selectinload(Recipe.ingredients), selectinload(Recipe.nutrition)
    )


async def get(session: AsyncSession, recipe_id: uuid.UUID) -> Recipe | None:
    return (
        (await session.execute(_base().where(Recipe.id == recipe_id))).scalars().unique().one_or_none()
    )


async def get_by_slug(session: AsyncSession, slug: str) -> Recipe | None:
    return (
        (await session.execute(_base().where(Recipe.slug == slug))).scalars().unique().one_or_none()
    )


async def list_recipes(
    session: AsyncSession,
    *,
    q: str | None = None,
    cuisine: str | None = None,
    meal_type: str | None = None,
    difficulty: str | None = None,
    max_minutes: int | None = None,
    diet_tag: str | None = None,
    limit: int = 20,
    offset: int = 0,
    sort: str = "relevance",
) -> tuple[list[Recipe], int]:
    stmt = _base()
    count_stmt = select(func.count(Recipe.id))
    filters = []
    if q:
        like = f"%{q.strip().lower()}%"
        filters.append(
            or_(
                func.lower(Recipe.name).like(like),
                func.lower(Recipe.description).like(like),
                func.lower(Recipe.cuisine).like(like),
            )
        )
    if cuisine:
        filters.append(func.lower(Recipe.cuisine) == cuisine.lower())
    if difficulty:
        filters.append(Recipe.difficulty == difficulty)
    if max_minutes:
        filters.append((Recipe.prep_minutes + Recipe.cook_minutes) <= max_minutes)
    if filters:
        stmt = stmt.where(*filters)
        count_stmt = count_stmt.where(*filters)

    if sort == "rating":
        stmt = stmt.order_by(Recipe.rating_count.desc(), Recipe.name)
    elif sort == "quick":
        stmt = stmt.order_by((Recipe.prep_minutes + Recipe.cook_minutes).asc(), Recipe.name)
    elif sort == "newest":
        stmt = stmt.order_by(Recipe.created_at.desc())
    else:
        stmt = stmt.order_by(Recipe.rating_count.desc(), Recipe.name)

    rows = (await session.execute(stmt)).scalars().unique().all()
    # JSON array membership is not portable across JSON/JSONB, so only cheap filters run in SQL.
    # The curated catalogue is small; filtering in Python keeps one code path for both dialects.
    if meal_type:
        rows = [row for row in rows if meal_type in (row.meal_types or [])]
    if diet_tag:
        rows = [row for row in rows if diet_tag in (row.diet_tags or [])]
    total = len(rows)
    return list(rows[offset : offset + limit]), total


async def all_for_ranking(session: AsyncSession, limit: int = 500) -> list[Recipe]:
    rows = (
        (await session.execute(_base().order_by(Recipe.name).limit(limit))).scalars().unique().all()
    )
    return list(rows)


async def many_by_ids(session: AsyncSession, ids: Sequence[uuid.UUID]) -> list[Recipe]:
    if not ids:
        return []
    rows = (
        (await session.execute(_base().where(Recipe.id.in_(list(ids))))).scalars().unique().all()
    )
    return list(rows)


async def saved_ids(session: AsyncSession, user_id: uuid.UUID) -> set[uuid.UUID]:
    rows = (
        (await session.execute(select(SavedRecipe.recipe_id).where(SavedRecipe.user_id == user_id)))
        .scalars()
        .all()
    )
    return set(rows)


async def save(session: AsyncSession, user_id: uuid.UUID, recipe_id: uuid.UUID) -> SavedRecipe:
    existing = (
        await session.execute(
            select(SavedRecipe).where(
                SavedRecipe.user_id == user_id, SavedRecipe.recipe_id == recipe_id
            )
        )
    ).scalar_one_or_none()
    if existing:
        return existing
    row = SavedRecipe(user_id=user_id, recipe_id=recipe_id)
    session.add(row)
    await session.flush()
    return row


async def unsave(session: AsyncSession, user_id: uuid.UUID, recipe_id: uuid.UUID) -> bool:
    row = (
        await session.execute(
            select(SavedRecipe).where(
                SavedRecipe.user_id == user_id, SavedRecipe.recipe_id == recipe_id
            )
        )
    ).scalar_one_or_none()
    if not row:
        return False
    await session.delete(row)
    await session.flush()
    return True


async def saved_recipes(
    session: AsyncSession, user_id: uuid.UUID, limit: int = 50
) -> list[Recipe]:
    rows = (
        (
            await session.execute(
                _base()
                .join(SavedRecipe, SavedRecipe.recipe_id == Recipe.id)
                .where(SavedRecipe.user_id == user_id)
                .order_by(SavedRecipe.created_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .unique()
        .all()
    )
    return list(rows)


async def upsert_rating(
    session: AsyncSession, user_id: uuid.UUID, recipe_id: uuid.UUID, rating: int
) -> RecipeRating:
    row = (
        await session.execute(
            select(RecipeRating).where(
                RecipeRating.user_id == user_id, RecipeRating.recipe_id == recipe_id
            )
        )
    ).scalar_one_or_none()
    if row:
        row.rating = rating
    else:
        row = RecipeRating(user_id=user_id, recipe_id=recipe_id, rating=rating)
        session.add(row)
    await session.flush()
    await _recompute_rating_aggregate(session, recipe_id)
    return row


async def _recompute_rating_aggregate(session: AsyncSession, recipe_id: uuid.UUID) -> None:
    total, count = (
        await session.execute(
            select(func.coalesce(func.sum(RecipeRating.rating), 0), func.count(RecipeRating.id)).where(
                RecipeRating.recipe_id == recipe_id
            )
        )
    ).one()
    recipe = (await session.execute(select(Recipe).where(Recipe.id == recipe_id))).scalar_one()
    recipe.rating_sum = int(total or 0)
    recipe.rating_count = int(count or 0)
    await session.flush()


async def upsert_nutrition(
    session: AsyncSession, recipe_id: uuid.UUID, per_serving: dict, totals: dict, coverage: float,
    missing: list[str], computed_at,
) -> RecipeNutrition:
    row = (
        await session.execute(
            select(RecipeNutrition).where(RecipeNutrition.recipe_id == recipe_id)
        )
    ).scalar_one_or_none()
    if row is None:
        row = RecipeNutrition(recipe_id=recipe_id)
        session.add(row)
    row.per_serving = per_serving
    row.totals = totals
    row.coverage = coverage
    row.missing_ingredients = missing
    row.computed_at = computed_at
    await session.flush()
    return row

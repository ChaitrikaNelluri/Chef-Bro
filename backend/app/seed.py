"""Seed the database.

    python -m app.seed            # foods, recipes, knowledge base
    python -m app.seed --demo     # also a demo account with pantry + a week plan

Idempotent: foods upsert by name, recipes by slug, knowledge documents by content hash.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import re
from datetime import date, timedelta

from sqlalchemy import select

from app.ai.rag.ingest import ingest_directory
from app.core.config import settings
from app.core.db import SessionLocal
from app.core.logging import configure_logging
from app.core.security import hash_password
from app.models.catalog import Food, FoodNutrient, Recipe, RecipeIngredient
from app.models.kitchen import PantryItem
from app.nutrition.calculator import calculate_recipe
from app.nutrition.units import to_grams
from app.repositories import recipes as recipes_repo
from app.repositories import users as users_repo
from app.schemas.kitchen import MealPlanCreate
from app.services import meal_plans as meal_plan_service
from app.services import users as users_service

logger = logging.getLogger("chefbro.seed")

DEMO_EMAIL = "demo@chefbro.app"
DEMO_PASSWORD = "chefbro123"


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


async def seed_foods(session) -> int:
    payload = json.loads((settings.seed_dir / "nutrition" / "foods.json").read_text())
    added = 0
    for entry in payload["foods"]:
        existing = (
            await session.execute(select(Food).where(Food.name == entry["name"]))
        ).scalar_one_or_none()
        if existing is None:
            existing = Food(
                name=entry["name"],
                aliases=entry.get("aliases", []),
                category=entry.get("category", "other"),
                grams_per_unit=entry.get("units", {}),
                edible_portion=entry.get("edible", 1.0),
                default_unit="g",
                source=entry.get("source", "curated"),
            )
            session.add(existing)
            await session.flush()
            added += 1
        else:
            existing.aliases = entry.get("aliases", existing.aliases)
            existing.category = entry.get("category", existing.category)
            existing.grams_per_unit = entry.get("units", existing.grams_per_unit)
        for nutrient, amount in entry["nutrients"].items():
            row = (
                await session.execute(
                    select(FoodNutrient).where(
                        FoodNutrient.food_id == existing.id, FoodNutrient.nutrient == nutrient
                    )
                )
            ).scalar_one_or_none()
            unit = "kcal" if nutrient == "calories" else ("mg" if nutrient.endswith("_mg") else "g")
            if row is None:
                session.add(
                    FoodNutrient(
                        food_id=existing.id,
                        nutrient=nutrient,
                        amount_per_100g=float(amount),
                        unit=unit,
                        source=existing.source,
                    )
                )
            else:
                row.amount_per_100g = float(amount)
    await session.commit()
    return added


async def seed_recipes(session) -> int:
    payload = json.loads((settings.seed_dir / "recipes" / "seed_recipes.json").read_text())
    foods = {food.name: food for food in (await session.execute(select(Food))).scalars().all()}
    added = 0

    for entry in payload["recipes"]:
        slug = slugify(entry["name"])
        existing = (
            await session.execute(select(Recipe).where(Recipe.slug == slug))
        ).scalar_one_or_none()
        if existing is not None:
            continue
        recipe = Recipe(
            name=entry["name"],
            slug=slug,
            description=entry["description"],
            cuisine=entry["cuisine"],
            meal_types=entry["meal_types"],
            diet_tags=entry.get("diet_tags", []),
            prep_minutes=entry["prep_minutes"],
            cook_minutes=entry["cook_minutes"],
            difficulty=entry["difficulty"],
            servings=entry["servings"],
            steps=entry["steps"],
            storage_instructions=entry.get("storage", ""),
            allergens=entry.get("allergens", []),
            source="Chef Bro kitchen (original)",
            is_generated=False,
            estimated_cost_per_serving=entry.get("estimated_cost_per_serving"),
        )
        session.add(recipe)
        await session.flush()
        for position, ingredient in enumerate(entry["ingredients"]):
            food = foods.get(ingredient["name"])
            conversion = to_grams(
                float(ingredient["quantity"]),
                ingredient["unit"],
                grams_per_unit=food.grams_per_unit if food else None,
            )
            session.add(
                RecipeIngredient(
                    recipe_id=recipe.id,
                    food_id=food.id if food else None,
                    name=ingredient["name"],
                    quantity=float(ingredient["quantity"]),
                    unit=ingredient["unit"],
                    grams=conversion.grams,
                    optional=bool(ingredient.get("optional", False)),
                    position=position,
                )
            )
        added += 1
    await session.commit()

    for recipe in (await session.execute(select(Recipe))).scalars().all():
        if recipe.nutrition is None:
            outcome = await calculate_recipe(session, recipe)
            from datetime import UTC, datetime

            await recipes_repo.upsert_nutrition(
                session,
                recipe.id,
                per_serving=outcome.per_serving,
                totals=outcome.totals,
                coverage=outcome.coverage,
                missing=outcome.missing,
                computed_at=datetime.now(UTC),
            )
    await session.commit()
    return added


async def seed_demo(session) -> None:
    user = await users_repo.by_email(session, DEMO_EMAIL)
    if user is None:
        user = await users_repo.create_user(
            session,
            email=DEMO_EMAIL,
            password_hash=hash_password(DEMO_PASSWORD),
            display_name="Demo Cook",
        )
        await session.commit()
    await users_service.ensure_children(session, user)
    await session.commit()
    user = await users_repo.by_id(session, user.id)
    assert user is not None

    profile = user.profile
    profile.age = 26
    profile.cooking_experience = "beginner"
    profile.household_size = 2
    profile.daily_food_budget = 450
    profile.currency = "INR"
    profile.fitness_goal = "eat_healthier"
    profile.timezone = "Asia/Kolkata"
    profile.onboarding_completed = True

    prefs = user.preferences
    prefs.dietary_pattern = "vegetarian"
    prefs.preferred_cuisines = ["indian", "indo-chinese"]
    prefs.max_prep_minutes = 30
    prefs.nutrition_targets = {"calories": 2100, "protein_g": 70, "fiber_g": 30}

    session.add(
        PantryItem(
            user_id=user.id,
            name="rice",
            quantity=1.5,
            unit="kg",
            expiry_date=date.today() + timedelta(days=120),
        )
    )
    session.add(
        PantryItem(
            user_id=user.id,
            name="tomato",
            quantity=4,
            unit="piece",
            expiry_date=date.today() + timedelta(days=2),
            low_stock_threshold=2,
        )
    )
    session.add(
        PantryItem(
            user_id=user.id,
            name="egg",
            quantity=6,
            unit="piece",
            expiry_date=date.today() + timedelta(days=9),
            low_stock_threshold=3,
        )
    )
    await session.commit()

    existing = await meal_plan_service.list_plans(
        session, user, date.today(), date.today() + timedelta(days=7)
    )
    if not existing:
        await meal_plan_service.create_plan(
            session,
            user,
            MealPlanCreate(start_date=date.today(), days=7, meal_types=["breakfast", "lunch", "dinner"]),
        )
    logger.info("demo_ready email=%s (development only)", DEMO_EMAIL)


async def main(demo: bool) -> None:
    async with SessionLocal() as session:
        foods = await seed_foods(session)
        recipes = await seed_recipes(session)
        report = await ingest_directory(session)
        logger.info(
            "seed_complete foods_added=%s recipes_added=%s documents=%s chunks=%s",
            foods,
            recipes,
            report.documents,
            report.chunks,
        )
        if demo:
            await seed_demo(session)


if __name__ == "__main__":
    configure_logging()
    parser = argparse.ArgumentParser(description="Seed Chef Bro data")
    parser.add_argument("--demo", action="store_true", help="also create the demo account")
    args = parser.parse_args()
    asyncio.run(main(args.demo))

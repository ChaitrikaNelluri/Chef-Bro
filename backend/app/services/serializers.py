"""Explicit ORM → response-model mappers.

Keeping these in one place means no endpoint accidentally leaks an ORM attribute (e.g.
`password_hash` or another user's id) and the response shapes stay consistent.
"""

from __future__ import annotations

from datetime import date

from app.models.catalog import Recipe
from app.models.kitchen import GroceryList, PantryItem
from app.schemas.kitchen import GroceryItemOut, GroceryListOut, PantryItemOut
from app.schemas.recipes import (
    IngredientOut,
    NutritionBrief,
    RecipeDetail,
    RecipeStep,
    RecipeSummary,
)


def recipe_summary(
    recipe: Recipe,
    *,
    is_saved: bool = False,
    nutrition: dict | None = None,
) -> RecipeSummary:
    nutrition_payload = None
    if nutrition is not None:
        nutrition_payload = NutritionBrief(
            per_serving=nutrition.get("per_serving", {}), coverage=nutrition.get("coverage", 0.0)
        )
    elif recipe.nutrition is not None:
        nutrition_payload = NutritionBrief(
            per_serving=recipe.nutrition.per_serving, coverage=recipe.nutrition.coverage
        )
    return RecipeSummary(
        id=recipe.id,
        name=recipe.name,
        slug=recipe.slug,
        description=recipe.description,
        cuisine=recipe.cuisine,
        meal_types=list(recipe.meal_types or []),
        diet_tags=list(recipe.diet_tags or []),
        prep_minutes=recipe.prep_minutes,
        cook_minutes=recipe.cook_minutes,
        total_minutes=recipe.total_minutes,
        difficulty=recipe.difficulty,
        servings=recipe.servings,
        allergens=list(recipe.allergens or []),
        image_url=recipe.image_url,
        average_rating=recipe.average_rating,
        rating_count=recipe.rating_count,
        is_generated=recipe.is_generated,
        estimated_cost_per_serving=recipe.estimated_cost_per_serving,
        nutrition=nutrition_payload,
        is_saved=is_saved,
    )


def recipe_detail(recipe: Recipe, *, is_saved: bool = False) -> RecipeDetail:
    summary = recipe_summary(recipe, is_saved=is_saved)
    steps = [
        RecipeStep(
            text=str(step.get("text", "")),
            duration_seconds=step.get("duration_seconds"),
            tip=step.get("tip"),
        )
        for step in (recipe.steps or [])
        if isinstance(step, dict) and step.get("text")
    ]
    return RecipeDetail(
        **summary.model_dump(),
        ingredients=[
            IngredientOut(
                id=ingredient.id,
                name=ingredient.name,
                quantity=ingredient.quantity,
                unit=ingredient.unit,
                grams=ingredient.grams,
                optional=ingredient.optional,
            )
            for ingredient in recipe.ingredients
        ],
        steps=steps,
        storage_instructions=recipe.storage_instructions,
        source=recipe.source,
    )


def pantry_out(item: PantryItem, *, today: date | None = None, category: str = "other") -> PantryItemOut:
    reference = today or date.today()
    expires_in = (item.expiry_date - reference).days if item.expiry_date else None
    return PantryItemOut(
        id=item.id,
        name=item.name,
        quantity=item.quantity,
        unit=item.unit,
        purchase_date=item.purchase_date,
        expiry_date=item.expiry_date,
        low_stock_threshold=item.low_stock_threshold,
        consumed_at=item.consumed_at,
        expires_in_days=expires_in,
        is_expired=bool(expires_in is not None and expires_in < 0),
        is_low_stock=bool(
            item.low_stock_threshold is not None and item.quantity <= item.low_stock_threshold
        ),
        category=category,
    )


def grocery_out(row: GroceryList) -> GroceryListOut:
    groups: dict[str, list[GroceryItemOut]] = {}
    for item in row.items:
        groups.setdefault(item.category or "other", []).append(
            GroceryItemOut(
                id=item.id,
                name=item.name,
                quantity=item.quantity,
                unit=item.unit,
                category=item.category,
                is_purchased=item.is_purchased,
                estimated_cost=item.estimated_cost,
            )
        )
    purchased = sum(1 for item in row.items if item.is_purchased)
    total = round(sum(float(item.estimated_cost or 0) for item in row.items), 2)
    return GroceryListOut(
        id=row.id,
        name=row.name,
        status=row.status,
        meal_plan_id=row.meal_plan_id,
        groups={key: value for key, value in sorted(groups.items())},
        item_count=len(row.items),
        purchased_count=purchased,
        estimated_total=total,
    )

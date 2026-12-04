"""Recipe intelligence: browse, ingredient match, recommendations, generation, ratings."""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.provider import Message, build_provider
from app.ai.recommendations.engine import RecommendationContext, RecommendationWeights, rank
from app.core.errors import ForbiddenError, NotFoundError, ValidationAppError
from app.models.catalog import Food, Recipe, RecipeIngredient, RecipeNutrition
from app.models.user import User
from app.nutrition.calculator import calculate_recipe
from app.nutrition.units import normalise_name, to_grams
from app.repositories import kitchen as kitchen_repo
from app.repositories import recipes as recipes_repo
from app.schemas.recipes import (
    GeneratedRecipeRequest,
    IngredientMatch,
    IngredientSearchRequest,
    IngredientSearchResponse,
    RatingResponse,
    RecipeDetail,
    RecipeListResponse,
    RecipeSummary,
)
from app.services import safety, serializers


def _allergens(user: User) -> list[str]:
    declared = [row.ingredient_name for row in user.allergies]
    excluded = list((user.preferences.excluded_ingredients if user.preferences else []) or [])
    return declared + excluded


def _diet(user: User) -> str:
    return (user.preferences.dietary_pattern if user.preferences else "omnivore") or "omnivore"


def is_allowed(user: User, recipe: Recipe) -> bool:
    return safety.is_safe(recipe, _allergens(user), _diet(user))


def _summaries(recipes, saved: set[uuid.UUID]) -> list[RecipeSummary]:
    return [serializers.recipe_summary(recipe, is_saved=recipe.id in saved) for recipe in recipes]


async def list_recipes(
    session: AsyncSession,
    user: User,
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
) -> RecipeListResponse:
    recipes, _ = await recipes_repo.list_recipes(
        session,
        q=q,
        cuisine=cuisine,
        meal_type=meal_type,
        difficulty=difficulty,
        max_minutes=max_minutes,
        diet_tag=diet_tag,
        limit=1000,
        offset=0,
        sort=sort,
    )
    allowed = [recipe for recipe in recipes if is_allowed(user, recipe)]
    saved = await recipes_repo.saved_ids(session, user.id)
    page = allowed[offset : offset + limit]
    return RecipeListResponse(
        items=_summaries(page, saved), total=len(allowed), limit=limit, offset=offset
    )


async def get_detail(session: AsyncSession, user: User, recipe_id: uuid.UUID) -> RecipeDetail:
    recipe = await recipes_repo.get(session, recipe_id)
    if recipe is None:
        raise NotFoundError("Recipe not found")
    if recipe.created_by is not None and recipe.created_by != user.id:
        raise NotFoundError("Recipe not found")
    saved = await recipes_repo.saved_ids(session, user.id)
    return serializers.recipe_detail(recipe, is_saved=recipe.id in saved)


async def _pantry_names(session: AsyncSession, user: User) -> set[str]:
    items = await kitchen_repo.pantry_items(session, user.id)
    return {normalise_name(item.name) for item in items}


async def search_by_ingredients(
    session: AsyncSession, user: User, payload: IngredientSearchRequest
) -> IngredientSearchResponse:
    provided = [normalise_name(name) for name in payload.ingredients if name.strip()]
    available: set[str] = set(provided)
    if payload.include_pantry:
        available |= await _pantry_names(session, user)

    recipes, _ = await recipes_repo.list_recipes(session, limit=1000, offset=0)
    blocked: list[str] = []
    matches: list[IngredientMatch] = []
    saved = await recipes_repo.saved_ids(session, user.id)

    for recipe in recipes:
        conflicts = safety.conflicts(recipe, _allergens(user))
        if conflicts:
            blocked.append(recipe.name)
            continue
        if safety.violates_diet(recipe, _diet(user)):
            continue
        if payload.max_minutes and recipe.total_minutes > payload.max_minutes:
            continue
        if payload.meal_type and payload.meal_type not in (recipe.meal_types or []):
            continue

        required = [
            normalise_name(ing.name) for ing in recipe.ingredients if not ing.optional
        ] or [normalise_name(ing.name) for ing in recipe.ingredients]
        if not required:
            continue
        matched = [name for name in required if name in available]
        partial = [
            name
            for name in required
            if name not in matched
            and any(word in available for word in name.split() if len(word) > 2)
        ]
        missing = [name for name in required if name not in matched and name not in partial]
        if not matched and not partial:
            continue
        score = round(min(1.0, (len(matched) + 0.5 * len(partial)) / len(required)), 3)
        matches.append(
            IngredientMatch(
                recipe=serializers.recipe_summary(recipe, is_saved=recipe.id in saved),
                match_score=score,
                matched_ingredients=matched + partial,
                missing_ingredients=missing,
            )
        )

    matches.sort(key=lambda item: (-item.match_score, item.recipe.total_minutes))
    return IngredientSearchResponse(
        items=matches[: payload.limit],
        provided_ingredients=provided,
        blocked_by_allergy=sorted(set(blocked)),
    )


async def recommendations(
    session: AsyncSession,
    user: User,
    *,
    limit: int = 10,
    meal_type: str | None = None,
    max_minutes: int | None = None,
    use_pantry: bool = True,
) -> dict:
    recipes = await recipes_repo.all_for_ranking(session)
    safe_recipes = [recipe for recipe in recipes if is_allowed(user, recipe)]
    available = await _pantry_names(session, user) if use_pantry else set()
    prefs = user.preferences
    profile = user.profile
    context = RecommendationContext(
        available_ingredients=available,
        preferred_cuisines=list((prefs.preferred_cuisines if prefs else []) or []),
        dietary_pattern=_diet(user),
        meal_type=meal_type,
        max_minutes=max_minutes or (prefs.max_prep_minutes if prefs else None),
        remaining_targets=(
            {k: float(v) for k, v in (prefs.nutrition_targets or {}).items() if isinstance(v, int | float)}
            if prefs
            else {}
        ),
        budget_per_serving=(
            (profile.daily_food_budget / 3) if profile and profile.daily_food_budget else None
        ),
        skill=(profile.cooking_experience if profile else "beginner") or "beginner",
        weights=RecommendationWeights(),
    )
    scored = rank(safe_recipes, context, limit=limit)
    saved = await recipes_repo.saved_ids(session, user.id)
    return {
        "items": [
            {
                "recipe": serializers.recipe_summary(item.recipe, is_saved=item.recipe.id in saved),
                "score": item.score,
                "components": item.components,
                "reasons": item.reasons,
                "matched_ingredients": item.matched_ingredients,
                "missing_ingredients": item.missing_ingredients,
            }
            for item in scored
        ],
        "weights": RecommendationWeights().as_dict(),
        "weights_total": RecommendationWeights().total(),
        "context": {
            "pantry_ingredients": sorted(available),
            "meal_type": meal_type,
            "max_minutes": context.max_minutes,
            "dietary_pattern": context.dietary_pattern,
        },
    }


async def save(session: AsyncSession, user: User, recipe_id: uuid.UUID) -> None:
    recipe = await recipes_repo.get(session, recipe_id)
    if recipe is None:
        raise NotFoundError("Recipe not found")
    await recipes_repo.save(session, user.id, recipe_id)
    await session.commit()


async def unsave(session: AsyncSession, user: User, recipe_id: uuid.UUID) -> None:
    removed = await recipes_repo.unsave(session, user.id, recipe_id)
    if not removed:
        raise NotFoundError("Recipe is not in your saved list")
    await session.commit()


async def saved_list(session: AsyncSession, user: User, limit: int = 50) -> list[RecipeSummary]:
    rows = await recipes_repo.saved_recipes(session, user.id, limit=limit)
    saved = {row.id for row in rows}
    return _summaries(rows, saved)


async def rate(
    session: AsyncSession, user: User, recipe_id: uuid.UUID, rating: int
) -> RatingResponse:
    recipe = await recipes_repo.get(session, recipe_id)
    if recipe is None:
        raise NotFoundError("Recipe not found")
    await recipes_repo.upsert_rating(session, user.id, recipe_id, rating)
    await session.commit()
    refreshed = await recipes_repo.get(session, recipe_id)
    assert refreshed is not None
    return RatingResponse(
        recipe_id=recipe_id,
        average_rating=refreshed.average_rating,
        rating_count=refreshed.rating_count,
        your_rating=rating,
    )


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:150] or "recipe"


async def recalculate_recipe_nutrition(session: AsyncSession, recipe: Recipe) -> None:
    outcome = await calculate_recipe(session, recipe)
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


GENERATED_SCHEMA = {
    "name": "string",
    "description": "string",
    "cuisine": "string",
    "prep_minutes": "int",
    "cook_minutes": "int",
    "difficulty": "easy|medium|hard",
    "servings": "int",
    "ingredients": [{"name": "string", "quantity": "number", "unit": "g|ml|piece|tsp|tbsp|cup"}],
    "steps": [{"text": "string", "duration_seconds": "int or null", "tip": "string or null"}],
    "storage": "string",
    "allergens": ["string"],
    "diet_tags": ["string"],
}


async def generate(session: AsyncSession, user: User, payload: GeneratedRecipeRequest) -> RecipeDetail:
    """AI-generated recipe. Stored with is_generated=true so it is never confused with curated data."""
    provider = build_provider()
    allergies = _allergens(user)
    constraints = [
        f"Dietary pattern: {_diet(user)}.",
        f"Must not contain: {', '.join(sorted(set(allergies)))}." if allergies else "No declared allergies.",
        f"Servings: {payload.servings}.",
        f"Maximum total time: {payload.max_minutes} minutes." if payload.max_minutes else "",
        f"Meal type: {payload.meal_type}." if payload.meal_type else "",
    ]
    prompt = (
        "Create one practical recipe as strict JSON matching this shape:\n"
        f"{GENERATED_SCHEMA}\n\n"
        "Use metric grams for solids and ml for liquids where sensible. Every step must be a single "
        "action in order. Do not include nutrition numbers (they are computed separately).\n\n"
        f"Constraints: {' '.join(part for part in constraints if part)}\n"
        f"Request: {payload.prompt}"
    )
    data = await provider.complete_json(
        [
            Message(
                role="system",
                content=(
                    "You are Chef Bro, a professional chef writing one recipe. Return JSON only. "
                    "Never invent nutrition values or citations."
                ),
            ),
            Message(role="user", content=prompt),
        ]
    )

    name = str(data.get("name") or "Chef Bro recipe").strip()[:160]
    ingredients = data.get("ingredients") or []
    steps = data.get("steps") or []
    if not isinstance(ingredients, list) or not ingredients:
        raise ValidationAppError("The AI response did not include ingredients. Please try again.")
    if not isinstance(steps, list) or not steps:
        raise ValidationAppError("The AI response did not include steps. Please try again.")

    ingredient_text = " ".join(str(item.get("name", "")) for item in ingredients if isinstance(item, dict))
    risk = safety.find_allergen_in_text(allergies, ingredient_text)
    if risk:
        raise ForbiddenError(
            "The generated recipe conflicts with your declared allergies",
            details={"allergens": risk},
        )

    slug_base = _slugify(name)
    slug = f"{slug_base}-{uuid.uuid4().hex[:6]}"
    recipe = Recipe(
        name=name,
        slug=slug,
        description=str(data.get("description") or "")[:2000],
        cuisine=str(data.get("cuisine") or "global")[:60],
        meal_types=[payload.meal_type] if payload.meal_type else ["dinner"],
        diet_tags=[str(tag) for tag in (data.get("diet_tags") or [])][:8],
        prep_minutes=max(0, min(600, int(data.get("prep_minutes") or 10))),
        cook_minutes=max(0, min(600, int(data.get("cook_minutes") or 20))),
        difficulty=(
            data.get("difficulty")
            if data.get("difficulty") in {"easy", "medium", "hard"}
            else "easy"
        ),
        servings=max(1, min(12, int(data.get("servings") or payload.servings))),
        steps=[
            {
                "text": str(step.get("text", ""))[:1200],
                "duration_seconds": step.get("duration_seconds"),
                "tip": step.get("tip"),
            }
            for step in steps
            if isinstance(step, dict) and step.get("text")
        ],
        storage_instructions=str(data.get("storage") or "")[:1000],
        allergens=[str(a) for a in (data.get("allergens") or [])][:12],
        source="Chef Bro AI (generated)",
        is_generated=True,
        created_by=user.id,
    )
    session.add(recipe)
    await session.flush()

    all_foods = (await session.execute(select(Food))).scalars().all()
    foods = {normalise_name(food.name): food for food in all_foods}
    for position, item in enumerate(ingredients):
        if not isinstance(item, dict) or not item.get("name"):
            continue
        unit = str(item.get("unit") or "g")
        quantity = float(item.get("quantity") or 1)
        food = foods.get(normalise_name(str(item["name"])))
        conversion = to_grams(
            quantity, unit, grams_per_unit=food.grams_per_unit if food else None
        )
        session.add(
            RecipeIngredient(
                recipe_id=recipe.id,
                food_id=food.id if food else None,
                name=str(item["name"])[:120],
                quantity=quantity,
                unit=unit[:20],
                grams=conversion.grams,
                optional=bool(item.get("optional", False)),
                position=position,
            )
        )
    await session.commit()

    created = await recipes_repo.get(session, recipe.id)
    assert created is not None
    await recalculate_recipe_nutrition(session, created)
    refreshed = await recipes_repo.get(session, recipe.id)
    assert refreshed is not None
    return serializers.recipe_detail(refreshed)


async def persist_recipe_from_chat(
    session: AsyncSession,
    user: User,
    *,
    name: str,
    description: str,
    cuisine: str,
    servings: int,
    ingredients: list[str],
    steps: list[str],
) -> RecipeDetail:
    """Save a recipe the chef proposed in chat (user-initiated, so it may be kept)."""
    risk = safety.find_allergen_in_text(_allergens(user), " ".join(ingredients))
    if risk:
        raise ForbiddenError(
            "That recipe contains an ingredient you are allergic to",
            details={"allergens": risk},
        )
    recipe = Recipe(
        name=name[:160],
        slug=f"{_slugify(name)}-{uuid.uuid4().hex[:6]}",
        description=description[:2000],
        cuisine=cuisine[:60] or "global",
        meal_types=["dinner"],
        diet_tags=[],
        prep_minutes=10,
        cook_minutes=20,
        difficulty="easy",
        servings=max(1, min(12, servings)),
        steps=[{"text": step[:1200], "duration_seconds": None, "tip": None} for step in steps],
        storage_instructions="",
        allergens=[],
        source="Chef Bro chat",
        is_generated=True,
        created_by=user.id,
    )
    session.add(recipe)
    await session.flush()
    all_foods = (await session.execute(select(Food))).scalars().all()
    foods = {normalise_name(food.name): food for food in all_foods}
    for position, line in enumerate(ingredients):
        parsed = _parse_ingredient_line(line)
        food = foods.get(normalise_name(parsed["name"]))
        conversion = to_grams(
            parsed["quantity"], parsed["unit"], grams_per_unit=food.grams_per_unit if food else None
        )
        session.add(
            RecipeIngredient(
                recipe_id=recipe.id,
                food_id=food.id if food else None,
                name=parsed["name"][:120],
                quantity=parsed["quantity"],
                unit=parsed["unit"][:20],
                grams=conversion.grams,
                optional=False,
                position=position,
            )
        )
    await session.commit()
    created = await recipes_repo.get(session, recipe.id)
    assert created is not None
    await recalculate_recipe_nutrition(session, created)
    refreshed = await recipes_repo.get(session, recipe.id)
    assert refreshed is not None
    return serializers.recipe_detail(refreshed)


def _parse_ingredient_line(line: str) -> dict:
    """Parse "200 g rice" / "2 tomatoes" leniently; unknown shapes default to 100 g."""
    text = line.strip()
    match = re.match(r"^(\d+(?:\.\d+)?)\s*([a-zA-Z]+)?\s+(.*)$", text)
    if not match:
        return {"name": text[:120] or "ingredient", "quantity": 100.0, "unit": "g"}
    quantity = float(match.group(1))
    maybe_unit = (match.group(2) or "").lower()
    known_units = {"g", "kg", "ml", "l", "tsp", "tbsp", "cup", "piece", "pieces", "clove", "slice"}
    if maybe_unit in known_units:
        return {"name": match.group(3).strip()[:120], "quantity": quantity, "unit": maybe_unit}
    name = f"{maybe_unit} {match.group(3)}".strip() if maybe_unit else match.group(3).strip()
    return {"name": name[:120], "quantity": quantity, "unit": "piece"}


async def nutrition_for(recipe_id: uuid.UUID, session: AsyncSession) -> RecipeNutrition | None:
    return (
        await session.execute(select(RecipeNutrition).where(RecipeNutrition.recipe_id == recipe_id))
    ).scalar_one_or_none()

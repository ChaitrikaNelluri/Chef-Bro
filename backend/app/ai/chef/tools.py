"""Tool registry for the chef agent.

Design rules:
- The model can only reach data through these functions; it never sees a session or SQL.
- Every tool receives the authenticated user from the request, not from arguments.
- Inputs are validated and bounded here (the JSON schema is a hint to the model, not a control).
- Outputs are compact JSON: ids, names, numbers. No other user's data can be addressed because
  every query is scoped by `ctx.user.id`.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.provider import ToolSpec
from app.ai.recommendations.engine import RecommendationContext, score_recipe
from app.core.errors import NotFoundError, ValidationAppError
from app.models.ops import Notification
from app.models.user import User
from app.nutrition.units import normalise_name
from app.repositories import kitchen as kitchen_repo
from app.repositories import recipes as recipes_repo
from app.schemas.kitchen import GroceryListCreate
from app.services import grocery as grocery_service
from app.services import recipes as recipes_service
from app.services import safety

logger = logging.getLogger("chefbro.tools")

MAX_LIST = 30


@dataclass
class ToolContext:
    session: AsyncSession
    user: User

    @property
    def allergies(self) -> list[str]:
        return [row.ingredient_name for row in self.user.allergies]


def _as_int(args: dict, key: str, default: int, low: int, high: int) -> int:
    try:
        value = int(args.get(key, default))
    except (TypeError, ValueError):
        value = default
    return max(low, min(high, value))


def _as_str(args: dict, key: str, default: str = "", limit: int = 200) -> str:
    value = args.get(key, default)
    return str(value)[:limit].strip() if value is not None else default


def _as_str_list(args: dict, key: str, limit: int = MAX_LIST) -> list[str]:
    value = args.get(key) or []
    if isinstance(value, str):
        value = [part for part in value.split(",")]
    if not isinstance(value, list):
        return []
    return [str(item).strip()[:80] for item in value if str(item).strip()][:limit]


TOOL_SPECS: list[ToolSpec] = [
    ToolSpec(
        name="search_recipes",
        description=(
            "Find recipes that fit the user's allergies, dietary pattern, available time and "
            "ingredients. Use this whenever the user asks what to cook or lists ingredients."
        ),
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Free text, e.g. 'tomato rice'"},
                "ingredients": {"type": "array", "items": {"type": "string"}},
                "meal_type": {"type": "string", "enum": ["breakfast", "lunch", "dinner", "snack"]},
                "max_minutes": {"type": "integer", "minimum": 5, "maximum": 480},
                "limit": {"type": "integer", "minimum": 1, "maximum": 8},
            },
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        name="get_recipe_details",
        description="Full ingredients, steps, allergens and stored nutrition for one recipe id.",
        parameters={
            "type": "object",
            "properties": {"recipe_id": {"type": "string"}},
            "required": ["recipe_id"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        name="get_cooking_instructions",
        description="Step-by-step instructions (optionally scaled) for one recipe id.",
        parameters={
            "type": "object",
            "properties": {
                "recipe_id": {"type": "string"},
                "servings": {"type": "integer", "minimum": 1, "maximum": 20},
            },
            "required": ["recipe_id"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        name="get_user_preferences",
        description="The user's dietary pattern, cuisines, exclusions, allergies and time budget.",
        parameters={"type": "object", "properties": {}, "additionalProperties": False},
    ),
    ToolSpec(
        name="get_pantry_inventory",
        description="Ingredients the user currently has, with quantities and expiry warnings.",
        parameters={
            "type": "object",
            "properties": {"only_expiring": {"type": "boolean"}},
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        name="calculate_nutrition",
        description=(
            "The ONLY acceptable source of nutrition numbers. Provide ingredient names with grams "
            "or quantity+unit. Returns totals, per-serving values and a coverage flag."
        ),
        parameters={
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "food": {"type": "string"},
                            "grams": {"type": "number"},
                            "quantity": {"type": "number"},
                            "unit": {"type": "string"},
                        },
                        "required": ["food"],
                    },
                },
                "servings": {"type": "integer", "minimum": 1, "maximum": 50},
            },
            "required": ["items"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        name="generate_meal_plan",
        description=(
            "Propose a day or week of meals from the recipe catalogue. Returns a proposal only; it "
            "is not saved unless the user confirms in the app."
        ),
        parameters={
            "type": "object",
            "properties": {
                "days": {"type": "integer", "minimum": 1, "maximum": 7},
                "meal_types": {
                    "type": "array",
                    "items": {"type": "string", "enum": ["breakfast", "lunch", "dinner", "snack"]},
                },
            },
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        name="create_grocery_list",
        description="Create a grocery list for one of the user's existing meal plans.",
        parameters={
            "type": "object",
            "properties": {"meal_plan_id": {"type": "string"}},
            "required": ["meal_plan_id"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        name="check_allergy_restrictions",
        description="Check whether an ingredient list conflicts with the user's declared allergies.",
        parameters={
            "type": "object",
            "properties": {"ingredients": {"type": "array", "items": {"type": "string"}}},
            "required": ["ingredients"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        name="schedule_meal_reminder",
        description="Schedule a reminder notification for the user (honours their preferences).",
        parameters={
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "enum": ["breakfast", "lunch", "dinner", "snack", "grocery", "expiry", "prep"],
                },
                "title": {"type": "string"},
                "body": {"type": "string"},
                "when": {"type": "string", "description": "ISO 8601 datetime with timezone"},
            },
            "required": ["category", "title", "body", "when"],
            "additionalProperties": False,
        },
    ),
]


async def _search_recipes(ctx: ToolContext, args: dict) -> dict:
    limit = _as_int(args, "limit", 4, 1, 8)
    ingredients = _as_str_list(args, "ingredients")
    query = _as_str(args, "query", limit=120)
    requested_meal = args.get("meal_type")
    meal_type = (
        requested_meal if requested_meal in {"breakfast", "lunch", "dinner", "snack"} else None
    )
    max_minutes = args.get("max_minutes")
    max_minutes = int(max_minutes) if isinstance(max_minutes, int | float) else None

    if ingredients:
        from app.schemas.recipes import IngredientSearchRequest

        result = await recipes_service.search_by_ingredients(
            ctx.session,
            ctx.user,
            IngredientSearchRequest(
                ingredients=ingredients,
                limit=limit,
                max_minutes=max_minutes,
                include_pantry=True,
                meal_type=meal_type,
            ),
        )
        return {
            "recipes": [
                {
                    "recipe_id": str(item.recipe.id),
                    "name": item.recipe.name,
                    "cuisine": item.recipe.cuisine,
                    "total_minutes": item.recipe.total_minutes,
                    "difficulty": item.recipe.difficulty,
                    "servings": item.recipe.servings,
                    "match_score": item.match_score,
                    "have": item.matched_ingredients,
                    "missing": item.missing_ingredients,
                    "allergens": item.recipe.allergens,
                }
                for item in result.items
            ],
            "blocked_by_allergy": result.blocked_by_allergy,
        }

    listing = await recipes_service.list_recipes(
        ctx.session,
        ctx.user,
        q=query or None,
        meal_type=meal_type,
        max_minutes=max_minutes,
        limit=limit,
        sort="rating",
    )
    return {
        "recipes": [
            {
                "recipe_id": str(item.id),
                "name": item.name,
                "cuisine": item.cuisine,
                "total_minutes": item.total_minutes,
                "difficulty": item.difficulty,
                "servings": item.servings,
                "allergens": item.allergens,
                "per_serving": (item.nutrition.per_serving if item.nutrition else {}),
            }
            for item in listing.items
        ]
    }


async def _recipe_id(args: dict) -> uuid.UUID:
    try:
        return uuid.UUID(str(args.get("recipe_id", "")))
    except (ValueError, AttributeError) as exc:
        raise ValidationAppError("recipe_id must be a UUID") from exc


async def _get_recipe_details(ctx: ToolContext, args: dict) -> dict:
    recipe_id = await _recipe_id(args)
    detail = await recipes_service.get_detail(ctx.session, ctx.user, recipe_id)
    return {
        "recipe_id": str(detail.id),
        "name": detail.name,
        "description": detail.description,
        "cuisine": detail.cuisine,
        "total_minutes": detail.total_minutes,
        "difficulty": detail.difficulty,
        "servings": detail.servings,
        "allergens": detail.allergens,
        "diet_tags": detail.diet_tags,
        "ingredients": [
            {"name": i.name, "quantity": i.quantity, "unit": i.unit} for i in detail.ingredients
        ],
        "steps": [step.text for step in detail.steps],
        "storage": detail.storage_instructions,
        "per_serving_nutrition": (
            detail.nutrition.per_serving if detail.nutrition else None
        ),
        "nutrition_coverage": detail.nutrition.coverage if detail.nutrition else 0,
    }


async def _get_cooking_instructions(ctx: ToolContext, args: dict) -> dict:
    recipe_id = await _recipe_id(args)
    recipe = await recipes_repo.get(ctx.session, recipe_id)
    if recipe is None or not recipes_service.is_allowed(ctx.user, recipe):
        raise NotFoundError("Recipe not found")
    target = _as_int(args, "servings", recipe.servings, 1, 20)
    factor = target / max(1, recipe.servings)
    return {
        "recipe_id": str(recipe.id),
        "name": recipe.name,
        "servings": target,
        "ingredients": [
            {
                "name": ingredient.name,
                "quantity": round(ingredient.quantity * factor, 2),
                "unit": ingredient.unit,
            }
            for ingredient in recipe.ingredients
        ],
        "steps": [
            {
                "index": index + 1,
                "text": step.get("text", ""),
                "duration_seconds": step.get("duration_seconds"),
            }
            for index, step in enumerate(recipe.steps or [])
        ],
        "total_minutes": recipe.total_minutes,
    }


async def _get_user_preferences(ctx: ToolContext, _: dict) -> dict:
    prefs = ctx.user.preferences
    profile = ctx.user.profile
    return {
        "dietary_pattern": prefs.dietary_pattern if prefs else "omnivore",
        "preferred_cuisines": list(prefs.preferred_cuisines or []) if prefs else [],
        "excluded_ingredients": list(prefs.excluded_ingredients or []) if prefs else [],
        "allergies": ctx.allergies,
        "max_prep_minutes": prefs.max_prep_minutes if prefs else 45,
        "cooking_experience": profile.cooking_experience if profile else "beginner",
        "household_size": profile.household_size if profile else 1,
        "fitness_goal": profile.fitness_goal if profile else "maintain",
        "daily_food_budget": profile.daily_food_budget if profile else None,
        "nutrition_targets": (prefs.nutrition_targets or {}) if prefs else {},
    }


async def _get_pantry_inventory(ctx: ToolContext, args: dict) -> dict:
    items = await kitchen_repo.pantry_items(ctx.session, ctx.user.id)
    today = datetime.now(UTC).date()
    if args.get("only_expiring"):
        items = [
            item
            for item in items
            if item.expiry_date and (item.expiry_date - today).days <= 3
        ]
    return {
        "items": [
            {
                "name": item.name,
                "quantity": item.quantity,
                "unit": item.unit,
                "expires_in_days": (item.expiry_date - today).days if item.expiry_date else None,
            }
            for item in items[:60]
        ]
    }


async def _calculate_nutrition(ctx: ToolContext, args: dict) -> dict:
    raw_items = args.get("items") or []
    if not isinstance(raw_items, list) or not raw_items:
        raise ValidationAppError("items must be a non-empty list")
    triples: list[tuple[str, float | None, float | None, str | None]] = []
    for item in raw_items[:30]:
        if not isinstance(item, dict) or not item.get("food"):
            continue
        grams = item.get("grams")
        triples.append(
            (
                str(item["food"])[:120],
                float(grams) if isinstance(grams, int | float) else None,
                float(item["quantity"]) if isinstance(item.get("quantity"), int | float) else None,
                str(item.get("unit"))[:20] if item.get("unit") else None,
            )
        )
    servings = _as_int(args, "servings", 1, 1, 50)
    from app.nutrition.calculator import calculate_items

    outcome = await calculate_items(ctx.session, triples, servings=servings)
    return {
        "totals": outcome.totals,
        "per_serving": outcome.per_serving,
        "units": outcome.units,
        "coverage": outcome.coverage,
        "missing_ingredients": outcome.missing,
        "approximate": outcome.approximate,
        "servings": servings,
        "note": (
            "coverage < 1 means some ingredients have no composition data; treat those totals as "
            "partial."
            if outcome.coverage < 1
            else "All ingredients matched composition data."
        ),
    }


async def _generate_meal_plan(ctx: ToolContext, args: dict) -> dict:
    """Build an in-memory proposal. Nothing is written: the user saves plans in the planner."""
    days = _as_int(args, "days", 1, 1, 7)
    meal_types = [
        slot
        for slot in _as_str_list(args, "meal_types")
        if slot in {"breakfast", "lunch", "dinner", "snack"}
    ] or ["breakfast", "lunch", "dinner"]

    candidates = [
        recipe
        for recipe in await recipes_repo.all_for_ranking(ctx.session)
        if recipes_service.is_allowed(ctx.user, recipe)
    ]
    if not candidates:
        return {"error": "No recipes match this user's dietary pattern and allergies."}

    pantry = set(await pantry_names(ctx))
    prefs = ctx.user.preferences
    profile = ctx.user.profile
    context = RecommendationContext(
        available_ingredients=pantry,
        preferred_cuisines=list((prefs.preferred_cuisines if prefs else []) or []),
        dietary_pattern=(prefs.dietary_pattern if prefs else "omnivore"),
        max_minutes=(prefs.max_prep_minutes if prefs else None),
        skill=(profile.cooking_experience if profile else "beginner") or "beginner",
    )
    used: set[uuid.UUID] = set()
    proposal: list[dict] = []
    for offset in range(days):
        for slot in meal_types:
            slot_context = RecommendationContext(**{**context.__dict__, "meal_type": slot})
            ranked = sorted(
                (
                    score_recipe(recipe, slot_context)
                    for recipe in candidates
                    if slot in (recipe.meal_types or ["dinner"])
                ),
                key=lambda entry: -entry.score,
            )
            choice = next((entry.recipe for entry in ranked if entry.recipe.id not in used), None)
            if choice is None:
                continue
            used.add(choice.id)
            proposal.append(
                {
                    "day": offset + 1,
                    "meal_type": slot,
                    "recipe_id": str(choice.id),
                    "recipe": choice.name,
                    "total_minutes": choice.total_minutes,
                    "per_serving_nutrition": (
                        choice.nutrition.per_serving if choice.nutrition else None
                    ),
                }
            )
    return {
        "days": days,
        "items": proposal,
        "saved": False,
        "note": "This is a proposal only. The user can save it from the meal planner.",
    }


async def _create_grocery_list(ctx: ToolContext, args: dict) -> dict:
    try:
        plan_id = uuid.UUID(str(args.get("meal_plan_id", "")))
    except (ValueError, AttributeError) as exc:
        raise ValidationAppError("meal_plan_id must be a UUID") from exc
    row = await grocery_service.create_list(
        ctx.session, ctx.user, GroceryListCreate(meal_plan_id=plan_id)
    )
    return {
        "grocery_list_id": str(row.id),
        "items": [
            {"name": item.name, "quantity": item.quantity, "unit": item.unit}
            for group in row.groups.values()
            for item in group
        ][:60],
        "item_count": row.item_count,
        "pricing_available": bool(row.estimated_total),
    }


async def _check_allergy_restrictions(ctx: ToolContext, args: dict) -> dict:
    ingredients = _as_str_list(args, "ingredients")
    if not ingredients:
        raise ValidationAppError("ingredients must be a non-empty list")
    conflicts = safety.find_allergen_in_text(ctx.allergies, ", ".join(ingredients))
    return {
        "allergies_declared": ctx.allergies,
        "conflicts": conflicts,
        "safe": not conflicts,
    }


async def _schedule_meal_reminder(ctx: ToolContext, args: dict) -> dict:
    category = _as_str(args, "category", limit=20)
    if category not in {"breakfast", "lunch", "dinner", "snack", "grocery", "expiry", "prep"}:
        raise ValidationAppError("Unknown reminder category")
    title = _as_str(args, "title", limit=140)
    body = _as_str(args, "body", limit=500)
    if not title or not body:
        raise ValidationAppError("title and body are required")
    try:
        when = datetime.fromisoformat(str(args.get("when", "")).replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValidationAppError("when must be ISO 8601") from exc
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    if when < datetime.now(UTC) - timedelta(minutes=1):
        raise ValidationAppError("when must be in the future")

    row = Notification(
        user_id=ctx.user.id,
        category=category,
        title=title,
        body=body,
        scheduled_for=when,
        status="scheduled",
        payload={"source": "chat"},
    )
    ctx.session.add(row)
    await ctx.session.commit()
    return {
        "notification_id": str(row.id),
        "scheduled_for": when.isoformat(),
        "category": category,
        "note": "Delivery honours the user's notification preferences and quiet hours.",
    }


HANDLERS = {
    "search_recipes": _search_recipes,
    "get_recipe_details": _get_recipe_details,
    "get_cooking_instructions": _get_cooking_instructions,
    "get_user_preferences": _get_user_preferences,
    "get_pantry_inventory": _get_pantry_inventory,
    "calculate_nutrition": _calculate_nutrition,
    "generate_meal_plan": _generate_meal_plan,
    "create_grocery_list": _create_grocery_list,
    "check_allergy_restrictions": _check_allergy_restrictions,
    "schedule_meal_reminder": _schedule_meal_reminder,
}


async def execute(ctx: ToolContext, name: str, arguments: dict) -> tuple[dict, str]:
    """Run one tool. Returns (payload, status) where status is 'ok' or 'error'."""
    handler = HANDLERS.get(name)
    if handler is None:
        return {"error": f"Unknown tool: {name}"}, "error"
    logger.info("tool_call name=%s user=%s", name, ctx.user.id)
    try:
        payload = await handler(ctx, arguments)
        return payload, "ok"
    except (ValidationAppError, NotFoundError) as exc:
        return {"error": exc.message}, "error"
    except Exception:  # tool failure must not kill the conversation
        logger.exception("tool_failed name=%s", name)
        return {"error": "That tool could not complete. Try a different request."}, "error"


async def pantry_names(ctx: ToolContext) -> list[str]:
    items = await kitchen_repo.pantry_items(ctx.session, ctx.user.id)
    return [normalise_name(item.name) for item in items][:40]


__all__ = ["TOOL_SPECS", "ToolContext", "execute", "pantry_names"]

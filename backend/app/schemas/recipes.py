from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Difficulty = Literal["easy", "medium", "hard"]
MealType = Literal["breakfast", "lunch", "dinner", "snack"]


class RecipeStep(BaseModel):
    text: str = Field(min_length=1, max_length=1200)
    duration_seconds: int | None = Field(default=None, ge=0, le=86_400)
    tip: str | None = Field(default=None, max_length=400)


class IngredientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    quantity: float
    unit: str
    grams: float
    optional: bool


class NutritionBrief(BaseModel):
    per_serving: dict[str, float] = Field(default_factory=dict)
    coverage: float = 0.0


class RecipeSummary(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    description: str
    cuisine: str
    meal_types: list[str]
    diet_tags: list[str]
    prep_minutes: int
    cook_minutes: int
    total_minutes: int
    difficulty: str
    servings: int
    allergens: list[str]
    image_url: str | None
    average_rating: float | None
    rating_count: int
    is_generated: bool
    estimated_cost_per_serving: float | None
    nutrition: NutritionBrief | None = None
    is_saved: bool = False


class RecipeDetail(RecipeSummary):
    ingredients: list[IngredientOut]
    steps: list[RecipeStep]
    storage_instructions: str
    source: str


class RecipeListResponse(BaseModel):
    items: list[RecipeSummary]
    total: int
    limit: int
    offset: int


class IngredientSearchRequest(BaseModel):
    ingredients: list[str] = Field(min_length=1, max_length=30)
    limit: int = Field(default=10, ge=1, le=30)
    max_minutes: int | None = Field(default=None, ge=5, le=480)
    include_pantry: bool = False
    meal_type: MealType | None = None


class IngredientMatch(BaseModel):
    recipe: RecipeSummary
    match_score: float
    matched_ingredients: list[str]
    missing_ingredients: list[str]


class IngredientSearchResponse(BaseModel):
    items: list[IngredientMatch]
    provided_ingredients: list[str]
    blocked_by_allergy: list[str] = Field(default_factory=list)


class RatingRequest(BaseModel):
    rating: int = Field(ge=1, le=5)


class GeneratedRecipeRequest(BaseModel):
    prompt: str = Field(min_length=5, max_length=500)
    servings: int = Field(default=2, ge=1, le=12)
    max_minutes: int | None = Field(default=None, ge=5, le=480)
    meal_type: MealType | None = None


class RatingResponse(BaseModel):
    recipe_id: uuid.UUID
    average_rating: float | None
    rating_count: int
    your_rating: int

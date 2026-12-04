from __future__ import annotations

import uuid
from datetime import date

from pydantic import BaseModel, Field, model_validator


class NutritionItemIn(BaseModel):
    food: str = Field(min_length=1, max_length=120)
    grams: float | None = Field(default=None, gt=0, le=10_000)
    quantity: float | None = Field(default=None, gt=0, le=1000)
    unit: str | None = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def _need_amount(self):
        if self.grams is None and (self.quantity is None or self.unit is None):
            raise ValueError("Provide grams, or quantity together with unit")
        return self


class NutritionRequest(BaseModel):
    items: list[NutritionItemIn] = Field(min_length=1, max_length=50)
    servings: int = Field(default=1, ge=1, le=50)


class NutritionResult(BaseModel):
    totals: dict[str, float]
    per_serving: dict[str, float]
    units: dict[str, str]
    coverage: float
    missing: list[str]
    approximate: bool
    servings: int
    total_grams: float


class MealNutrition(BaseModel):
    meal_type: str
    recipe_id: uuid.UUID | None
    name: str
    servings: int
    nutrients: dict[str, float]


class DailyNutrition(BaseModel):
    date: date
    totals: dict[str, float]
    targets: dict[str, float]
    remaining: dict[str, float]
    meals: list[MealNutrition]
    coverage: float


class WeeklyNutrition(BaseModel):
    start: date
    days: list[DailyNutrition]
    averages: dict[str, float]


class FoodOut(BaseModel):
    id: uuid.UUID
    name: str
    category: str
    default_unit: str
    per_100g: dict[str, float]
    units: dict[str, str]
    source: str


class FoodSearchResponse(BaseModel):
    items: list[FoodOut]

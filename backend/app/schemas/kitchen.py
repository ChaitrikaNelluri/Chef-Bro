from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.recipes import RecipeSummary

MealType = Literal["breakfast", "lunch", "snack", "dinner"]


class PantryItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    quantity: float = Field(default=1, gt=0, le=100_000)
    unit: str = Field(default="g", min_length=1, max_length=20)
    purchase_date: date | None = None
    expiry_date: date | None = None
    low_stock_threshold: float | None = Field(default=None, ge=0)
    notes: str | None = Field(default=None, max_length=255)
    food_id: uuid.UUID | None = None


class PantryItemUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    quantity: float | None = Field(default=None, gt=0, le=100_000)
    unit: str | None = Field(default=None, min_length=1, max_length=20)
    purchase_date: date | None = None
    expiry_date: date | None = None
    low_stock_threshold: float | None = Field(default=None, ge=0)
    notes: str | None = Field(default=None, max_length=255)
    consumed: bool | None = None


class PantryItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    quantity: float
    unit: str
    purchase_date: date | None
    expiry_date: date | None
    low_stock_threshold: float | None
    consumed_at: datetime | None
    expires_in_days: int | None = None
    is_expired: bool = False
    is_low_stock: bool = False
    category: str = "other"


class PantryAlerts(BaseModel):
    expiring_soon: list[PantryItemOut]
    expired: list[PantryItemOut]
    low_stock: list[PantryItemOut]


class PantrySuggestion(BaseModel):
    recipe: RecipeSummary
    coverage: float
    matched_ingredients: list[str]
    missing_ingredients: list[str]


class MealPlanItemIn(BaseModel):
    plan_date: date
    meal_type: MealType
    recipe_id: uuid.UUID
    servings: int = Field(default=1, ge=1, le=20)


class MealPlanCreate(BaseModel):
    start_date: date
    days: int = Field(default=7, ge=1, le=14)
    meal_types: list[MealType] = Field(
        default_factory=lambda: ["breakfast", "lunch", "dinner"], min_length=1, max_length=5
    )
    name: str | None = Field(default=None, max_length=120)
    include_snacks: bool = False
    items: list[MealPlanItemIn] | None = None


class MealPlanUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    status: Literal["active", "archived"] | None = None


class MealPlanItemUpdate(BaseModel):
    servings: int | None = Field(default=None, ge=1, le=20)
    is_completed: bool | None = None
    recipe_id: uuid.UUID | None = None


class MealPlanItemOut(BaseModel):
    id: uuid.UUID
    plan_date: date
    meal_type: str
    servings: int
    is_completed: bool
    recipe: RecipeSummary


class MealPlanOut(BaseModel):
    id: uuid.UUID
    name: str
    start_date: date
    end_date: date
    status: str
    items: list[MealPlanItemOut]
    nutrition_preview: dict[str, float] = Field(default_factory=dict)


class GroceryItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    quantity: float = Field(default=1, gt=0, le=10_000)
    unit: str = Field(default="g", min_length=1, max_length=20)
    category: str = Field(default="other", max_length=40)
    estimated_cost: float | None = Field(default=None, ge=0)


class GroceryItemUpdate(BaseModel):
    quantity: float | None = Field(default=None, gt=0, le=10_000)
    is_purchased: bool | None = None
    estimated_cost: float | None = Field(default=None, ge=0)


class GroceryItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    quantity: float
    unit: str
    category: str
    is_purchased: bool
    estimated_cost: float | None


class GroceryListOut(BaseModel):
    id: uuid.UUID
    name: str
    status: str
    meal_plan_id: uuid.UUID | None
    groups: dict[str, list[GroceryItemOut]]
    item_count: int
    purchased_count: int
    estimated_total: float


class GroceryListSummary(BaseModel):
    id: uuid.UUID
    name: str
    status: str
    item_count: int
    purchased_count: int


class GroceryListCreate(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    meal_plan_id: uuid.UUID | None = None


class GroceryListUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    status: Literal["open", "completed"] | None = None

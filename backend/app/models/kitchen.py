"""Pantry, meal planning, meal logs, grocery models."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.core.db import Base
from app.models.base import TimestampMixin, UUIDMixin

JSONType = JSON().with_variant(JSONB(), "postgresql")


class PantryItem(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "pantry_items"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    food_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("foods.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    unit: Mapped[str] = mapped_column(String(20), default="g", nullable=False)
    purchase_date: Mapped[date | None] = mapped_column(Date)
    expiry_date: Mapped[date | None] = mapped_column(Date)
    low_stock_threshold: Mapped[float | None] = mapped_column(Float)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(String(255))


class MealPlan(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "meal_plans"
    __table_args__ = (
        UniqueConstraint("user_id", "start_date", "end_date", "name", name="uq_plan_user_range_name"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), default="My meal plan", nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)

    items: Mapped[list[MealPlanItem]] = relationship(
        back_populates="plan",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="MealPlanItem.plan_date, MealPlanItem.meal_type",
    )


class MealPlanItem(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "meal_plan_items"
    __table_args__ = (
        UniqueConstraint(
            "plan_id", "plan_date", "meal_type", "recipe_id", name="uq_plan_item_slot_recipe"
        ),
    )

    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("meal_plans.id", ondelete="CASCADE"), index=True, nullable=False
    )
    plan_date: Mapped[date] = mapped_column(Date, nullable=False)
    meal_type: Mapped[str] = mapped_column(String(20), nullable=False)
    recipe_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recipes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    servings: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    plan: Mapped[MealPlan] = relationship(back_populates="items")


class MealLog(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "meal_logs"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    log_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    meal_type: Mapped[str] = mapped_column(String(20), default="snack", nullable=False)
    recipe_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("recipes.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(160), default="Meal", nullable=False)
    servings: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    nutrients: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)


class GroceryList(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "grocery_lists"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), default="Grocery list", nullable=False)
    meal_plan_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("meal_plans.id", ondelete="SET NULL"), index=True
    )
    status: Mapped[str] = mapped_column(String(20), default="open", nullable=False)

    items: Mapped[list[GroceryListItem]] = relationship(
        back_populates="grocery_list",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="GroceryListItem.category, GroceryListItem.name",
    )


class GroceryListItem(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "grocery_list_items"
    __table_args__ = (UniqueConstraint("list_id", "name", "unit", name="uq_grocery_item"),)

    list_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("grocery_lists.id", ondelete="CASCADE"), index=True, nullable=False
    )
    food_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("foods.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    unit: Mapped[str] = mapped_column(String(20), default="g", nullable=False)
    category: Mapped[str] = mapped_column(String(40), default="other", nullable=False)
    is_purchased: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    estimated_cost: Mapped[float | None] = mapped_column(Float)

    grocery_list: Mapped[GroceryList] = relationship(back_populates="items")

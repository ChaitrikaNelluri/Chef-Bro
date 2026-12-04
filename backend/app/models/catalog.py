"""Recipe catalogue, food composition and knowledge-base models."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.core.db import Base
from app.models.base import EmbeddingType, TimestampMixin, UUIDMixin

JSONType = JSON().with_variant(JSONB(), "postgresql")


class Food(UUIDMixin, TimestampMixin, Base):
    """Canonical ingredient, the join point between recipes, pantry and composition data."""

    __tablename__ = "foods"

    name: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    aliases: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    category: Mapped[str] = mapped_column(String(40), default="other", index=True, nullable=False)
    # {"piece": 55.0, "cup": 180.0, "tbsp": 15.0} — grams for one unit of that name
    grams_per_unit: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    edible_portion: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    default_unit: Mapped[str] = mapped_column(String(20), default="g", nullable=False)
    source: Mapped[str] = mapped_column(String(120), default="curated", nullable=False)

    nutrients: Mapped[list[FoodNutrient]] = relationship(
        back_populates="food", cascade="all, delete-orphan", lazy="selectin"
    )


class FoodNutrient(UUIDMixin, Base):
    """Amount of one nutrient per 100 g edible portion. The only source of nutrition numbers."""

    __tablename__ = "food_nutrients"
    __table_args__ = (UniqueConstraint("food_id", "nutrient", name="uq_food_nutrient"),)

    food_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("foods.id", ondelete="CASCADE"), index=True, nullable=False
    )
    nutrient: Mapped[str] = mapped_column(String(40), nullable=False)
    amount_per_100g: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(10), default="g", nullable=False)
    source: Mapped[str] = mapped_column(String(120), default="curated", nullable=False)

    food: Mapped[Food] = relationship(back_populates="nutrients")


class Recipe(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "recipes"
    __table_args__ = (
        Index("ix_recipes_cuisine", "cuisine"),
        Index("ix_recipes_difficulty", "difficulty"),
    )

    name: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(180), unique=True, index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    cuisine: Mapped[str] = mapped_column(String(60), default="global", nullable=False)
    meal_types: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    diet_tags: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    prep_minutes: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    cook_minutes: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    difficulty: Mapped[str] = mapped_column(String(20), default="easy", nullable=False)
    servings: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    steps: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    storage_instructions: Mapped[str] = mapped_column(Text, default="", nullable=False)
    allergens: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    image_url: Mapped[str | None] = mapped_column(String(500))
    source: Mapped[str] = mapped_column(String(160), default="Chef Bro kitchen", nullable=False)
    is_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    rating_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rating_sum: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_per_serving: Mapped[float | None] = mapped_column(Float)

    ingredients: Mapped[list[RecipeIngredient]] = relationship(
        back_populates="recipe",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="RecipeIngredient.position",
    )
    nutrition: Mapped[RecipeNutrition | None] = relationship(
        back_populates="recipe", uselist=False, cascade="all, delete-orphan", lazy="selectin"
    )

    @property
    def total_minutes(self) -> int:
        return self.prep_minutes + self.cook_minutes

    @property
    def average_rating(self) -> float | None:
        return round(self.rating_sum / self.rating_count, 2) if self.rating_count else None


class RecipeIngredient(UUIDMixin, Base):
    __tablename__ = "recipe_ingredients"

    recipe_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recipes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    food_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("foods.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(20), default="g", nullable=False)
    grams: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    optional: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    recipe: Mapped[Recipe] = relationship(back_populates="ingredients")


class RecipeNutrition(UUIDMixin, Base):
    """Cached per-serving nutrition; recomputed when ingredients change."""

    __tablename__ = "recipe_nutrition"

    recipe_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recipes.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    per_serving: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    totals: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    coverage: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    missing_ingredients: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    recipe: Mapped[Recipe] = relationship(back_populates="nutrition")


class RecipeRating(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "recipe_ratings"
    __table_args__ = (UniqueConstraint("recipe_id", "user_id", name="uq_rating_recipe_user"),)

    recipe_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recipes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    rating: Mapped[int] = mapped_column(Integer, nullable=False)


class SavedRecipe(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "saved_recipes"
    __table_args__ = (UniqueConstraint("recipe_id", "user_id", name="uq_saved_recipe_user"),)

    recipe_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recipes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )


class KnowledgeDocument(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "knowledge_documents"

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    source: Mapped[str] = mapped_column(String(300), nullable=False)
    license: Mapped[str] = mapped_column(String(120), default="own work", nullable=False)
    category: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    revision_date: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class KnowledgeChunk(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "knowledge_chunks"
    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index", name="uq_chunk_doc_index"),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("knowledge_documents.id", ondelete="CASCADE"), index=True, nullable=False
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    section: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    token_estimate: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    embedding: Mapped[list | None] = mapped_column(EmbeddingType, nullable=True)

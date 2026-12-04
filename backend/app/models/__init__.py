"""All ORM models. Importing this package registers every table on `Base.metadata`."""

from app.models.catalog import (
    Food,
    FoodNutrient,
    KnowledgeChunk,
    KnowledgeDocument,
    Recipe,
    RecipeIngredient,
    RecipeNutrition,
    RecipeRating,
    SavedRecipe,
)
from app.models.chat import ChatMessage, Conversation
from app.models.kitchen import (
    GroceryList,
    GroceryListItem,
    MealLog,
    MealPlan,
    MealPlanItem,
    PantryItem,
)
from app.models.ops import (
    CookingHistory,
    CookingSession,
    DeviceToken,
    ImageUpload,
    Notification,
    NotificationPreference,
    RecommendationEvent,
)
from app.models.user import (
    Allergy,
    PasswordResetToken,
    RefreshToken,
    User,
    UserPreference,
    UserProfile,
)

__all__ = [
    "Allergy",
    "ChatMessage",
    "Conversation",
    "CookingHistory",
    "CookingSession",
    "DeviceToken",
    "Food",
    "FoodNutrient",
    "GroceryList",
    "GroceryListItem",
    "ImageUpload",
    "KnowledgeChunk",
    "KnowledgeDocument",
    "MealLog",
    "MealPlan",
    "MealPlanItem",
    "Notification",
    "NotificationPreference",
    "PantryItem",
    "PasswordResetToken",
    "Recipe",
    "RecipeIngredient",
    "RecipeNutrition",
    "RecipeRating",
    "RecommendationEvent",
    "RefreshToken",
    "SavedRecipe",
    "User",
    "UserPreference",
    "UserProfile",
]

from fastapi import APIRouter

from app.api.v1 import (
    auth,
    chat,
    cooking,
    dashboard,
    grocery,
    meal_plans,
    notifications,
    nutrition,
    pantry,
    recipes,
    recommendations,
    users,
    vision,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(chat.router)
api_router.include_router(recipes.router)
api_router.include_router(recommendations.router)
api_router.include_router(nutrition.router)
api_router.include_router(meal_plans.router)
api_router.include_router(pantry.router)
api_router.include_router(grocery.router)
api_router.include_router(notifications.router)
api_router.include_router(vision.router)
api_router.include_router(cooking.router)
api_router.include_router(dashboard.router)

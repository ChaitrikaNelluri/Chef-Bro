from __future__ import annotations

from fastapi import APIRouter

from app.core.deps import CurrentUser, SessionDep
from app.repositories import kitchen as kitchen_repo
from app.services import meal_plans as meal_plan_service
from app.services import notifications as notification_service
from app.services import nutrition as nutrition_service
from app.services import pantry as pantry_service
from app.services import recipes as recipes_service
from app.services import users as users_service

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("")
async def dashboard(user: CurrentUser, session: SessionDep) -> dict:
    today = users_service.today_for(user)
    plan = await meal_plan_service.current_plan(session, user)
    nutrition = await nutrition_service.daily(session, user, today)
    alerts = await pantry_service.alerts(session, user)
    recommendations = await recipes_service.recommendations(session, user, limit=3)
    upcoming = await notification_service.upcoming_for_dashboard(session, user, limit=4)
    pantry_count = await pantry_service.count(session, user)
    grocery = await kitchen_repo.grocery_lists(session, user.id)
    saved = await recipes_service.saved_list(session, user, limit=4)

    return {
        "greeting": {
            "name": user.profile.display_name if user.profile else "Chef",
            "message": "What are we cooking today?",
            "onboarding_completed": bool(user.profile and user.profile.onboarding_completed),
        },
        "today": today.isoformat(),
        "plan": plan.model_dump(mode="json") if plan else None,
        "nutrition": nutrition.model_dump(mode="json"),
        "pantry": {
            "count": pantry_count,
            "expiring_soon": len(alerts.expiring_soon),
            "expired": len(alerts.expired),
            "low_stock": len(alerts.low_stock),
        },
        "recommendations": recommendations["items"],
        "reminders": [item.model_dump(mode="json") for item in upcoming],
        "grocery": {
            "open_lists": sum(1 for row in grocery if row.status == "open"),
            "latest": (
                {"id": str(grocery[0].id), "name": grocery[0].name, "items": len(grocery[0].items)}
                if grocery
                else None
            ),
        },
        "saved_recipes": [item.model_dump(mode="json") for item in saved],
    }

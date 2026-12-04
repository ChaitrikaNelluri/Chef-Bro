from __future__ import annotations

import pytest

from app.nutrition.calculator import compute_from_foods
from app.nutrition.units import normalise_unit, to_grams


def test_unit_conversion_uses_food_specific_weights():
    conversion = to_grams(2, "piece", grams_per_unit={"piece": 123})
    assert conversion.grams == 246
    assert conversion.approximate is False

    mass = to_grams(1.5, "kg")
    assert mass.grams == 1500
    assert mass.approximate is False

    volume = to_grams(1, "cup")
    assert volume.grams == 240
    # volume is converted at density 1, so it must be flagged as approximate
    assert volume.approximate is True

    assert normalise_unit("Tablespoons") == "tbsp"
    assert normalise_unit(None) == "g"


def test_compute_from_foods_produces_deterministic_totals():
    class FakeNutrient:
        def __init__(self, nutrient, amount):
            self.nutrient = nutrient
            self.amount_per_100g = amount

    class FakeFood:
        name = "rice"
        edible_portion = 1.0
        nutrients = [
            FakeNutrient("calories", 130),
            FakeNutrient("protein_g", 2.7),
            FakeNutrient("carbs_g", 28.2),
            FakeNutrient("fat_g", 0.3),
            FakeNutrient("fiber_g", 0.4),
            FakeNutrient("sugar_g", 0.1),
            FakeNutrient("sodium_mg", 1),
        ]

    outcome = compute_from_foods([("rice", 200, FakeFood(), False)], servings=2)
    assert outcome.totals["calories"] == 260
    assert outcome.per_serving["calories"] == 130
    assert outcome.coverage == 1.0
    assert outcome.approximate is False
    assert outcome.total_grams == 200


def test_missing_composition_is_reported_not_invented():
    outcome = compute_from_foods([("mystery powder", 100, None, False)], servings=1)
    assert outcome.coverage == 0
    assert outcome.missing == ["mystery powder"]
    assert outcome.approximate is True
    assert outcome.totals["calories"] == 0


async def test_calculate_endpoint_matches_composition_data(client, make_user):
    account = await make_user()
    response = await client.post(
        "/api/v1/nutrition/calculate",
        json={"items": [{"food": "rice", "grams": 100}, {"food": "egg", "quantity": 2, "unit": "piece"}], "servings": 1},
        headers=account["headers"],
    )
    assert response.status_code == 200, response.text
    body = response.json()
    # 130 kcal (rice) + 2 × 50 g egg at 143 kcal/100 g
    assert body["totals"]["calories"] == pytest.approx(273, abs=0.5)
    assert body["totals"]["protein_g"] == pytest.approx(15.3, abs=0.2)
    assert body["coverage"] == 1.0
    assert body["approximate"] is False


async def test_calculate_flags_unknown_ingredients(client, make_user):
    account = await make_user()
    response = await client.post(
        "/api/v1/nutrition/calculate",
        json={"items": [{"food": "unicorn dust", "grams": 10}]},
        headers=account["headers"],
    )
    body = response.json()
    assert body["approximate"] is True
    assert body["coverage"] == 0
    assert "unicorn dust" in body["missing"]


async def test_calculate_validates_amount(client, make_user):
    account = await make_user()
    response = await client.post(
        "/api/v1/nutrition/calculate",
        json={"items": [{"food": "rice"}]},
        headers=account["headers"],
    )
    assert response.status_code == 422


async def test_daily_and_weekly_summaries_use_the_meal_plan(client, make_user):
    account = await make_user()
    plan = await client.post(
        "/api/v1/meal-plans",
        json={"start_date": "2026-04-06", "days": 2, "meal_types": ["lunch", "dinner"]},
        headers=account["headers"],
    )
    assert plan.status_code == 201, plan.text

    daily = await client.get(
        "/api/v1/nutrition/daily?date=2026-04-06", headers=account["headers"]
    )
    assert daily.status_code == 200
    body = daily.json()
    assert body["date"] == "2026-04-06"
    assert len(body["meals"]) >= 1
    assert body["totals"]["calories"] > 0
    assert body["targets"]["calories"] > 0
    assert body["coverage"] == 1.0

    weekly = await client.get(
        "/api/v1/nutrition/weekly?start=2026-04-06", headers=account["headers"]
    )
    assert weekly.status_code == 200
    assert len(weekly.json()["days"]) == 7


async def test_food_search_returns_per_100g_rows(client, make_user):
    account = await make_user()
    response = await client.get("/api/v1/nutrition/foods?q=tomato", headers=account["headers"])
    assert response.status_code == 200
    items = response.json()["items"]
    assert items
    assert any(item["name"] == "tomato" for item in items)
    assert items[0]["per_100g"]["calories"] > 0

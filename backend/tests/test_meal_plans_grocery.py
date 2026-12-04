from __future__ import annotations


async def _recipe_id(client, headers, name):
    listing = await client.get("/api/v1/recipes?limit=50", headers=headers)
    for item in listing.json()["items"]:
        if item["name"] == name:
            return item["id"]
    raise AssertionError(f"recipe {name} not found")


async def test_generated_plan_has_unique_meals_and_nutrition(client, make_user):
    account = await make_user()
    response = await client.post(
        "/api/v1/meal-plans",
        json={"start_date": "2026-05-04", "days": 3, "meal_types": ["breakfast", "lunch", "dinner"]},
        headers=account["headers"],
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["start_date"] == "2026-05-04"
    assert body["end_date"] == "2026-05-06"
    assert len(body["items"]) == 9
    recipe_ids = [item["recipe"]["id"] for item in body["items"]]
    assert len(set(recipe_ids)) == len(recipe_ids), "a generated plan must not repeat a recipe"
    assert body["nutrition_preview"]["calories"] > 0


async def test_duplicate_plan_range_is_rejected(client, make_user):
    account = await make_user()
    payload = {"start_date": "2026-05-11", "days": 2, "meal_types": ["lunch"]}
    first = await client.post("/api/v1/meal-plans", json=payload, headers=account["headers"])
    assert first.status_code == 201
    second = await client.post("/api/v1/meal-plans", json=payload, headers=account["headers"])
    assert second.status_code == 422


async def test_meal_replacement_and_completion(client, make_user):
    account = await make_user()
    plan = await client.post(
        "/api/v1/meal-plans",
        json={"start_date": "2026-05-18", "days": 1, "meal_types": ["dinner"]},
        headers=account["headers"],
    )
    plan_body = plan.json()
    item_id = plan_body["items"][0]["id"]

    replacement = await _recipe_id(client, account["headers"], "Dal Tadka")
    updated = await client.put(
        f"/api/v1/meal-plans/{plan_body['id']}/items/{item_id}",
        json={"recipe_id": replacement, "servings": 3, "is_completed": True},
        headers=account["headers"],
    )
    assert updated.status_code == 200
    item = updated.json()["items"][0]
    assert item["recipe"]["name"] == "Dal Tadka"
    assert item["servings"] == 3
    assert item["is_completed"] is True


async def test_plan_refuses_recipe_that_violates_preferences(client, make_user):
    account = await make_user()
    # Resolve the id while the catalogue is still unfiltered, then switch to vegetarian.
    chicken = await _recipe_id(client, account["headers"], "Grilled Chicken Salad with Yogurt Dressing")
    await client.put(
        "/api/v1/users/preferences",
        json={"dietary_pattern": "vegetarian"},
        headers=account["headers"],
    )
    plan = await client.post(
        "/api/v1/meal-plans",
        json={"start_date": "2026-05-25", "days": 1, "meal_types": ["dinner"]},
        headers=account["headers"],
    )
    plan_body = plan.json()

    # The recipe is filtered out of the catalogue for this user, so the item cannot be added.
    added = await client.post(
        f"/api/v1/meal-plans/{plan_body['id']}/items",
        json={"plan_date": "2026-05-25", "meal_type": "dinner", "recipe_id": chicken, "servings": 1},
        headers=account["headers"],
    )
    assert added.status_code == 422


async def test_grocery_list_from_plan_excludes_pantry_stock(client, make_user):
    account = await make_user()
    await client.post(
        "/api/v1/pantry/items",
        json={"name": "rice", "quantity": 5, "unit": "kg"},
        headers=account["headers"],
    )
    plan = await client.post(
        "/api/v1/meal-plans",
        json={"start_date": "2026-06-01", "days": 2, "meal_types": ["lunch", "dinner"]},
        headers=account["headers"],
    )
    assert plan.status_code == 201, plan.text
    plan_id = plan.json()["id"]

    grocery = await client.post(
        f"/api/v1/meal-plans/{plan_id}/grocery-list", headers=account["headers"]
    )
    assert grocery.status_code == 201, grocery.text
    body = grocery.json()
    names = [item["name"].lower() for group in body["groups"].values() for item in group]
    assert names, "plan should require shopping"
    assert "rice" not in names, "5 kg of rice in the pantry covers the plan"
    assert body["item_count"] >= 1
    assert body["purchased_count"] == 0
    # No pricing source is configured, so totals must stay zero rather than invented.
    assert body["estimated_total"] == 0

    # Duplicate lines never appear for the same name+unit.
    pairs = [(item["name"], item["unit"]) for group in body["groups"].values() for item in group]
    assert len(pairs) == len(set(pairs))


async def test_grocery_item_purchase_toggle(client, make_user):
    account = await make_user()
    created = await client.post(
        "/api/v1/grocery-lists", json={"name": "Weekend"}, headers=account["headers"]
    )
    list_id = created.json()["id"]
    added = await client.post(
        f"/api/v1/grocery-lists/{list_id}/items",
        json={"name": "onion", "quantity": 3, "unit": "piece"},
        headers=account["headers"],
    )
    groups = added.json()["groups"]
    item_id = next(iter(groups.values()))[0]["id"]
    toggled = await client.put(
        f"/api/v1/grocery-lists/{list_id}/items/{item_id}",
        json={"is_purchased": True},
        headers=account["headers"],
    )
    assert toggled.status_code == 200
    assert toggled.json()["purchased_count"] == 1


async def test_plan_items_can_be_deleted(client, make_user):
    account = await make_user()
    plan = await client.post(
        "/api/v1/meal-plans",
        json={"start_date": "2026-06-08", "days": 1, "meal_types": ["breakfast", "lunch"]},
        headers=account["headers"],
    )
    body = plan.json()
    item_id = body["items"][0]["id"]
    remaining = await client.delete(
        f"/api/v1/meal-plans/{body['id']}/items/{item_id}", headers=account["headers"]
    )
    assert remaining.status_code == 200
    assert len(remaining.json()["items"]) == len(body["items"]) - 1

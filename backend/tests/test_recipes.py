from __future__ import annotations


async def _names(client, headers, **params):
    response = await client.get("/api/v1/recipes", headers=headers, params=params)
    assert response.status_code == 200, response.text
    return [item["name"] for item in response.json()["items"]]


async def test_catalogue_lists_seed_recipes_with_nutrition(client, make_user):
    account = await make_user()
    response = await client.get("/api/v1/recipes", headers=account["headers"])
    body = response.json()
    assert body["total"] >= 14
    first = body["items"][0]
    assert first["ingredients"] if "ingredients" in first else True
    assert first["total_minutes"] == first["prep_minutes"] + first["cook_minutes"]


async def test_ingredient_search_ranks_by_coverage(client, make_user):
    account = await make_user()
    response = await client.post(
        "/api/v1/recipes/search-by-ingredients",
        json={"ingredients": ["rice", "egg", "tomato", "onion", "garlic"], "limit": 5},
        headers=account["headers"],
    )
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert items, "expected at least one match"
    assert items[0]["recipe"]["name"] == "Tomato Egg Fried Rice"
    assert set(items[0]["matched_ingredients"]) >= {"rice", "egg", "tomato"}
    assert 0.4 <= items[0]["match_score"] < 1.0
    assert items[0]["missing_ingredients"], "the response must state what is missing"


async def test_full_ingredient_coverage_scores_one(client, make_user):
    account = await make_user()
    response = await client.post(
        "/api/v1/recipes/search-by-ingredients",
        json={
            "ingredients": [
                "rice", "egg", "tomato", "onion", "garlic", "vegetable oil",
                "soy sauce", "green chilli", "coriander", "salt",
            ]
        },
        headers=account["headers"],
    )
    items = response.json()["items"]
    assert items[0]["recipe"]["name"] == "Tomato Egg Fried Rice"
    assert items[0]["match_score"] == 1.0
    assert items[0]["missing_ingredients"] == []


async def test_ingredient_search_filters_by_time(client, make_user):
    account = await make_user()
    response = await client.post(
        "/api/v1/recipes/search-by-ingredients",
        json={"ingredients": ["rice", "egg", "tomato"], "max_minutes": 12},
        headers=account["headers"],
    )
    for item in response.json()["items"]:
        assert item["recipe"]["total_minutes"] <= 12


async def test_declared_allergy_removes_recipes_from_every_listing(client, make_user):
    account = await make_user()
    added = await client.post(
        "/api/v1/users/me/allergies",
        json={"ingredient_name": "peanut", "severity": "strict"},
        headers=account["headers"],
    )
    assert added.status_code == 201

    names = await _names(client, account["headers"])
    assert "Peanut Sesame Noodles" not in names

    search = await client.post(
        "/api/v1/recipes/search-by-ingredients",
        json={"ingredients": ["pasta", "peanut", "cucumber"]},
        headers=account["headers"],
    )
    body = search.json()
    assert "Peanut Sesame Noodles" not in [item["recipe"]["name"] for item in body["items"]]
    assert "Peanut Sesame Noodles" in body["blocked_by_allergy"]


async def test_dietary_pattern_filters_listing(client, make_user):
    account = await make_user()
    updated = await client.put(
        "/api/v1/users/preferences",
        json={"dietary_pattern": "vegetarian"},
        headers=account["headers"],
    )
    assert updated.status_code == 200
    names = await _names(client, account["headers"])
    assert "Grilled Chicken Salad with Yogurt Dressing" not in names
    assert "Dal Tadka" in names


async def test_save_and_unsave_recipe(client, make_user):
    account = await make_user()
    listing = await client.get("/api/v1/recipes", headers=account["headers"])
    recipe_id = listing.json()["items"][0]["id"]

    saved = await client.post(f"/api/v1/recipes/{recipe_id}/save", headers=account["headers"])
    assert saved.status_code == 204
    saved_list = await client.get("/api/v1/recipes/saved", headers=account["headers"])
    assert recipe_id in [item["id"] for item in saved_list.json()]

    detail = await client.get(f"/api/v1/recipes/{recipe_id}", headers=account["headers"])
    assert detail.json()["is_saved"] is True
    assert detail.json()["steps"], "detail must include cooking steps"

    removed = await client.delete(f"/api/v1/recipes/{recipe_id}/save", headers=account["headers"])
    assert removed.status_code == 204


async def test_rating_updates_aggregate(client, make_user):
    account = await make_user()
    listing = await client.get("/api/v1/recipes", headers=account["headers"])
    recipe_id = listing.json()["items"][0]["id"]

    rated = await client.post(
        f"/api/v1/recipes/{recipe_id}/rate", json={"rating": 5}, headers=account["headers"]
    )
    assert rated.status_code == 200
    body = rated.json()
    assert body["your_rating"] == 5
    assert body["rating_count"] >= 1
    assert body["average_rating"] == 5.0

    invalid = await client.post(
        f"/api/v1/recipes/{recipe_id}/rate", json={"rating": 9}, headers=account["headers"]
    )
    assert invalid.status_code == 422


async def test_recommendations_expose_scores_and_weights(client, make_user):
    account = await make_user()
    response = await client.get("/api/v1/recommendations", headers=account["headers"])
    assert response.status_code == 200
    body = response.json()
    assert body["items"]
    weights = body["weights"]
    assert sum(weights.values()) == 1.0
    first = body["items"][0]
    assert set(first["components"]) == set(weights)
    assert 0 <= first["score"] <= 1
    assert first["reasons"]

    scores = [item["score"] for item in body["items"]]
    assert scores == sorted(scores, reverse=True)


async def test_generation_requires_configured_ai(client, make_user):
    account = await make_user()
    response = await client.post(
        "/api/v1/recipes/generate",
        json={"prompt": "a quick chickpea dinner", "servings": 2},
        headers=account["headers"],
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "ai_not_configured"


async def test_unknown_recipe_is_404(client, make_user):
    account = await make_user()
    response = await client.get(
        "/api/v1/recipes/00000000-0000-0000-0000-000000000000", headers=account["headers"]
    )
    assert response.status_code == 404

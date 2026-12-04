from __future__ import annotations

from datetime import date, timedelta


async def test_add_item_keeps_dates_the_user_gave(client, make_user):
    account = await make_user()
    expiry = (date.today() + timedelta(days=5)).isoformat()
    response = await client.post(
        "/api/v1/pantry/items",
        json={"name": "spinach", "quantity": 2, "unit": "cup", "expiry_date": expiry},
        headers=account["headers"],
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["expiry_date"] == expiry
    assert body["expires_in_days"] == 5
    assert body["is_expired"] is False
    assert body["category"] == "vegetable"


async def test_expiry_is_never_invented(client, make_user):
    account = await make_user()
    response = await client.post(
        "/api/v1/pantry/items",
        json={"name": "mystery jar", "quantity": 1, "unit": "piece"},
        headers=account["headers"],
    )
    body = response.json()
    assert body["expiry_date"] is None
    assert body["expires_in_days"] is None
    assert body["is_expired"] is False


async def test_alerts_bucket_expired_expiring_and_low_stock(client, make_user):
    account = await make_user()
    today = date.today()
    items = [
        {"name": "tomato", "quantity": 1, "unit": "piece", "expiry_date": (today + timedelta(days=2)).isoformat()},
        {"name": "milk", "quantity": 1, "unit": "cup", "expiry_date": (today - timedelta(days=1)).isoformat()},
        {"name": "egg", "quantity": 2, "unit": "piece", "low_stock_threshold": 3},
    ]
    for item in items:
        created = await client.post("/api/v1/pantry/items", json=item, headers=account["headers"])
        assert created.status_code == 201, created.text

    alerts = await client.get("/api/v1/pantry/alerts", headers=account["headers"])
    body = alerts.json()
    assert [item["name"] for item in body["expiring_soon"]] == ["tomato"]
    assert [item["name"] for item in body["expired"]] == ["milk"]
    assert [item["name"] for item in body["low_stock"]] == ["egg"]


async def test_mark_consumed_hides_item_from_inventory(client, make_user):
    account = await make_user()
    created = await client.post(
        "/api/v1/pantry/items",
        json={"name": "bread", "quantity": 4, "unit": "slice"},
        headers=account["headers"],
    )
    item_id = created.json()["id"]
    consumed = await client.put(
        f"/api/v1/pantry/items/{item_id}", json={"consumed": True}, headers=account["headers"]
    )
    assert consumed.status_code == 200
    assert consumed.json()["consumed_at"] is not None

    listing = await client.get("/api/v1/pantry/items", headers=account["headers"])
    assert item_id not in [item["id"] for item in listing.json()]


async def test_pantry_suggestions_require_meaningful_coverage(client, make_user):
    account = await make_user()
    for name, quantity, unit in [
        ("rice", 500, "g"),
        ("egg", 4, "piece"),
        ("tomato", 3, "piece"),
        ("onion", 1, "piece"),
        ("garlic", 3, "clove"),
        ("vegetable oil", 2, "tbsp"),
        ("soy sauce", 1, "tbsp"),
        ("green chilli", 1, "piece"),
        ("coriander", 2, "tbsp"),
        ("salt", 1, "tsp"),
    ]:
        await client.post(
            "/api/v1/pantry/items",
            json={"name": name, "quantity": quantity, "unit": unit},
            headers=account["headers"],
        )
    response = await client.get("/api/v1/pantry/suggestions", headers=account["headers"])
    assert response.status_code == 200
    items = response.json()
    assert items
    top = items[0]
    assert top["coverage"] >= 0.5
    assert top["recipe"]["name"] == "Tomato Egg Fried Rice"
    assert top["matched_ingredients"]

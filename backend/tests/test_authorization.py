"""Cross-tenant isolation: one account must never read or mutate another's data."""

from __future__ import annotations

PASSWORD = "saffron123"


async def _pantry_item(client, headers, name="tomato"):
    response = await client.post(
        "/api/v1/pantry/items",
        json={"name": name, "quantity": 3, "unit": "piece"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def test_pantry_items_are_scoped_per_user(client, make_user):
    alice = await make_user()
    bob = await make_user()
    item_id = await _pantry_item(client, alice["headers"])

    bob_list = await client.get("/api/v1/pantry/items", headers=bob["headers"])
    assert bob_list.json() == []

    steal = await client.put(
        f"/api/v1/pantry/items/{item_id}", json={"quantity": 99}, headers=bob["headers"]
    )
    assert steal.status_code == 404
    assert steal.json()["error"]["code"] == "not_found"

    delete = await client.delete(f"/api/v1/pantry/items/{item_id}", headers=bob["headers"])
    assert delete.status_code == 404


async def test_meal_plans_are_scoped_per_user(client, make_user):
    alice = await make_user()
    bob = await make_user()
    created = await client.post(
        "/api/v1/meal-plans",
        json={"start_date": "2026-03-02", "days": 2, "meal_types": ["lunch"]},
        headers=alice["headers"],
    )
    assert created.status_code == 201, created.text
    plan = created.json()
    assert len(plan["items"]) >= 1

    peek = await client.get(f"/api/v1/meal-plans/{plan['id']}", headers=bob["headers"])
    assert peek.status_code == 404

    item_id = plan["items"][0]["id"]
    mutate = await client.put(
        f"/api/v1/meal-plans/{plan['id']}/items/{item_id}",
        json={"servings": 4},
        headers=bob["headers"],
    )
    assert mutate.status_code == 404


async def test_grocery_items_are_scoped_per_user(client, make_user):
    alice = await make_user()
    bob = await make_user()
    created = await client.post(
        "/api/v1/grocery-lists", json={"name": "Alice list"}, headers=alice["headers"]
    )
    assert created.status_code == 201
    list_id = created.json()["id"]
    added = await client.post(
        f"/api/v1/grocery-lists/{list_id}/items",
        json={"name": "spinach", "quantity": 2, "unit": "cup"},
        headers=alice["headers"],
    )
    assert added.status_code == 201
    groups = added.json()["groups"]
    item_id = next(iter(groups.values()))[0]["id"]

    steal = await client.put(
        f"/api/v1/grocery-lists/{list_id}/items/{item_id}",
        json={"is_purchased": True},
        headers=bob["headers"],
    )
    assert steal.status_code == 404

    bob_lists = await client.get("/api/v1/grocery-lists", headers=bob["headers"])
    assert bob_lists.json() == []


async def test_conversations_are_scoped_per_user(session_factory, client, make_user):
    alice = await make_user()
    bob = await make_user()
    from app.repositories import chat as chat_repo

    async with session_factory() as session:
        import uuid as uuid_module

        from app.repositories import users as users_repo

        alice_user = await users_repo.by_id(session, uuid_module.UUID(alice["id"]))
        conversation = await chat_repo.create(session, alice_user.id, title="Secret")
        await session.commit()
        conversation_id = str(conversation.id)

    response = await client.get(
        f"/api/v1/chat/conversations/{conversation_id}", headers=bob["headers"]
    )
    assert response.status_code == 404


async def test_account_deletion_requires_password(client, make_user):
    account = await make_user()
    wrong = await client.request(
        "DELETE",
        "/api/v1/users/me",
        json={"password": "nope-nope-1"},
        headers=account["headers"],
    )
    assert wrong.status_code == 401

    ok = await client.request(
        "DELETE",
        "/api/v1/users/me",
        json={"password": account["password"]},
        headers=account["headers"],
    )
    assert ok.status_code == 204

    after = await client.get("/api/v1/users/me", headers=account["headers"])
    assert after.status_code == 401

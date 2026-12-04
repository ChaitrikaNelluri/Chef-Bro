"""Chef chat: configuration guard, tool loop, streaming frames and persistence."""

from __future__ import annotations

import json

from app.ai.provider import ToolCall


async def test_chat_returns_503_when_ai_is_not_configured(client, make_user):
    account = await make_user()
    response = await client.post(
        "/api/v1/chat/messages", json={"message": "What can I cook?"}, headers=account["headers"]
    )
    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "ai_not_configured"
    assert "OPENAI_API_KEY" in body["error"]["message"] or "AI_PROVIDER" in body["error"]["message"]


async def test_message_is_persisted_with_conversation(client, make_user, monkeypatch, ai_enabled, fake_provider):
    provider = fake_provider("Here is a quick tomato rice plan.")
    monkeypatch.setattr("app.ai.chef.agent.build_provider", lambda: provider)

    account = await make_user()
    response = await client.post(
        "/api/v1/chat/messages",
        json={"message": "Bro, I have rice and tomato. What can I make?"},
        headers=account["headers"],
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["message"]["content"].startswith("Here is a quick")
    conversation_id = body["conversation_id"]
    assert body["suggested_followups"]

    detail = await client.get(
        f"/api/v1/chat/conversations/{conversation_id}", headers=account["headers"]
    )
    assert detail.status_code == 200
    messages = detail.json()["messages"]
    assert [row["role"] for row in messages] == ["user", "assistant"]
    assert detail.json()["title"].startswith("Bro, I have rice")

    listing = await client.get("/api/v1/chat/conversations", headers=account["headers"])
    assert conversation_id in [item["id"] for item in listing.json()["items"]]


async def test_tool_loop_grounds_the_answer(client, make_user, monkeypatch, ai_enabled):
    from tests.conftest import FakeProvider

    provider = FakeProvider(
        [
            {
                "text": "",
                "tool_calls": [
                    ToolCall(
                        id="call_1",
                        name="search_recipes",
                        arguments=json.dumps({"ingredients": ["rice", "tomato", "egg"]}),
                    )
                ],
            },
            {"text": "Try tomato egg fried rice — you have everything for it."},
        ]
    )
    monkeypatch.setattr("app.ai.chef.agent.build_provider", lambda: provider)

    account = await make_user()
    response = await client.post(
        "/api/v1/chat/messages",
        json={"message": "rice, tomato, egg — what now?"},
        headers=account["headers"],
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["message"]["tool_calls"] == [{"name": "search_recipes", "status": "ok"}]
    assert "tomato egg fried rice" in body["message"]["content"].lower()

    # The second model call must include the tool result, not the raw database.
    second_call = provider.seen[1]
    tool_messages = [message for message in second_call if message.role == "tool"]
    assert tool_messages
    payload = json.loads(tool_messages[0].content)
    assert any("Tomato Egg Fried Rice" == item["name"] for item in payload["recipes"])


async def test_allergy_is_enforced_inside_the_tool(client, make_user, monkeypatch, ai_enabled):
    from tests.conftest import FakeProvider

    provider = FakeProvider(
        [
            {
                "text": "",
                "tool_calls": [
                    ToolCall(
                        id="call_1",
                        name="search_recipes",
                        arguments=json.dumps({"ingredients": ["pasta", "peanut"], "limit": 5}),
                    )
                ],
            },
            {"text": "You have pasta — here are nut-free options."},
        ]
    )
    monkeypatch.setattr("app.ai.chef.agent.build_provider", lambda: provider)

    account = await make_user()
    await client.post(
        "/api/v1/users/me/allergies",
        json={"ingredient_name": "peanut", "severity": "strict"},
        headers=account["headers"],
    )
    response = await client.post(
        "/api/v1/chat/messages",
        json={"message": "pasta and peanuts, ideas?"},
        headers=account["headers"],
    )
    assert response.status_code == 200
    tool_payload = json.loads(provider.seen[1][-1].content)
    names = [item["name"] for item in tool_payload["recipes"]]
    assert "Peanut Sesame Noodles" not in names
    assert "Peanut Sesame Noodles" in tool_payload["blocked_by_allergy"]


async def test_streaming_emits_frames_and_saves_message(client, make_user, monkeypatch, ai_enabled, fake_provider):
    provider = fake_provider("Fold the eggs in last.")
    monkeypatch.setattr("app.ai.chef.agent.build_provider", lambda: provider)

    account = await make_user()
    async with client.stream(
        "POST",
        "/api/v1/chat/stream",
        json={"message": "When do I add the eggs?"},
        headers=account["headers"],
    ) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        raw = "".join([chunk async for chunk in response.aiter_text()])

    assert "event: start" in raw
    assert "event: token" in raw
    assert "event: done" in raw
    done_line = [line for line in raw.splitlines() if line.startswith("data:") and '"event": "done"' in line]
    assert done_line
    payload = json.loads(done_line[-1][len("data: ") :])
    assert payload["message"]["content"].strip() == "Fold the eggs in last."

    detail = await client.get(
        f"/api/v1/chat/conversations/{payload['conversation_id']}", headers=account["headers"]
    )
    assert len(detail.json()["messages"]) == 2


async def test_conversation_can_be_renamed_and_deleted(client, make_user, monkeypatch, ai_enabled, fake_provider):
    provider = fake_provider("Sure.")
    monkeypatch.setattr("app.ai.chef.agent.build_provider", lambda: provider)
    account = await make_user()
    created = await client.post(
        "/api/v1/chat/messages", json={"message": "hello"}, headers=account["headers"]
    )
    conversation_id = created.json()["conversation_id"]

    renamed = await client.patch(
        f"/api/v1/chat/conversations/{conversation_id}",
        json={"title": "Dinner ideas"},
        headers=account["headers"],
    )
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Dinner ideas"

    deleted = await client.delete(
        f"/api/v1/chat/conversations/{conversation_id}", headers=account["headers"]
    )
    assert deleted.status_code == 204
    gone = await client.get(
        f"/api/v1/chat/conversations/{conversation_id}", headers=account["headers"]
    )
    assert gone.status_code == 404


async def test_suggestions_endpoint(client, make_user):
    account = await make_user()
    response = await client.get("/api/v1/chat/suggestions", headers=account["headers"])
    assert response.status_code == 200
    assert len(response.json()["suggestions"]) >= 3

from __future__ import annotations

import pytest

REGISTER = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"
REFRESH = "/api/v1/auth/refresh"


async def test_register_returns_tokens_and_is_idempotent_guarded(client):
    payload = {"email": "riya@example.com", "password": "saffron123", "display_name": "Riya"}
    first = await client.post(REGISTER, json=payload)
    assert first.status_code == 201
    body = first.json()
    assert body["user"]["email"] == "riya@example.com"
    assert body["tokens"]["access_token"]
    assert body["tokens"]["refresh_token"]
    # no password material may ever be serialised
    assert "password" not in first.text.lower()

    duplicate = await client.post(REGISTER, json=payload)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "conflict"


async def test_register_validates_password_length(client):
    response = await client.post(
        REGISTER, json={"email": "short@example.com", "password": "abc"}
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


async def test_login_rejects_bad_credentials_and_unknown_email(client, make_user):
    account = await make_user()
    bad = await client.post(LOGIN, json={"email": account["email"], "password": "wrongpass1"})
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "invalid_credentials"

    unknown = await client.post(
        LOGIN, json={"email": "nobody@example.com", "password": "whatever1"}
    )
    assert unknown.status_code == 401
    assert unknown.json()["error"]["code"] == "invalid_credentials"


async def test_me_requires_token(client, make_user):
    account = await make_user()
    unauthorized = await client.get("/api/v1/users/me")
    assert unauthorized.status_code == 401
    ok = await client.get("/api/v1/users/me", headers=account["headers"])
    assert ok.status_code == 200
    assert ok.json()["email"] == account["email"]
    assert ok.json()["profile"]["display_name"] == "Test Cook"


async def test_refresh_rotates_and_detects_reuse(client, make_user):
    account = await make_user()
    refreshed = await client.post(REFRESH, json={"refresh_token": account["refresh"]})
    assert refreshed.status_code == 200
    new_refresh = refreshed.json()["refresh_token"]
    assert new_refresh != account["refresh"]

    # Replaying the old token is a theft signal: it fails and kills the family.
    replay = await client.post(REFRESH, json={"refresh_token": account["refresh"]})
    assert replay.status_code == 401

    after_family_revoked = await client.post(REFRESH, json={"refresh_token": new_refresh})
    assert after_family_revoked.status_code == 401


async def test_logout_all_devices_invalidates_access_token(client, make_user):
    account = await make_user()
    logout = await client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": account["refresh"], "all_devices": True},
        headers=account["headers"],
    )
    assert logout.status_code == 204
    after = await client.get("/api/v1/users/me", headers=account["headers"])
    assert after.status_code == 401


async def test_forgot_password_does_not_reveal_accounts(client, make_user):
    account = await make_user()
    known = await client.post("/api/v1/auth/forgot-password", json={"email": account["email"]})
    unknown = await client.post("/api/v1/auth/forgot-password", json={"email": "ghost@example.com"})
    assert known.status_code == 202
    assert unknown.status_code == 202
    # No mail provider is configured in tests, and the API says so instead of pretending.
    assert known.json()["delivery_configured"] is False


async def test_reset_password_with_invalid_token_is_rejected(client):
    response = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": "x" * 40, "new_password": "brandnew123"},
    )
    assert response.status_code == 422


@pytest.mark.parametrize(
    "path,method",
    [
        ("/api/v1/users/me", "get"),
        ("/api/v1/pantry/items", "get"),
        ("/api/v1/meal-plans", "get"),
        ("/api/v1/grocery-lists", "get"),
        ("/api/v1/chat/conversations", "get"),
    ],
)
async def test_protected_endpoints_require_authentication(client, path, method):
    response = await getattr(client, method)(path)
    assert response.status_code == 401

"""Firebase Cloud Messaging (HTTP v1).

Configured: mints an OAuth2 access token from the service-account JSON and posts to the FCM v1
endpoint. Not configured: returns `delivered=False, reason="fcm_not_configured"` — the caller
records the notification as `outbox`. Nothing is ever reported as delivered when it was not.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path

import httpx
import jwt

from app.core.config import settings

logger = logging.getLogger("chefbro.fcm")

SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
INVALID_TOKEN_MARKERS = ("UNREGISTERED", "INVALID_ARGUMENT", "NOT_FOUND")


@dataclass
class DeliveryResult:
    delivered: bool
    reason: str | None = None
    invalid_tokens: list[str] | None = None
    delivered_count: int = 0


def configured() -> bool:
    return bool(settings.fcm_credentials_file and Path(settings.fcm_credentials_file).exists())


def _load_credentials() -> dict | None:
    if not configured():
        return None
    try:
        return json.loads(Path(settings.fcm_credentials_file).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        logger.error("fcm_credentials_unreadable path=%s", settings.fcm_credentials_file)
        return None


async def _access_token(credentials: dict) -> str:
    now = int(time.time())
    assertion = jwt.encode(
        {
            "iss": credentials["client_email"],
            "scope": SCOPE,
            "aud": credentials.get("token_uri", "https://oauth2.googleapis.com/token"),
            "iat": now,
            "exp": now + 3600,
        },
        credentials["private_key"],
        algorithm="RS256",
    )
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.post(
            credentials.get("token_uri", "https://oauth2.googleapis.com/token"),
            data={
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": assertion,
            },
        )
    response.raise_for_status()
    return response.json()["access_token"]


async def send_push(
    tokens: list[str],
    *,
    title: str,
    body: str,
    data: dict | None = None,
) -> DeliveryResult:
    if not tokens:
        return DeliveryResult(False, "no_device_tokens")
    credentials = _load_credentials()
    project_id = settings.fcm_project_id or (credentials or {}).get("project_id")
    if credentials is None or not project_id:
        return DeliveryResult(False, "fcm_not_configured")

    try:
        access_token = await _access_token(credentials)
    except Exception as exc:  # network / key problems
        logger.warning("fcm_token_mint_failed error=%s", exc.__class__.__name__)
        return DeliveryResult(False, "fcm_auth_failed")

    delivered = 0
    invalid: list[str] = []
    async with httpx.AsyncClient(timeout=15) as client:
        for token in tokens:
            payload = {
                "message": {
                    "token": token,
                    "notification": {"title": title, "body": body},
                    "data": {key: str(value) for key, value in (data or {}).items()},
                }
            }
            try:
                response = await client.post(
                    f"https://fcm.googleapis.com/v1/projects/{project_id}/messages:send",
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
            except httpx.HTTPError:
                continue
            if response.status_code == 200:
                delivered += 1
                continue
            detail = response.text.upper()
            if response.status_code in {400, 403, 404} and any(
                marker in detail for marker in INVALID_TOKEN_MARKERS
            ):
                invalid.append(token)

    if delivered:
        return DeliveryResult(True, None, invalid, delivered)
    if invalid:
        return DeliveryResult(False, "invalid_device_tokens", invalid, 0)
    return DeliveryResult(False, "fcm_send_failed")

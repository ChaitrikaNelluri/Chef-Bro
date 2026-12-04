"""Email delivery abstraction.

No provider is configured in this environment, so `deliver_password_reset` reports
`delivery_configured=False` and the caller returns that flag to the client instead of pretending
an email was sent. Wire a provider (Resend/SES/Postmark) here — the interface is deliberately
tiny so swapping it does not touch auth logic.
"""

from __future__ import annotations

import logging

from app.core.config import settings

logger = logging.getLogger("chefbro.email")


def delivery_configured() -> bool:
    return False


def deliver_password_reset(email: str, token: str) -> bool:
    """Return True only if a real message was handed to a provider."""
    reset_url = f"{settings.public_api_url}/reset-password?token={token}"
    if not delivery_configured():
        if not settings.is_production:
            # Development affordance only: the token is logged, never returned over HTTP.
            logger.warning("password_reset_not_delivered email=%s url=%s", email, reset_url)
        else:
            logger.error("password_reset_not_delivered_no_provider email=%s", email)
        return False
    return False

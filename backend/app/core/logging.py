"""Structured logging.

One JSON object per line with the request id attached, so logs can be filtered by request.
Bodies of auth and chat requests are never logged (see SECURITY.md).
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime

from app.core.config import settings

RESERVED = set(vars(logging.LogRecord("", 0, "", 0, "", (), None)).keys()) | {"asctime", "message"}


def extra_fields(**fields: object) -> dict:
    """Build a logging `extra` dict that can never collide with LogRecord attributes.

    `extra={"created": ...}` raises KeyError inside logging itself (LogRecord has a `created`
    timestamp), which turns a harmless log line into a failed job. Colliding keys are nested under
    `fields` instead of being dropped.
    """
    safe: dict = {}
    nested: dict = {}
    for key, value in fields.items():
        if key in RESERVED or not key.isidentifier():
            nested[key] = value
        else:
            safe[key] = value
    if nested:
        safe["fields"] = nested
    return safe


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict = {
            "ts": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key, value in vars(record).items():
            if key not in RESERVED and not key.startswith("_"):
                try:
                    json.dumps(value)
                    payload[key] = value
                except (TypeError, ValueError):
                    payload[key] = str(value)
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


class HumanFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        base = f"{self.formatTime(record, '%H:%M:%S')} {record.levelname:7} {record.name}: "
        message = record.getMessage()
        extra = {
            k: v
            for k, v in vars(record).items()
            if k not in RESERVED and not k.startswith("_")
        }
        if extra:
            message += " " + json.dumps(extra, default=str)
        if record.exc_info:
            message += "\n" + self.formatException(record.exc_info)
        return base + message


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter() if settings.is_production else HumanFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.INFO)
    for noisy in ("uvicorn.access", "sqlalchemy.engine.Engine", "httpx"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

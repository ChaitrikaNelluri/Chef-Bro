"""FastAPI application factory and process lifecycle."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.db import Base, SessionLocal, dispose_engine, engine
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging, extra_fields
from app.core.rate_limit import RateLimitMiddleware

logger = logging.getLogger("chefbro")
_scheduler_task: asyncio.Task | None = None


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if settings.is_production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


async def _scheduler_loop() -> None:
    """In-process scheduler for deployments without Celery beat (single worker only)."""
    from app.notifications.scheduler import run_once

    while True:
        try:
            async with SessionLocal() as session:
                stats = await run_once(session)
                if stats.get("sent") or stats.get("outbox"):
                    logger.info("notification_tick", extra=extra_fields(**stats))
        except asyncio.CancelledError:  # pragma: no cover
            raise
        except Exception:
            logger.exception("notification_tick_failed")
        await asyncio.sleep(settings.notification_tick_seconds)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _scheduler_task
    configure_logging()
    settings.upload_path.mkdir(parents=True, exist_ok=True)

    if settings.is_sqlite:
        # Developer convenience only: production uses `alembic upgrade head`.
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    if not settings.redis_enabled and settings.app_env != "production":
        _scheduler_task = asyncio.create_task(_scheduler_loop())
        logger.info("inline_notification_scheduler_started")

    if not settings.ai_enabled:
        logger.warning(
            "ai_disabled",
            extra={"hint": "Set AI_PROVIDER + key to enable the chef chat, generation and vision."},
        )

    yield

    if _scheduler_task is not None:
        _scheduler_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await _scheduler_task
    await dispose_engine()


def create_app() -> FastAPI:
    app = FastAPI(
        title="Chef Bro API",
        version="0.1.0",
        description=(
            "AI personal chef, smart kitchen and nutrition assistant. "
            "All user data is scoped to the authenticated account."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID", "X-RateLimit-Limit", "X-RateLimit-Remaining"],
        max_age=600,
    )
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(RateLimitMiddleware)

    register_error_handlers(app)
    app.include_router(api_router, prefix=settings.api_v1_prefix)

    @app.get("/healthz", tags=["system"], summary="Liveness probe")
    async def healthz() -> dict:
        return {"status": "ok", "service": "chef-bro-api", "version": "0.1.0"}

    @app.get("/readyz", tags=["system"], summary="Readiness probe")
    async def readyz() -> JSONResponse:
        checks: dict[str, str] = {}
        healthy = True
        try:
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
            checks["database"] = "ok"
        except Exception:
            checks["database"] = "unavailable"
            healthy = False

        if settings.redis_enabled:
            try:
                from redis.asyncio import Redis

                client = Redis.from_url(settings.redis_url)
                await client.ping()
                await client.aclose()
                checks["redis"] = "ok"
            except Exception:
                checks["redis"] = "unavailable"

        checks["ai"] = "configured" if settings.ai_enabled else "not_configured"
        return JSONResponse(
            status_code=200 if healthy else 503,
            content={"status": "ok" if healthy else "degraded", "checks": checks},
        )

    @app.get("/", include_in_schema=False)
    async def root() -> dict:
        return {
            "name": "Chef Bro API",
            "tagline": "Your Kitchen. Your Buddy. Your Chef.",
            "docs": "/docs",
            "api": settings.api_v1_prefix,
        }

    return app


app = create_app()

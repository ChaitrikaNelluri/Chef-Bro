"""Celery application.

Used in deployments that run a worker + beat instead of the in-process scheduler. Tasks are thin
wrappers: the logic lives in `app.notifications.scheduler` so both paths behave identically.
"""

from __future__ import annotations

import asyncio
import logging

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

logger = logging.getLogger("chefbro.worker")

celery_app = Celery(
    "chefbro",
    broker=settings.redis_url or "memory://",
    backend=settings.redis_url or None,
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_max_tasks_per_child=200,
    beat_schedule={
        "notification-tick": {
            "task": "chefbro.notifications.tick",
            "schedule": float(settings.notification_tick_seconds),
        },
        "purge-deleted-accounts": {
            "task": "chefbro.users.purge_deleted",
            "schedule": crontab(hour=3, minute=15),
        },
    },
)


@celery_app.task(name="chefbro.notifications.tick")
def notification_tick() -> dict:
    from app.core.db import SessionLocal
    from app.notifications.scheduler import run_once

    async def _run() -> dict:
        async with SessionLocal() as session:
            return await run_once(session)

    return asyncio.run(_run())


@celery_app.task(name="chefbro.users.purge_deleted")
def purge_deleted_accounts() -> int:
    from app.core.db import SessionLocal
    from app.services.users import purge_deleted_users

    async def _run() -> int:
        async with SessionLocal() as session:
            return await purge_deleted_users(session)

    return asyncio.run(_run())


@celery_app.task(name="chefbro.knowledge.ingest")
def ingest_knowledge() -> dict:
    from app.ai.rag.ingest import ingest_directory
    from app.core.db import SessionLocal

    async def _run() -> dict:
        async with SessionLocal() as session:
            report = await ingest_directory(session)
            return report.as_dict()

    return asyncio.run(_run())

"""Celery tasks for email OAuth token refresh and scheduled/manual Gmail sync."""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.row_security import scoped_maker, workspace_makers
from app.models.email_ingestion import EmailIngestionConfig, EmailIngestionRun
from app.services import email_ingestion_service, email_oauth_service
from app.worker import celery_app

logger = logging.getLogger(__name__)


def _make_session_maker() -> tuple:
    settings = get_settings()
    engine = create_async_engine(settings.database_url, echo=False)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    return engine, maker


@celery_app.task(name="app.tasks.email_ingestion_tasks.refresh_expiring_email_tokens")
def refresh_expiring_email_tokens() -> dict[str, int]:
    async def _run() -> int:
        engine, maker = _make_session_maker()
        try:
            total = 0
            for ws_maker in await workspace_makers(maker):
                async with ws_maker() as session:
                    total += await email_oauth_service.refresh_expiring_tokens(session, within_minutes=15)
            return total
        finally:
            await engine.dispose()

    count = asyncio.run(_run())
    return {"refreshed": count}


@celery_app.task(name="app.tasks.email_ingestion_tasks.run_workspace_email_sync")
def run_workspace_email_sync(workspace_id: str, run_id: str | None = None, trigger: str = "manual") -> dict:
    async def _run() -> dict:
        engine, maker = _make_session_maker()
        try:
            ws_uuid = uuid.UUID(workspace_id)
            run_uuid = uuid.UUID(run_id) if run_id else None
            ws_maker = scoped_maker(maker, ws_uuid)
            async with ws_maker() as session:
                run = await email_ingestion_service.sync_workspace_emails(
                    session=session,
                    workspace_id=ws_uuid,
                    trigger=trigger,
                    run_id=run_uuid,
                )
                return {"run_id": str(run.id), "status": run.status}
        finally:
            await engine.dispose()

    return asyncio.run(_run())


@celery_app.task(name="app.tasks.email_ingestion_tasks.sync_due_email_ingestion")
def sync_due_email_ingestion() -> dict[str, int]:
    async def _run() -> int:
        engine, maker = _make_session_maker()
        try:
            now = datetime.now(timezone.utc)
            dispatched = 0
            for ws_maker in await workspace_makers(maker):
                async with ws_maker() as session:
                    res = await session.execute(
                        select(EmailIngestionConfig.workspace_id).where(
                            or_(
                                EmailIngestionConfig.manual_requested_at.is_not(None),
                                (EmailIngestionConfig.is_enabled.is_(True))
                                & (
                                    EmailIngestionConfig.next_run_at.is_(None)
                                    | (EmailIngestionConfig.next_run_at <= now)
                                ),
                            )
                        )
                    )
                    workspace_ids = list(res.scalars().all())

                for ws_id in workspace_ids:
                    async with ws_maker() as session:
                        active_res = await session.execute(
                            select(EmailIngestionRun.id).where(
                                EmailIngestionRun.workspace_id == ws_id,
                                EmailIngestionRun.status.in_(("queued", "running")),
                            ).limit(1)
                        )
                        if active_res.scalar_one_or_none() is not None:
                            continue
                    run_workspace_email_sync.delay(str(ws_id), None, "scheduled")
                    dispatched += 1
            return dispatched
        finally:
            await engine.dispose()

    dispatched = asyncio.run(_run())
    return {"dispatched": dispatched}

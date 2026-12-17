"""API routes for Gmail OAuth, sender allowlist, config, runs, and quarantine."""
from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_async_session
from app.core.module_gate import require_module, require_module_write
from app.core.workspace_context import WorkspaceContext
from app.schemas.email_ingestion import (
    AllowedSenderCreate,
    AllowedSenderRead,
    AllowedSenderUpdate,
    Apply19CategoriesResponse,
    BackfillRequest,
    BackfillResponse,
    EmailIngestionConfigRead,
    EmailIngestionConfigUpdate,
    EmailIngestionRunRead,
    GmailAuthorizeResponse,
    GmailStatusRead,
    ParserInfoRead,
    QuarantinedEmailRead,
    ResolveQuarantineRequest,
    ResolveReviewTxRequest,
    ResolveReviewTxResponse,
    ReviewInboxCountResponse,
    ReviewInboxResponse,
    ReviewUndoRequest,
    ReviewUndoResponse,
    TriggerResponse,
)
from app.services import (
    categorization_service,
    category_seed_19,
    email_ingestion_service,
    email_oauth_service,
)
from app.services.email_parsers import list_available_parsers
from app.services.module_service import ModuleId

router = APIRouter(prefix="/api/email-ingestion", tags=["email-ingestion"])


@router.get("/gmail/status", response_model=GmailStatusRead)
async def get_gmail_status(
    ctx: WorkspaceContext = Depends(require_module(ModuleId.EMAIL_INGESTION)),
    session: AsyncSession = Depends(get_async_session),
):
    return await email_oauth_service.get_status(session, ctx.id)


@router.get("/gmail/authorize", response_model=GmailAuthorizeResponse)
async def get_gmail_authorize_url(
    ctx: WorkspaceContext = Depends(require_module_write(ModuleId.EMAIL_INGESTION)),
):
    url = email_oauth_service.get_authorize_url(user_id=ctx.user.id, workspace_id=ctx.id)
    return GmailAuthorizeResponse(authorize_url=url)


@router.get("/gmail/callback", include_in_schema=True)
async def gmail_oauth_callback(
    code: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    error: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_async_session),
):
    redirect_url = await email_oauth_service.handle_callback(
        session=session, code=code, state=state, error=error
    )
    return RedirectResponse(url=redirect_url, status_code=status.HTTP_302_FOUND)


@router.post("/gmail/disconnect", status_code=status.HTTP_204_NO_CONTENT)
async def disconnect_gmail(
    ctx: WorkspaceContext = Depends(require_module_write(ModuleId.EMAIL_INGESTION)),
    session: AsyncSession = Depends(get_async_session),
):
    await email_oauth_service.disconnect(session, ctx.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/parsers", response_model=list[ParserInfoRead])
async def list_parsers(
    ctx: WorkspaceContext = Depends(require_module(ModuleId.EMAIL_INGESTION)),
):
    return list_available_parsers()


@router.get("/allowed-senders", response_model=list[AllowedSenderRead])
async def list_allowed_senders(
    ctx: WorkspaceContext = Depends(require_module(ModuleId.EMAIL_INGESTION)),
    session: AsyncSession = Depends(get_async_session),
):
    return await email_ingestion_service.list_allowed_senders(session, ctx.id)


@router.post(
    "/allowed-senders",
    response_model=AllowedSenderRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_allowed_sender(
    data: AllowedSenderCreate,
    ctx: WorkspaceContext = Depends(require_module_write(ModuleId.EMAIL_INGESTION)),
    session: AsyncSession = Depends(get_async_session),
):
    return await email_ingestion_service.create_allowed_sender(session, ctx.id, data)


@router.patch("/allowed-senders/{sender_id}", response_model=AllowedSenderRead)
async def update_allowed_sender(
    sender_id: uuid.UUID,
    data: AllowedSenderUpdate,
    ctx: WorkspaceContext = Depends(require_module_write(ModuleId.EMAIL_INGESTION)),
    session: AsyncSession = Depends(get_async_session),
):
    return await email_ingestion_service.update_allowed_sender(session, ctx.id, sender_id, data)


@router.delete("/allowed-senders/{sender_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_allowed_sender(
    sender_id: uuid.UUID,
    ctx: WorkspaceContext = Depends(require_module_write(ModuleId.EMAIL_INGESTION)),
    session: AsyncSession = Depends(get_async_session),
):
    await email_ingestion_service.delete_allowed_sender(session, ctx.id, sender_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/config", response_model=EmailIngestionConfigRead)
async def get_config(
    ctx: WorkspaceContext = Depends(require_module(ModuleId.EMAIL_INGESTION)),
    session: AsyncSession = Depends(get_async_session),
):
    return await email_ingestion_service.get_or_create_config(session, ctx.id)


@router.patch("/config", response_model=EmailIngestionConfigRead)
async def update_config(
    data: EmailIngestionConfigUpdate,
    ctx: WorkspaceContext = Depends(require_module_write(ModuleId.EMAIL_INGESTION)),
    session: AsyncSession = Depends(get_async_session),
):
    return await email_ingestion_service.update_config(session, ctx.id, data)


@router.post("/trigger", response_model=TriggerResponse)
async def trigger_sync(
    ctx: WorkspaceContext = Depends(require_module_write(ModuleId.EMAIL_INGESTION)),
    session: AsyncSession = Depends(get_async_session),
):
    queued, run = await email_ingestion_service.request_manual_trigger(session, ctx.id)
    return TriggerResponse(queued=queued, run=EmailIngestionRunRead.model_validate(run))


@router.get("/runs", response_model=list[EmailIngestionRunRead])
async def list_runs(
    limit: int = Query(default=50, ge=1, le=200),
    ctx: WorkspaceContext = Depends(require_module(ModuleId.EMAIL_INGESTION)),
    session: AsyncSession = Depends(get_async_session),
):
    return await email_ingestion_service.list_runs(session, ctx.id, limit=limit)


@router.get("/quarantine", response_model=list[QuarantinedEmailRead])
async def list_quarantine(
    include_resolved: bool = Query(default=False),
    ctx: WorkspaceContext = Depends(require_module(ModuleId.EMAIL_INGESTION)),
    session: AsyncSession = Depends(get_async_session),
):
    return await email_ingestion_service.list_quarantined(
        session, ctx.id, include_resolved=include_resolved
    )


@router.post("/quarantine/{quarantine_id}/resolve", response_model=QuarantinedEmailRead)
async def resolve_quarantine(
    quarantine_id: uuid.UUID,
    data: ResolveQuarantineRequest,
    ctx: WorkspaceContext = Depends(require_module_write(ModuleId.EMAIL_INGESTION)),
    session: AsyncSession = Depends(get_async_session),
):
    return await email_ingestion_service.resolve_quarantined(
        session=session,
        workspace_id=ctx.id,
        user_id=ctx.user.id,
        quarantine_id=quarantine_id,
        data=data,
    )


@router.post("/categories/apply-19", response_model=Apply19CategoriesResponse)
async def apply_19_categories(
    ctx: WorkspaceContext = Depends(require_module_write(ModuleId.EMAIL_INGESTION)),
    session: AsyncSession = Depends(get_async_session),
):
    return await category_seed_19.apply_19_category_set(
        session=session,
        workspace_id=ctx.id,
        user_id=ctx.user.id,
    )


@router.post("/categorization/backfill", response_model=BackfillResponse)
async def run_categorization_backfill(
    data: BackfillRequest,
    ctx: WorkspaceContext = Depends(require_module_write(ModuleId.EMAIL_INGESTION)),
    session: AsyncSession = Depends(get_async_session),
):
    return await categorization_service.backfill_categorization(
        session=session,
        workspace_id=ctx.id,
        user_id=ctx.user.id,
        apply=data.apply,
    )


@router.get("/review-inbox", response_model=ReviewInboxResponse)
async def get_review_inbox(
    kind: str = Query(default="all", pattern="^(all|tx|email)$"),
    reason: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(require_module(ModuleId.EMAIL_INGESTION)),
    session: AsyncSession = Depends(get_async_session),
):
    return await categorization_service.get_review_inbox(
        session=session,
        workspace_id=ctx.id,
        kind=kind,
        reason=reason,
        limit=limit,
        offset=offset,
    )


@router.get("/review-inbox/count", response_model=ReviewInboxCountResponse)
async def get_review_inbox_count(
    ctx: WorkspaceContext = Depends(require_module(ModuleId.EMAIL_INGESTION)),
    session: AsyncSession = Depends(get_async_session),
):
    return await categorization_service.get_review_inbox_counts(session, ctx.id)


@router.post("/review-inbox/{tx_id}/resolve", response_model=ResolveReviewTxResponse)
async def resolve_review_transaction(
    tx_id: uuid.UUID,
    data: ResolveReviewTxRequest,
    ctx: WorkspaceContext = Depends(require_module_write(ModuleId.EMAIL_INGESTION)),
    session: AsyncSession = Depends(get_async_session),
):
    return await categorization_service.resolve_review_transaction(
        session=session,
        workspace_id=ctx.id,
        user_id=ctx.user.id,
        tx_id=tx_id,
        category_id=data.category_id,
        remember_vendor=data.remember_vendor,
        not_spending=data.not_spending,
    )


@router.post("/review-inbox/undo", response_model=ReviewUndoResponse)
async def undo_review_batch(
    data: ReviewUndoRequest,
    ctx: WorkspaceContext = Depends(require_module_write(ModuleId.EMAIL_INGESTION)),
    session: AsyncSession = Depends(get_async_session),
):
    reverted = await categorization_service.undo_review_batch(
        session=session,
        workspace_id=ctx.id,
        user_id=ctx.user.id,
        batch_id=data.batch_id,
    )
    return ReviewUndoResponse(reverted_count=reverted)

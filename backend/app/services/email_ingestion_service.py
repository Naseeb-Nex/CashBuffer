"""Email ingestion service: allowlist, config, runs, quarantine, and Gmail sync."""
from __future__ import annotations

import asyncio
import base64
import logging
import re
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Optional

import httpx
from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.app_clock import app_today
from app.models.account import Account
from app.models.email_ingestion import (
    EmailAllowedSender,
    EmailIngestionConfig,
    EmailIngestionRun,
    QuarantinedEmail,
)
from app.models.transaction import Transaction
from app.models.workspace import WorkspaceMember
from app.schemas.email_ingestion import (
    AllowedSenderCreate,
    AllowedSenderUpdate,
    EmailIngestionConfigUpdate,
    ResolveQuarantineRequest,
)
from app.schemas.transaction import TransactionCreate
from app.services import email_oauth_service, transaction_service
from app.services.email_parsers import (
    extract_sender_address,
    get_parser_by_key,
    get_parser_for_sender,
    verify_sender_authentication,
)

logger = logging.getLogger(__name__)

GMAIL_MESSAGES_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
_SAFE_GMAIL_SENDER_RE = re.compile(
    r"^[a-z0-9][a-z0-9._%+-]{0,63}@[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$"
)
MAX_RUN_HISTORY = 200


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def build_allowed_senders_query(sender_addresses: list[str]) -> Optional[str]:
    terms: list[str] = []
    seen: set[str] = set()
    for raw_addr in sender_addresses:
        addr = raw_addr.strip().lower()
        if not addr or len(addr) > 254 or not _SAFE_GMAIL_SENDER_RE.match(addr):
            continue
        if addr not in seen:
            seen.add(addr)
            terms.append(f"from:{addr}")
    if not terms:
        return None
    return f"label:INBOX ({' OR '.join(terms)})"


def extract_mime_body(payload: dict[str, Any]) -> str:
    """Extract text/plain (preferred) or text/html body from a Gmail message payload."""
    if not payload:
        return ""
    mime_type = payload.get("mimeType", "")
    body_data = payload.get("body", {}).get("data")
    if mime_type == "text/plain" and body_data:
        try:
            return base64.urlsafe_b64decode(body_data.encode("utf-8")).decode("utf-8", errors="replace")
        except Exception:
            pass
    for part in payload.get("parts", []) or []:
        text = extract_mime_body(part)
        if text:
            return text
    if body_data:
        try:
            return base64.urlsafe_b64decode(body_data.encode("utf-8")).decode("utf-8", errors="replace")
        except Exception:
            pass
    return ""


# ---------------------------------------------------------------------------
# Allowed senders CRUD
# ---------------------------------------------------------------------------

async def list_allowed_senders(
    session: AsyncSession, workspace_id: uuid.UUID
) -> list[EmailAllowedSender]:
    res = await session.execute(
        select(EmailAllowedSender)
        .where(EmailAllowedSender.workspace_id == workspace_id)
        .order_by(EmailAllowedSender.created_at.desc())
    )
    return list(res.scalars().all())


async def create_allowed_sender(
    session: AsyncSession, workspace_id: uuid.UUID, data: AllowedSenderCreate
) -> EmailAllowedSender:
    addr = extract_sender_address(data.sender_address)
    if not _SAFE_GMAIL_SENDER_RE.match(addr):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid sender email address",
        )
    if get_parser_by_key(data.parser_key) is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unknown parser_key: {data.parser_key}",
        )

    existing = await session.execute(
        select(EmailAllowedSender).where(
            EmailAllowedSender.workspace_id == workspace_id,
            EmailAllowedSender.sender_address == addr,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Sender address is already in the allowlist",
        )

    row = EmailAllowedSender(
        workspace_id=workspace_id,
        sender_address=addr,
        parser_key=data.parser_key.strip(),
        label=data.label.strip() if data.label else None,
        is_active=data.is_active,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


async def update_allowed_sender(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    sender_id: uuid.UUID,
    data: AllowedSenderUpdate,
) -> EmailAllowedSender:
    res = await session.execute(
        select(EmailAllowedSender).where(
            EmailAllowedSender.id == sender_id,
            EmailAllowedSender.workspace_id == workspace_id,
        )
    )
    row = res.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Allowed sender not found")

    if data.parser_key is not None:
        if get_parser_by_key(data.parser_key) is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Unknown parser_key: {data.parser_key}",
            )
        row.parser_key = data.parser_key.strip()
    if data.label is not None:
        row.label = data.label.strip() or None
    if data.is_active is not None:
        row.is_active = data.is_active

    await session.commit()
    await session.refresh(row)
    return row


async def delete_allowed_sender(
    session: AsyncSession, workspace_id: uuid.UUID, sender_id: uuid.UUID
) -> None:
    res = await session.execute(
        select(EmailAllowedSender).where(
            EmailAllowedSender.id == sender_id,
            EmailAllowedSender.workspace_id == workspace_id,
        )
    )
    row = res.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Allowed sender not found")
    await session.delete(row)
    await session.commit()


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

async def get_or_create_config(
    session: AsyncSession, workspace_id: uuid.UUID
) -> EmailIngestionConfig:
    res = await session.execute(
        select(EmailIngestionConfig).where(EmailIngestionConfig.workspace_id == workspace_id)
    )
    config = res.scalar_one_or_none()
    if config is None:
        config = EmailIngestionConfig(
            workspace_id=workspace_id,
            is_enabled=False,
            interval_minutes=60,
            backfill_window_days=30,
        )
        session.add(config)
        await session.commit()
        await session.refresh(config)
    return config


async def update_config(
    session: AsyncSession, workspace_id: uuid.UUID, data: EmailIngestionConfigUpdate
) -> EmailIngestionConfig:
    config = await get_or_create_config(session, workspace_id)

    if data.default_account_id is not None:
        acct = await session.execute(
            select(Account).where(
                Account.id == data.default_account_id,
                Account.workspace_id == workspace_id,
            )
        )
        if not acct.scalar_one_or_none():
            raise HTTPException(status_code=404, detail="Account not found")
        config.default_account_id = data.default_account_id

    if data.interval_minutes is not None:
        config.interval_minutes = data.interval_minutes
    if data.backfill_window_days is not None:
        config.backfill_window_days = data.backfill_window_days
    if data.is_enabled is not None:
        config.is_enabled = data.is_enabled
        if data.is_enabled:
            config.next_run_at = _utcnow() + timedelta(minutes=config.interval_minutes)
        else:
            config.next_run_at = None
    elif data.interval_minutes is not None and config.is_enabled:
        config.next_run_at = _utcnow() + timedelta(minutes=config.interval_minutes)

    config.updated_at = _utcnow()
    await session.commit()
    await session.refresh(config)
    return config


# ---------------------------------------------------------------------------
# Runs & Quarantine
# ---------------------------------------------------------------------------

async def list_runs(
    session: AsyncSession, workspace_id: uuid.UUID, limit: int = 50
) -> list[EmailIngestionRun]:
    res = await session.execute(
        select(EmailIngestionRun)
        .where(EmailIngestionRun.workspace_id == workspace_id)
        .order_by(EmailIngestionRun.started_at.desc())
        .limit(min(limit, MAX_RUN_HISTORY))
    )
    return list(res.scalars().all())


async def _prune_runs(session: AsyncSession, workspace_id: uuid.UUID) -> None:
    keep_ids_res = await session.execute(
        select(EmailIngestionRun.id)
        .where(EmailIngestionRun.workspace_id == workspace_id)
        .order_by(EmailIngestionRun.started_at.desc())
        .limit(MAX_RUN_HISTORY)
    )
    keep_ids = list(keep_ids_res.scalars().all())
    if len(keep_ids) < MAX_RUN_HISTORY:
        return
    await session.execute(
        delete(EmailIngestionRun).where(
            EmailIngestionRun.workspace_id == workspace_id,
            EmailIngestionRun.id.notin_(keep_ids),
        )
    )


async def list_quarantined(
    session: AsyncSession, workspace_id: uuid.UUID, include_resolved: bool = False
) -> list[QuarantinedEmail]:
    stmt = select(QuarantinedEmail).where(QuarantinedEmail.workspace_id == workspace_id)
    if not include_resolved:
        stmt = stmt.where(QuarantinedEmail.resolved.is_(False))
    stmt = stmt.order_by(QuarantinedEmail.created_at.desc()).limit(200)
    res = await session.execute(stmt)
    return list(res.scalars().all())


async def _resolve_target_account_id(
    session: AsyncSession, workspace_id: uuid.UUID, preferred_id: Optional[uuid.UUID]
) -> Optional[uuid.UUID]:
    if preferred_id:
        res = await session.execute(
            select(Account.id).where(
                Account.id == preferred_id,
                Account.workspace_id == workspace_id,
            )
        )
        found = res.scalar_one_or_none()
        if found:
            return found
    res = await session.execute(
        select(Account.id)
        .where(Account.workspace_id == workspace_id, Account.closed_at.is_(None))
        .order_by(Account.name.asc())
        .limit(1)
    )
    return res.scalar_one_or_none()


async def _resolve_workspace_owner_id(
    session: AsyncSession, workspace_id: uuid.UUID, fallback_user_id: Optional[uuid.UUID] = None
) -> Optional[uuid.UUID]:
    if fallback_user_id:
        return fallback_user_id
    res = await session.execute(
        select(WorkspaceMember.user_id)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .order_by(WorkspaceMember.joined_at.asc())
        .limit(1)
    )
    return res.scalar_one_or_none()


async def resolve_quarantined(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    quarantine_id: uuid.UUID,
    data: ResolveQuarantineRequest,
) -> QuarantinedEmail:
    res = await session.execute(
        select(QuarantinedEmail).where(
            QuarantinedEmail.id == quarantine_id,
            QuarantinedEmail.workspace_id == workspace_id,
        )
    )
    item = res.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Quarantined email not found")
    if item.resolved:
        raise HTTPException(status_code=409, detail="Quarantined email is already resolved")

    if data.action == "create_transaction":
        if data.amount is None or not data.description:
            raise HTTPException(
                status_code=422,
                detail="description and amount are required to create a transaction",
            )
        account_id = await _resolve_target_account_id(session, workspace_id, data.account_id)
        if not account_id:
            raise HTTPException(status_code=422, detail="No active account in workspace")

        tx_date = date.fromisoformat(data.date) if data.date else (
            item.received_at.date() if item.received_at else app_today()
        )
        tx = await transaction_service.create_transaction(
            session=session,
            workspace_id=workspace_id,
            user_id=user_id,
            data=TransactionCreate(
                account_id=account_id,
                category_id=data.category_id,
                description=data.description.strip(),
                amount=data.amount.quantize(Decimal("0.01")),
                date=tx_date,
                type=data.type,
                currency=data.currency,
                external_id=f"gmail:{item.external_message_id}",
                notes=f"Resolved from email: {item.subject or item.sender or ''}".strip(),
                is_paid=True,
            ),
        )
        item.resolved_transaction_id = tx.id

    if data.remember_sender and item.sender:
        addr = extract_sender_address(item.sender)
        if _SAFE_GMAIL_SENDER_RE.match(addr):
            existing_sender = await session.execute(
                select(EmailAllowedSender).where(
                    EmailAllowedSender.workspace_id == workspace_id,
                    EmailAllowedSender.sender_address == addr,
                )
            )
            if not existing_sender.scalar_one_or_none():
                parser_key = data.parser_key or "generic"
                if get_parser_by_key(parser_key) is None:
                    parser_key = "generic"
                session.add(
                    EmailAllowedSender(
                        workspace_id=workspace_id,
                        sender_address=addr,
                        parser_key=parser_key,
                        is_active=True,
                    )
                )

    item.resolved = True
    item.resolved_at = _utcnow()
    await session.commit()
    await session.refresh(item)
    return item


# ---------------------------------------------------------------------------
# Sync execution (shared by manual trigger + Celery beat)
# ---------------------------------------------------------------------------

async def _process_single_message(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    account_id: uuid.UUID,
    msg_data: dict[str, Any],
    sender_parser_map: dict[str, str],
) -> tuple[str, Optional[str]]:
    """Process one Gmail message dict.

    Returns (outcome, detail) where outcome is 'inserted' | 'quarantined' | 'skipped'.
    """
    raw_id = str(msg_data.get("id") or "")
    if not raw_id:
        return ("skipped", "missing id")

    ext_tx_id = f"gmail:{raw_id}"
    existing_tx = await session.execute(
        select(Transaction.id)
        .where(
            Transaction.workspace_id == workspace_id,
            Transaction.external_id == ext_tx_id,
        )
        .limit(1)
    )
    if existing_tx.scalar_one_or_none():
        return ("skipped", f"{raw_id}: duplicate transaction")

    existing_q = await session.execute(
        select(QuarantinedEmail.id)
        .where(
            QuarantinedEmail.workspace_id == workspace_id,
            QuarantinedEmail.external_message_id == raw_id,
        )
        .limit(1)
    )
    if existing_q.scalar_one_or_none():
        return ("skipped", f"{raw_id}: already quarantined")

    payload = msg_data.get("payload") or {}
    headers = payload.get("headers") or []
    sender: Optional[str] = None
    subject: Optional[str] = None
    auth_results: list[str] = []
    for h in headers:
        name = (h.get("name") or "").lower()
        val = h.get("value") or ""
        if name == "from":
            sender = val
        elif name == "subject":
            subject = val[:500]
        elif name == "authentication-results":
            auth_results.append(val)

    internal_ms = msg_data.get("internalDate")
    received_at: Optional[datetime] = None
    fallback_date: Optional[date] = None
    if internal_ms is not None:
        try:
            received_at = datetime.fromtimestamp(int(internal_ms) / 1000, tz=timezone.utc)
            fallback_date = received_at.date()
        except Exception:
            pass

    body_text = msg_data.get("text")
    if body_text is None:
        body_text = extract_mime_body(payload) or msg_data.get("snippet", "")

    email_url = f"https://mail.google.com/mail/u/0/#all/{raw_id}"
    parsed = None
    reason = "Unrecognized alert pattern"

    if auth_results and not verify_sender_authentication(sender, auth_results):
        reason = "Sender not authenticated"
    elif not auth_results and not msg_data.get("_skip_auth_check"):
        reason = "Missing Authentication-Results header"
    else:
        sender_addr = extract_sender_address(sender)
        parser_key = sender_parser_map.get(sender_addr)
        parser = get_parser_by_key(parser_key) if parser_key else get_parser_for_sender(sender)
        if parser is None:
            reason = "No parser for sender"
        else:
            try:
                parsed = parser.parse(body_text, raw_email_id=raw_id, fallback_date=fallback_date)
                if parsed is None:
                    reason = getattr(parser, "last_error_reason", None) or reason
            except Exception:
                reason = "parser error"

    if parsed is not None:
        tx = await transaction_service.create_transaction(
            session=session,
            workspace_id=workspace_id,
            user_id=user_id,
            data=TransactionCreate(
                account_id=account_id,
                description=parsed.vendor_raw,
                amount=parsed.amount,
                date=parsed.record_date,
                type=parsed.tx_type,
                currency=parsed.currency,
                external_id=ext_tx_id,
                notes=parsed.notes,
                is_paid=True,
            ),
            source="email",
        )
        if tx.category_id is None:
            from app.services.categorization_service import assign_review_reason

            await assign_review_reason(session, workspace_id, tx)
            await session.flush()
        return ("inserted", f"{raw_id}: {parsed.tx_type} {parsed.currency} {parsed.amount}")

    session.add(
        QuarantinedEmail(
            workspace_id=workspace_id,
            external_message_id=raw_id,
            sender=extract_sender_address(sender) or sender,
            subject=subject,
            received_at=received_at,
            email_url=email_url,
            error_reason=reason,
            email_text=None,
            resolved=False,
        )
    )
    await session.flush()
    return ("quarantined", f"{raw_id}: {reason}")


async def sync_workspace_emails(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    trigger: str = "scheduled",
    run_id: Optional[uuid.UUID] = None,
    http_client: Optional[httpx.AsyncClient] = None,
) -> EmailIngestionRun:
    """Run one Gmail sync pass for a workspace."""
    now = _utcnow()
    config = await get_or_create_config(session, workspace_id)

    if run_id is not None:
        run_res = await session.execute(
            select(EmailIngestionRun).where(
                EmailIngestionRun.id == run_id,
                EmailIngestionRun.workspace_id == workspace_id,
            )
        )
        run = run_res.scalar_one_or_none()
    else:
        run = None

    if run is None:
        run = EmailIngestionRun(
            workspace_id=workspace_id,
            trigger=trigger,
            started_at=now,
            status="running",
        )
        session.add(run)
        await session.flush()
    else:
        run.status = "running"
        run.started_at = now

    logs: list[str] = []

    try:
        conn = await email_oauth_service.get_connection(session, workspace_id, "gmail")
        if not conn or not conn.encrypted_refresh_token or not conn.is_valid:
            run.status = "failed"
            run.finished_at = _utcnow()
            run.error_kind = "not_connected"
            err_msg = "Gmail is not connected or needs reconnection."
            run.error_message = err_msg
            logs.append(err_msg)
            run.logs = logs
            config.last_run_at = run.finished_at
            config.last_error = err_msg
            config.manual_requested_at = None
            await _prune_runs(session, workspace_id)
            await session.commit()
            return run

        senders = await list_allowed_senders(session, workspace_id)
        sender_parser_map = {
            s.sender_address: s.parser_key for s in senders if s.is_active
        }
        gmail_query = build_allowed_senders_query(list(sender_parser_map.keys()))
        if not gmail_query:
            run.status = "failed"
            run.finished_at = _utcnow()
            run.error_kind = "no_allowed_senders"
            err_msg = "No active allowed senders configured."
            run.error_message = err_msg
            logs.append(err_msg)
            run.logs = logs
            config.last_run_at = _utcnow()
            config.next_run_at = _utcnow() + timedelta(minutes=config.interval_minutes) if config.is_enabled else None
            config.manual_requested_at = None
            config.last_error = err_msg
            await _prune_runs(session, workspace_id)
            await session.commit()
            return run

        account_id = await _resolve_target_account_id(session, workspace_id, config.default_account_id)
        user_id = await _resolve_workspace_owner_id(session, workspace_id, conn.user_id)
        if not account_id or not user_id:
            run.status = "failed"
            run.finished_at = _utcnow()
            run.error_kind = "no_account"
            err_msg = "No active account found in workspace."
            run.error_message = err_msg
            logs.append(err_msg)
            run.logs = logs
            config.last_run_at = run.finished_at
            config.last_error = run.error_message
            config.manual_requested_at = None
            await _prune_runs(session, workspace_id)
            await session.commit()
            return run

        access_token = await email_oauth_service.get_valid_access_token(session, conn, http_client=http_client)
        after_ms = config.last_email_internal_date
        if not after_ms:
            after_ms = int((time.time() - (config.backfill_window_days or 30) * 86400) * 1000)
        full_query = f"{gmail_query} after:{after_ms // 1000}"
        logs.append(f"Querying Gmail: {full_query}")

        headers = {"Authorization": f"Bearer {access_token}"}

        async def _list_and_fetch(client: httpx.AsyncClient) -> list[dict[str, Any]]:
            list_resp = await client.get(
                GMAIL_MESSAGES_URL,
                headers=headers,
                params={"q": full_query, "maxResults": 50},
            )
            if list_resp.status_code == 401:
                raise RuntimeError("Gmail API returned 401 Unauthorized")
            list_resp.raise_for_status()
            refs = list_resp.json().get("messages") or []
            sem = asyncio.Semaphore(10)

            async def _fetch_one(ref: dict[str, Any]) -> Optional[dict[str, Any]]:
                msg_id = ref.get("id")
                if not msg_id:
                    return None
                async with sem:
                    msg_resp = await client.get(
                        f"{GMAIL_MESSAGES_URL}/{msg_id}",
                        headers=headers,
                        params={"format": "full"},
                    )
                    if msg_resp.status_code == 200:
                        return msg_resp.json()
                return None

            fetched = await asyncio.gather(*(_fetch_one(r) for r in refs))
            return [m for m in fetched if m is not None]

        if http_client is not None:
            messages = await _list_and_fetch(http_client)
        else:
            async with httpx.AsyncClient(timeout=20.0) as client:
                messages = await _list_and_fetch(client)

        emails_checked = len(messages)
        inserted = 0
        quarantined = 0
        skipped = 0
        max_internal_ms = config.last_email_internal_date or 0

        for msg in messages:
            outcome, detail = await _process_single_message(
                session=session,
                workspace_id=workspace_id,
                user_id=user_id,
                account_id=account_id,
                msg_data=msg,
                sender_parser_map=sender_parser_map,
            )
            if detail:
                logs.append(detail)
            if outcome == "inserted":
                inserted += 1
            elif outcome == "quarantined":
                quarantined += 1
            else:
                skipped += 1

            raw_ms = msg.get("internalDate")
            if raw_ms is not None:
                try:
                    ms_val = int(raw_ms)
                    if ms_val > max_internal_ms:
                        max_internal_ms = ms_val
                except Exception:
                    pass

        finished = _utcnow()
        run.emails_checked = emails_checked
        run.transactions_added = inserted
        run.unparsed_count = quarantined
        run.skipped_count = skipped
        run.finished_at = finished
        run.status = "partial" if quarantined > 0 else "success"
        run.logs = logs[:100]

        if max_internal_ms > (config.last_email_internal_date or 0):
            config.last_email_internal_date = max_internal_ms
        config.last_run_at = finished
        config.next_run_at = finished + timedelta(minutes=config.interval_minutes) if config.is_enabled else None
        config.manual_requested_at = None
        config.last_error = None

        await _prune_runs(session, workspace_id)
        await session.commit()
        return run

    except Exception as exc:
        logger.exception("Email ingestion sync failed for workspace %s", workspace_id)
        finished = _utcnow()
        run.status = "failed"
        run.finished_at = finished
        run.error_kind = type(exc).__name__
        run.error_message = str(exc)[:500]
        logs.append(f"Error: {run.error_message}")
        run.logs = logs[:100]
        config.last_run_at = finished
        config.next_run_at = finished + timedelta(minutes=config.interval_minutes) if config.is_enabled else None
        config.manual_requested_at = None
        config.last_error = run.error_message
        await _prune_runs(session, workspace_id)
        await session.commit()
        return run


async def request_manual_trigger(
    session: AsyncSession, workspace_id: uuid.UUID
) -> tuple[bool, EmailIngestionRun]:
    """Queue a manual email sync run and dispatch Celery task."""
    now = _utcnow()
    config = await get_or_create_config(session, workspace_id)
    config.manual_requested_at = now

    run = EmailIngestionRun(
        workspace_id=workspace_id,
        trigger="manual",
        started_at=now,
        status="queued",
        logs=["Queued manual sync"],
    )
    session.add(run)
    await session.commit()
    await session.refresh(run)

    try:
        from app.tasks.email_ingestion_tasks import run_workspace_email_sync

        run_workspace_email_sync.delay(str(workspace_id), str(run.id))
        return True, run
    except Exception as exc:
        logger.warning("Celery dispatch failed, running sync inline: %s", exc)
        run = await sync_workspace_emails(
            session=session, workspace_id=workspace_id, trigger="manual", run_id=run.id
        )
        return False, run

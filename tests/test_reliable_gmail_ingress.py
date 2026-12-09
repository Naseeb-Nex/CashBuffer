"""Focused tests for P1-S3 Reliable Gmail Ingestion requirements."""

from __future__ import annotations

import datetime
from datetime import date, datetime, timezone
import uuid
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from apps.ingress.src.domain.models import IngressJob, ParsedAlert, SyncCheckpoint
from apps.ingress.src.application.sync_service import IngressSyncService
from apps.ingress.src.infrastructure.persistence.ingress_repository import NativeIngressRepository


@pytest.mark.asyncio
async def test_reliable_dedup_idempotency():
    """1. Dedup: same message id never creates two transactions, ON CONFLICT DO NOTHING returns False."""
    mock_cursor = AsyncMock()
    # First call returns id (inserted), second returns None (conflict / skipped)
    mock_cursor.fetchone = AsyncMock(side_effect=[{"id": 123}, None])

    mock_conn = MagicMock()
    mock_cursor_ctx = MagicMock()
    mock_cursor_ctx.__aenter__ = AsyncMock(return_value=mock_cursor)
    mock_cursor_ctx.__aexit__ = AsyncMock(return_value=None)
    mock_conn.cursor.return_value = mock_cursor_ctx

    mock_pool = MagicMock()
    mock_pool.connection.return_value.__aenter__.return_value = mock_conn

    repo = NativeIngressRepository(mock_pool)
    hid = uuid.uuid4()
    uid = uuid.uuid4()

    alert = ParsedAlert(
        amount=500.0,
        currency="INR",
        is_inflow=False,
        record_date=date(2026, 9, 15),
        vendor_raw="AMAZON",
        raw_email_id="msg_gmail_abc123",
    )

    # First insert
    res1 = await repo.save_transaction(hid, uid, alert)
    assert res1 is True

    # Second insert (duplicate raw_email_id)
    res2 = await repo.save_transaction(hid, uid, alert)
    assert res2 is False


@pytest.mark.asyncio
async def test_backfill_window_vs_checkpoint():
    """2. Backfill + incremental: default 30-day window when no checkpoint, checkpoint value when exists."""
    mock_repo = AsyncMock()
    mock_repo.get_allowed_senders = AsyncMock(
        return_value=[{"sender_address": "alerts@axis.bank.in", "parser_key": "axis_bank"}]
    )
    hid = uuid.uuid4()
    uid = uuid.uuid4()
    job = IngressJob(
        id=uuid.uuid4(),
        household_id=hid,
        user_id=uid,
        provider="gmail",
        interval_minutes=60,
        next_run_at=datetime.now(timezone.utc),
        status="idle",
        backfill_window_days=30,
    )

    mock_client = AsyncMock()
    mock_client.fetch_alert_messages = AsyncMock(return_value=[])

    # Case A: No checkpoint -> uses backfill window
    mock_repo.get_checkpoint = AsyncMock(return_value=None)
    sync = IngressSyncService(repository=mock_repo, email_client=mock_client, parser=None)
    await sync.execute_job(job)

    _, kwargs = mock_client.fetch_alert_messages.call_args
    after_date_no_cp = kwargs.get("after_internal_date")
    assert after_date_no_cp is not None

    # Case B: Existing checkpoint -> uses checkpoint internal date
    mock_repo.get_checkpoint = AsyncMock(return_value=SyncCheckpoint(household_id=hid, last_email_internal_date=1720000000000))
    await sync.execute_job(job)

    _, kwargs2 = mock_client.fetch_alert_messages.call_args
    assert kwargs2.get("after_internal_date") == 1720000000000


@pytest.mark.asyncio
async def test_needs_reconnect_scheduler_skip():
    """3. Token failures: connections in needs_reconnect are skipped by scheduler/due jobs."""
    mock_cursor = AsyncMock()
    # fetch_due_jobs query should exclude needs_reconnect
    mock_cursor.fetchall = AsyncMock(return_value=[])
    mock_conn = MagicMock()
    mock_cursor_ctx = MagicMock()
    mock_cursor_ctx.__aenter__ = AsyncMock(return_value=mock_cursor)
    mock_cursor_ctx.__aexit__ = AsyncMock(return_value=None)
    mock_conn.cursor.return_value = mock_cursor_ctx
    mock_pool = MagicMock()
    mock_pool.connection.return_value.__aenter__.return_value = mock_conn

    repo = NativeIngressRepository(mock_pool)
    due_jobs = await repo.fetch_due_jobs()
    assert len(due_jobs) == 0
    # Verify SQL query excludes needs_reconnect
    query_executed = mock_cursor.execute.call_args[0][0]
    assert "needs_reconnect" in query_executed


@pytest.mark.asyncio
async def test_no_email_body_persisted():
    """4. Never store email bodies in quarantined_emails or payloads."""
    mock_cursor = AsyncMock()
    mock_conn = MagicMock()
    mock_cursor_ctx = MagicMock()
    mock_cursor_ctx.__aenter__ = AsyncMock(return_value=mock_cursor)
    mock_cursor_ctx.__aexit__ = AsyncMock(return_value=None)
    mock_conn.cursor.return_value = mock_cursor_ctx
    mock_pool = MagicMock()
    mock_pool.connection.return_value.__aenter__.return_value = mock_conn

    repo = NativeIngressRepository(mock_pool)
    hid = uuid.uuid4()
    uid = uuid.uuid4()

    await repo.quarantine_email(
        household_id=hid,
        user_id=uid,
        raw_email_id="msg_secret_body",
        email_url="http://mail/msg_secret_body",
        email_text="CONFIDENTIAL BANK STATEMENT BODY WITH SENSITIVE DATA",
        error_reason="Unrecognized format",
    )

    # Inspect SQL execution to confirm email_text passed as None (not the raw secret body)
    _, params = mock_cursor.execute.call_args
    # params is tuple or positional args
    call_args = mock_cursor.execute.call_args[0]
    sql_query = call_args[0]
    sql_params = call_args[1]

    assert "quarantined_emails" in sql_query
    # Ensure email_text parameter is None
    assert None in sql_params

@pytest.mark.asyncio
async def test_quarantine_idempotency_and_checkpoint():
    """Quarantine twice = one row call-pattern, checkpoint advances after quarantine."""
    mock_repo = AsyncMock()
    mock_repo.get_allowed_senders = AsyncMock(
        return_value=[{"sender_address": "alerts@axis.bank.in", "parser_key": "axis_bank"}]
    )
    hid = uuid.uuid4()
    uid = uuid.uuid4()
    job = IngressJob(
        id=uuid.uuid4(),
        household_id=hid,
        user_id=uid,
        provider="gmail",
        interval_minutes=60,
        next_run_at=datetime.now(timezone.utc),
        status="idle",
    )

    mock_client = AsyncMock()
    mock_client.fetch_alert_messages = AsyncMock(return_value=[
        {
            "id": "unrecognized_msg",
            "internalDate": 1726400010000,
            "text": "Unrecognized content",
        }
    ])
    mock_client.build_email_url = MagicMock(return_value="http://mail/unrecognized_msg")

    # First quarantine returns True (inserted), second returns False (conflict/skipped)
    mock_repo.quarantine_email = AsyncMock(side_effect=[True, False])
    mock_repo.get_allowed_senders = AsyncMock(
        return_value=[{"sender_address": "alerts@axis.bank.in", "parser_key": "axis_bank"}]
    )
    mock_repo.update_checkpoint = AsyncMock()
    mock_repo.mark_job_status = AsyncMock()

    sync = IngressSyncService(repository=mock_repo, email_client=mock_client, parser=None)

    # First run
    await sync.execute_job(job)
    # Second run
    await sync.execute_job(job)

    # Quarantine called twice
    assert mock_repo.quarantine_email.await_count == 2
    # Checkpoint advanced after both (even if duplicate quarantine)
    assert mock_repo.update_checkpoint.await_count == 2

@pytest.mark.asyncio
async def test_auth_error_needs_reconnect_and_skip():
    """Auth error (invalid_grant / 401) -> needs_reconnect with reason recorded in last_error, and later run skipped."""
    mock_repo = AsyncMock()
    mock_repo.get_allowed_senders = AsyncMock(
        return_value=[{"sender_address": "alerts@axis.bank.in", "parser_key": "axis_bank"}]
    )
    hid = uuid.uuid4()
    uid = uuid.uuid4()
    job = IngressJob(
        id=uuid.uuid4(),
        household_id=hid,
        user_id=uid,
        provider="gmail",
        interval_minutes=60,
        next_run_at=datetime.now(timezone.utc),
        status="idle",
    )

    mock_client = AsyncMock()
    mock_client.fetch_alert_messages.side_effect = Exception("invalid_grant: Token has been revoked.")

    sync = IngressSyncService(repository=mock_repo, email_client=mock_client, parser=None)
    res = await sync.execute_job(job)

    assert res["success"] is False
    assert res["status"] == "needs_reconnect"
    # Verify last_error recorded
    mock_repo.mark_job_status.assert_awaited_once_with(
        job_id=job.id,
        status="needs_reconnect",
        interval_minutes=60,
        error="Gmail access revoked or expired. Reconnection required.",
    )

    # Later run skipped because status is needs_reconnect
    job.status = "needs_reconnect"
    res2 = await sync.execute_job(job)
    assert res2["success"] is False
    assert res2["skipped"] is True
    assert res2["reason"] == "needs_reconnect"

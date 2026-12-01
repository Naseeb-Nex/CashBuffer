"""Tests for ingress run history, retention, and daemon error mapping."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock
import pytest

from google.auth.exceptions import RefreshError
from googleapiclient.errors import HttpError

from app.infrastructure.persistence.db_pool import get_db_pool
from app.infrastructure.persistence.native_repository import NativeRepository as BackendNativeRepo
from apps.ingress.src.infrastructure.persistence.db_pool import get_ingress_db_pool
from apps.ingress.src.infrastructure.persistence.ingress_repository import NativeIngressRepository
from apps.ingress.src.application.sync_service import IngressSyncService
from apps.ingress.src.domain.models import IngressJob

@pytest.mark.asyncio
async def test_native_ingress_repository_runs_retention():
    """Real-DB test of NativeIngressRepository.record_run retention (200 limit) and runs isolation."""
    backend_pool = await get_db_pool()
    backend_repo = BackendNativeRepo(backend_pool)
    ingress_pool = await get_ingress_db_pool()
    repo = NativeIngressRepository(ingress_pool)

    suffix = uuid.uuid4().hex[:6]
    user_a = await backend_repo.get_or_create_user(f"runs_user_a_{suffix}")
    hid_a = uuid.UUID(await backend_repo.get_primary_household_id(user_a.id))

    user_b = await backend_repo.get_or_create_user(f"runs_user_b_{suffix}")
    hid_b = uuid.UUID(await backend_repo.get_primary_household_id(user_b.id))

    try:
        now = datetime.now(timezone.utc)
        # Insert 205 runs for A
        for i in range(205):
            started_at = datetime.fromtimestamp(now.timestamp() + i, tz=timezone.utc)
            await repo.record_run(
                household_id=hid_a,
                trigger="scheduled" if i % 2 == 0 else "manual",
                started_at=started_at,
                finished_at=started_at,
                status="success" if i < 204 else "failed",
                emails_checked=i,
                transactions_added=i % 10,
                unparsed_count=0,
                error_kind="unknown" if i == 204 else None,
                error_message="RuntimeError" if i == 204 else None,
            )

        # Insert 3 runs for B
        for i in range(3):
            await repo.record_run(
                household_id=hid_b,
                trigger="scheduled",
                started_at=now,
                finished_at=now,
                status="success",
                emails_checked=i,
            )

        # Verify A has exactly 200 runs (retention limit)
        async with ingress_pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute("SELECT COUNT(*) FROM ingress_runs WHERE household_id = %s", (hid_a,))
                count_a = await cur.fetchone()
                assert count_a[0] == 200

                await cur.execute("SELECT COUNT(*) FROM ingress_runs WHERE household_id = %s", (hid_b,))
                count_b = await cur.fetchone()
                assert count_b[0] == 3

                # Verify a stored failure row details
                await cur.execute(
                    "SELECT trigger, status, error_kind, error_message FROM ingress_runs WHERE household_id = %s AND status = 'failed'",
                    (hid_a,),
                )
                failed_row = await cur.fetchone()
                assert failed_row is not None
                assert failed_row[0] in ("scheduled", "manual")
                assert failed_row[1] == "failed"
                assert failed_row[2] == "unknown"
                assert failed_row[3] == "RuntimeError"

    finally:
        async with ingress_pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute("DELETE FROM ingress_runs WHERE household_id IN (%s, %s);", (hid_a, hid_b))
                await conn.commit()

@pytest.mark.asyncio
@pytest.mark.parametrize(
    "exc,expected_kind",
    [
        (HttpError(resp=MagicMock(status=401), content=b"Unauthorized"), "auth/revoked"),
        (HttpError(resp=MagicMock(status=403), content=b"Forbidden"), "auth/revoked"),
        (HttpError(resp=MagicMock(status=429), content=b"Rate Limit"), "rate_limit"),
        (HttpError(resp=MagicMock(status=503), content=b"Service Unavailable"), "server"),
        (TimeoutError("Connection timed out"), "network"),
        (RuntimeError("Some error message with secrets 12345"), "unknown"),
        (RefreshError("Token refresh failed"), "auth/revoked"),
    ],
)
async def test_ingress_sync_service_failure_mapping(exc, expected_kind):
    """Parametrized test verifying IngressSyncService records correct error_kind and short error_message."""
    mock_repo = AsyncMock()
    mock_email_client = AsyncMock()
    mock_email_client.fetch_alert_messages.side_effect = exc

    sync_service = IngressSyncService(
        repository=mock_repo,
        email_client=mock_email_client,
        parser=None,
    )

    job = IngressJob(
        id=uuid.uuid4(),
        household_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        provider="gmail",
        interval_minutes=60,
        next_run_at=datetime.now(timezone.utc),
        status="idle",
    )

    result = await sync_service.execute_job(job)
    assert result["success"] is False

    # Check record_run was called with failed status and correct error mapping
    assert mock_repo.record_run.called
    _, kwargs = mock_repo.record_run.call_args
    assert kwargs["status"] == "failed"
    assert kwargs["error_kind"] == expected_kind
    assert kwargs["error_message"] == exc.__class__.__name__
    # Ensure no secret or full exception message leaked into error_message
    assert "12345" not in kwargs["error_message"]
    assert "secrets" not in kwargs["error_message"]

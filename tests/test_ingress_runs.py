import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock
import pytest
from httpx import AsyncClient

from app.infrastructure.persistence.db_pool import get_db_pool
from app.infrastructure.persistence.ingress_repository import (
    InMemoryIngressRepository,
    PsycopgIngressRepository as NativeIngressRepository,
)
from app.services.ingress_control_service import IngressControlService, map_error_kind


from googleapiclient.errors import HttpError

@pytest.mark.asyncio
async def test_error_mapping_tight():
    assert map_error_kind(HttpError(resp=MagicMock(status=401), content=b"Unauthorized")) == "auth/revoked"
    assert map_error_kind(HttpError(resp=MagicMock(status=429), content=b"Too many requests")) == "rate_limit"
    assert map_error_kind(HttpError(resp=MagicMock(status=503), content=b"Service unavailable")) == "server"
    assert map_error_kind(TimeoutError("timeout")) == "network"
    assert map_error_kind(ValueError("bad value")) == "parse"
    assert map_error_kind(RuntimeError("something")) == "unknown"

@pytest.mark.asyncio
async def test_manual_flag_trigger_mapping():
    mock_repo = AsyncMock()
    mock_email_client = AsyncMock()
    mock_email_client.fetch_alert_messages.return_value = []
    mock_repo.get_checkpoint.return_value = None

    sync_service = IngressSyncService(
        repository=mock_repo,
        email_client=mock_email_client,
        parser=None,
    )

    # 1. Unset manual flag -> scheduled
    job_sched = IngressJob(
        id=uuid.uuid4(),
        household_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        provider="gmail",
        interval_minutes=60,
        next_run_at=datetime.now(timezone.utc),
        status="idle",
        manual_requested_at=None,
    )
    await sync_service.execute_job(job_sched)
    _, kwargs_sched = mock_repo.record_run.await_args
    assert kwargs_sched["trigger"] == "scheduled"

    # 2. Set manual flag -> manual
    mock_repo.record_run.reset_mock()
    job_manual = IngressJob(
        id=uuid.uuid4(),
        household_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        provider="gmail",
        interval_minutes=60,
        next_run_at=datetime.now(timezone.utc),
        status="idle",
        manual_requested_at=datetime.now(timezone.utc),
    )
    await sync_service.execute_job(job_manual)
    _, kwargs_manual = mock_repo.record_run.await_args
    assert kwargs_manual["trigger"] == "manual"

@pytest.mark.asyncio
async def test_real_db_native_ingress_repository_retention():
    # Use real PsycopgIngressRepository with scratch DB
    from app.infrastructure.persistence.ingress_repository import PsycopgIngressRepository

    # Pool uses DATABASE_URL
    pool = await get_db_pool()
    repo = PsycopgIngressRepository(pool)

    # Create test household
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute("INSERT INTO households (id, name) VALUES (gen_random_uuid(), 'Test House A') RETURNING id")
            res = await cur.fetchone()
            hid_a = res["id"] if isinstance(res, dict) else res[0]
            await cur.execute("INSERT INTO households (id, name) VALUES (gen_random_uuid(), 'Test House B') RETURNING id")
            res = await cur.fetchone()
            hid_b = res["id"] if isinstance(res, dict) else res[0]

    now = datetime.now(timezone.utc)
    # Insert 205 runs for A
    for i in range(205):
        started_at = datetime.fromtimestamp(now.timestamp() + i, tz=timezone.utc)
        await repo.record_run(
            household_id=hid_a,
            trigger="scheduled",
            started_at=started_at,
            finished_at=started_at,
            status="success",
            emails_checked=i,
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

    # Check A has 200, B has 3
    items_a, total_a = await repo.get_runs(hid_a, limit=300, offset=0)
    assert total_a == 200

    items_b, total_b = await repo.get_runs(hid_b, limit=300, offset=0)
    assert total_b == 3


@pytest.mark.asyncio
async def test_in_memory_repo_runs_lifecycle():
    repo = InMemoryIngressRepository()
    uid, hid = await repo.get_or_create_user_and_household("test_user_1")

    now = datetime.now(timezone.utc)
    r1 = await repo.record_run(
        household_id=hid,
        trigger="manual",
        started_at=now,
        finished_at=now,
        status="success",
        emails_checked=5,
        transactions_added=2,
        unparsed_count=0,
    )
    assert r1["status"] == "success"
    assert r1["emails_checked"] == 5

    # Test get_runs & pagination
    items, total = await repo.get_runs(hid, limit=10, offset=0)
    assert total == 1
    assert len(items) == 1
    assert items[0]["id"] == r1["id"]

    # Test get_last_run
    last = await repo.get_last_run(hid)
    assert last is not None
    assert last["id"] == r1["id"]


@pytest.mark.asyncio
async def test_retention_keeps_newest_n():
    repo = InMemoryIngressRepository()
    uid, hid = await repo.get_or_create_user_and_household("test_retention")

    now = datetime.now(timezone.utc)
    # Record 205 runs
    for i in range(205):
        # advance time to ensure sorting works correctly
        started_at = datetime.fromtimestamp(now.timestamp() + i, tz=timezone.utc)
        await repo.record_run(
            household_id=hid,
            trigger="scheduled",
            started_at=started_at,
            finished_at=started_at,
            status="success",
            emails_checked=i,
        )

    items, total = await repo.get_runs(hid, limit=300, offset=0)
    assert total == 200
    # Check that retention kept highest emails_checked (newest)
    emails = [item["emails_checked"] for item in items]
    assert 204 in emails
    assert 0 not in emails


from apps.ingress.src.domain.models import ParsedAlert
from apps.ingress.src.application.sync_service import IngressSyncService
from apps.ingress.src.domain.models import IngressJob

@pytest.mark.asyncio
async def test_sync_service_records_success_run():
    mock_repo = AsyncMock()
    mock_email_client = AsyncMock()
    mock_email_client.fetch_alert_messages.return_value = [
        {"id": "msg_1", "internalDate": "1726400000000", "text": "INR 1,000 debited on 15-09-2026. Info: SWIGGY"}
    ]
    mock_email_client.build_email_url.return_value = "https://mail.google.com/msg_1"

    mock_parser = AsyncMock()
    mock_parser.parse.return_value = ParsedAlert(
        amount=-1000.0,
        currency="INR",
        is_inflow=False,
        record_date=datetime(2026, 9, 15).date(),
        vendor_raw="SWIGGY",
    )

    mock_repo.get_checkpoint.return_value = None
    mock_repo.save_transaction.return_value = True

    sync_service = IngressSyncService(
        repository=mock_repo,
        email_client=mock_email_client,
        parser=mock_parser,
    )

    job = IngressJob(
        id=1,
        household_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        provider="gmail",
        interval_minutes=60,
        next_run_at=datetime.now(timezone.utc),
        status="idle",
    )

    result = await sync_service.execute_job(job)
    assert result["success"] is True
    assert result["inserted"] == 1

    mock_repo.record_run.assert_awaited_once()
    call_kwargs = mock_repo.record_run.await_args.kwargs
    assert call_kwargs["trigger"] == "scheduled"
    assert call_kwargs["status"] == "success"
    assert call_kwargs["emails_checked"] == 1
    assert call_kwargs["transactions_added"] == 1
    assert call_kwargs["unparsed_count"] == 0

@pytest.mark.asyncio
async def test_sync_service_records_failure_run_and_survives_record_failure():
    mock_repo = AsyncMock()
    mock_email_client = AsyncMock()
    mock_email_client.fetch_alert_messages.side_effect = TimeoutError("Connection timed out to Gmail")

    # record_run itself raises an exception to verify sync doesn't crash
    mock_repo.record_run.side_effect = Exception("DB down")

    sync_service = IngressSyncService(
        repository=mock_repo,
        email_client=mock_email_client,
        parser=None,
    )

    job = IngressJob(
        id=2,
        household_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        provider="gmail",
        interval_minutes=60,
        next_run_at=datetime.now(timezone.utc),
        status="idle",
    )

    result = await sync_service.execute_job(job)
    assert result["success"] is False
    assert "Connection timed out" in result["error"]

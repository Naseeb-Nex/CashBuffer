import uuid
from datetime import datetime, timezone
import pytest
from httpx import AsyncClient

from app.infrastructure.persistence.ingress_repository import (
    InMemoryIngressRepository,
)
from app.services.ingress_control_service import IngressControlService, map_error_kind


@pytest.mark.asyncio
async def test_error_mapping():
    assert map_error_kind(Exception("Unauthorized access 401")) == "auth/revoked"
    assert map_error_kind(TimeoutError("Connection timed out")) == "network"
    assert map_error_kind(ValueError("Invalid format")) == "parse"
    assert map_error_kind(RuntimeError("Something else")) == "unknown"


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


@pytest.mark.asyncio
async def test_ingress_runs_api_endpoints(
    client: AsyncClient,
    auth_headers_alice: dict,
    auth_headers_bob: dict,
):
    # 1. Unauthorized rejected
    r_unauth = await client.get("/api/v1/ingress/runs")
    assert r_unauth.status_code == 401

    # 2. Trigger manual sync records a run
    trig_res = await client.post("/api/v1/ingress/trigger", headers=auth_headers_alice)
    assert trig_res.status_code == 200

    # 3. GET /ingress/runs returns runs list
    runs_res = await client.get("/api/v1/ingress/runs", headers=auth_headers_alice)
    assert runs_res.status_code == 200, f"Expected 200, got {runs_res.status_code}: {runs_res.text}"
    data = runs_res.json()
    assert data["total"] >= 1
    assert len(data["items"]) >= 1
    assert data["items"][0]["trigger"] == "manual"

    # 4. Tenant isolation: Bob should see 0 runs
    bob_runs = await client.get("/api/v1/ingress/runs", headers=auth_headers_bob)
    assert bob_runs.status_code == 200
    assert bob_runs.json()["total"] == 0

    # 5. Status summary contains last_run
    status_res = await client.get("/api/v1/ingress/status", headers=auth_headers_alice)
    assert status_res.status_code == 200
    status_data = status_res.json()
    assert "last_run" in status_data
    assert status_data["last_run"] is not None
    assert status_data["last_run"]["trigger"] == "manual"

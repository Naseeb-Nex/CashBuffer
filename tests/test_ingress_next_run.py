from unittest.mock import AsyncMock, MagicMock

import pytest

from app.infrastructure.persistence.ingress_repository import PsycopgIngressRepository


@pytest.mark.asyncio
async def test_enabling_schedule_recalculates_next_run_at():
    cursor = AsyncMock()
    cursor.fetchone.return_value = {
        "id": "cfg-1",
        "household_id": "house-1",
        "user_id": "user-1",
        "provider": "gmail",
        "is_enabled": True,
        "interval_minutes": 30,
        "last_run_at": None,
        "next_run_at": None,
        "status": "idle",
        "last_error": None,
        "created_at": None,
    }
    cursor_ctx = MagicMock()
    cursor_ctx.__aenter__ = AsyncMock(return_value=cursor)
    cursor_ctx.__aexit__ = AsyncMock(return_value=None)
    conn = MagicMock()
    conn.cursor.return_value = cursor_ctx
    tx_ctx = MagicMock()
    tx_ctx.__aenter__ = AsyncMock(return_value=None)
    tx_ctx.__aexit__ = AsyncMock(return_value=None)
    conn.transaction.return_value = tx_ctx
    pool = MagicMock()
    pool.connection.return_value.__aenter__.return_value = conn

    await PsycopgIngressRepository(pool).update_config(
        "house-1", "user-1", "gmail", interval_minutes=30, is_enabled=True
    )

    sql, params = cursor.execute.call_args.args
    assert "next_run_at = CASE" in sql
    assert "CURRENT_TIMESTAMP + make_interval" in sql
    assert "WHEN COALESCE(%s, TRUE)" in sql
    # First pair drives new-row scheduling; final pair drives conflict updates.
    assert params[6:8] == (True, 30)
    assert params[-2:] == (True, 30)

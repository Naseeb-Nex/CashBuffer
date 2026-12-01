import pytest
import uuid
from datetime import date, datetime, timezone
from app.infrastructure.persistence.db_pool import get_db_pool
from app.infrastructure.persistence.native_repository import NativeRepository as BackendNativeRepo
from apps.ingress.src.infrastructure.persistence.db_pool import get_ingress_db_pool
from apps.ingress.src.infrastructure.persistence.ingress_repository import NativeIngressRepository
from apps.ingress.src.domain.models import ParsedAlert

@pytest.mark.asyncio
async def test_native_ingress_repository_save_transaction_twice():
    """
    NativeIngressRepository.save_transaction called twice with the same (household_id, raw_email_id)
    leaves exactly one row and the 2nd call returns False.
    """
    backend_pool = await get_db_pool()
    backend_repo = BackendNativeRepo(backend_pool)
    ingress_pool = await get_ingress_db_pool()
    repo = NativeIngressRepository(ingress_pool)

    suffix = uuid.uuid4().hex[:6]
    user = await backend_repo.get_or_create_user(f"real_db_test_{suffix}")
    household_id_str = await backend_repo.get_primary_household_id(user.id)
    household_id = uuid.UUID(household_id_str)
    user_id = uuid.UUID(user.id)
    email_id = f"test_email_{uuid.uuid4().hex[:8]}"

    alert = ParsedAlert(
        amount=123.45,
        currency="INR",
        is_inflow=False,
        record_date=date(2026, 12, 1),
        vendor_raw="TEST VENDOR",
        raw_email_id=email_id,
        email_url="http://mail/test",
    )

    try:
        # First call should succeed and return True
        first_result = await repo.save_transaction(household_id, user_id, alert)
        assert first_result is True

        # Second call with same household_id and raw_email_id should return False (conflict DO NOTHING)
        second_result = await repo.save_transaction(household_id, user_id, alert)
        assert second_result is False

        # Verify exactly one row exists in transactions for this household & raw_email_id
        async with ingress_pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT COUNT(*) FROM transactions WHERE household_id = %s AND raw_email_id = %s;",
                    (household_id, email_id),
                )
                row = await cur.fetchone()
                assert row[0] == 1
    finally:
        # Clean up created transaction rows
        async with ingress_pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute("DELETE FROM transactions WHERE household_id = %s;", (household_id,))
                await conn.commit()

@pytest.mark.asyncio
async def test_native_ingress_repository_quarantine_email_twice():
    """
    NativeIngressRepository.quarantine_email called twice leaves one row.
    """
    backend_pool = await get_db_pool()
    backend_repo = BackendNativeRepo(backend_pool)
    ingress_pool = await get_ingress_db_pool()
    repo = NativeIngressRepository(ingress_pool)

    suffix = uuid.uuid4().hex[:6]
    user = await backend_repo.get_or_create_user(f"real_db_q_test_{suffix}")
    household_id_str = await backend_repo.get_primary_household_id(user.id)
    household_id = uuid.UUID(household_id_str)
    user_id = uuid.UUID(user.id)
    email_id = f"test_quarantine_{uuid.uuid4().hex[:8]}"

    try:
        # First call
        q1 = await repo.quarantine_email(
            household_id=household_id,
            user_id=user_id,
            raw_email_id=email_id,
            email_url="http://mail/q",
            email_text=None,
            error_reason="Unrecognized format",
        )
        assert q1 is True

        # Second call
        q2 = await repo.quarantine_email(
            household_id=household_id,
            user_id=user_id,
            raw_email_id=email_id,
            email_url="http://mail/q",
            email_text=None,
            error_reason="Unrecognized format",
        )
        assert q2 is False

        # Verify exactly one row in quarantined_emails
        async with ingress_pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT COUNT(*) FROM quarantined_emails WHERE household_id = %s AND raw_email_id = %s;",
                    (household_id, email_id),
                )
                row = await cur.fetchone()
                assert row[0] == 1
    finally:
        async with ingress_pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute("DELETE FROM quarantined_emails WHERE household_id = %s;", (household_id,))
                await conn.commit()

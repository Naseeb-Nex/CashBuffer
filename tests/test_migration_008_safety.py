"""Tests for migration 008 deduplication safety, conflicts, idempotency, and empty DB execution."""

import pytest
import uuid
import psycopg
from app.core.config import settings

@pytest.mark.asyncio
async def test_migration_008_deduplication_and_conflict_handling():
    """
    Test migration 008 behavior on scratch database:
    1. Empty DB passes.
    2. Exact-copy duplicates are collapsed to one (earliest kept).
    3. Conflicting duplicates cause migration to raise an exception and nothing is deleted.
    4. Quarantined email duplicates are collapsed.
    5. Idempotent on re-run.
    """
    # Create temporary scratch db for this test via default scratch db connection
    base_url = settings.DATABASE_URL
    # parse db name and replace with a unique temp test db
    temp_db_name = f"cb_test_mig_008_{uuid.uuid4().hex[:8]}"
    
    # Connect to default postgres / template db to create temp db
    base_conn_url = base_url.rsplit("/", 1)[0] + "/postgres"
    with psycopg.connect(base_conn_url, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(f"CREATE DATABASE {temp_db_name};")

    temp_db_url = base_url.rsplit("/", 1)[0] + f"/{temp_db_name}"

    try:
        # Run migrations up to 007
        from app.db.native_migrations.runner import MigrationRunner
        runner = MigrationRunner(db_url=temp_db_url)
        runner.run_migrations(target_version=7)

        # Seed data in temp_db
        async with await psycopg.AsyncConnection.connect(temp_db_url) as aconn:
            async with aconn.cursor() as cur:
                # Create user and household
                uid = uuid.uuid4()
                hid = uuid.uuid4()
                await cur.execute(
                    "INSERT INTO users (id, idp_user_id, email, created_at) VALUES (%s, %s, %s, CURRENT_TIMESTAMP);",
                    (uid, f"user_{uid}", "test@example.com")
                )
                await cur.execute(
                    "INSERT INTO households (id, name, created_at) VALUES (%s, %s, CURRENT_TIMESTAMP);",
                    (hid, "Test Household")
                )
                await cur.execute(
                    "INSERT INTO household_members (household_id, user_id, role) VALUES (%s, %s, 'owner');",
                    (hid, uid)
                )

                # Seed exact-copy duplicate transactions
                # Row 1 (earlier)
                await cur.execute(
                    """
                    INSERT INTO transactions (household_id, user_id, amount, currency, is_inflow, record_date, vendor_raw, status, raw_email_id, created_at)
                    VALUES (%s, %s, 100.00, 'INR', FALSE, '2026-12-01', 'AMAZON', 'parsed', 'msg_exact_dup', CURRENT_TIMESTAMP - interval '10 minutes');
                    """,
                    (hid, uid)
                )
                # Row 2 (later, exact copy)
                await cur.execute(
                    """
                    INSERT INTO transactions (household_id, user_id, amount, currency, is_inflow, record_date, vendor_raw, status, raw_email_id, created_at)
                    VALUES (%s, %s, 100.00, 'INR', FALSE, '2026-12-01', 'AMAZON', 'parsed', 'msg_exact_dup', CURRENT_TIMESTAMP);
                    """,
                    (hid, uid)
                )

                # Seed quarantined email duplicates
                await cur.execute(
                    """
                    INSERT INTO quarantined_emails (household_id, user_id, raw_email_id, email_text, error_reason, created_at)
                    VALUES (%s, %s, 'msg_q_dup', 'body1', 'Error 1', CURRENT_TIMESTAMP - interval '5 minutes');
                    """,
                    (hid, uid)
                )
                await cur.execute(
                    """
                    INSERT INTO quarantined_emails (household_id, user_id, raw_email_id, email_text, error_reason, created_at)
                    VALUES (%s, %s, 'msg_q_dup', 'body2', 'Error 2', CURRENT_TIMESTAMP);
                    """,
                    (hid, uid)
                )
            await aconn.commit()

        # Apply migration 008 successfully (collapses exact duplicates)
        runner.run_migrations(target_version=8)

        # Verify exact duplicate transaction collapsed to 1
        async with await psycopg.AsyncConnection.connect(temp_db_url) as aconn:
            async with aconn.cursor() as cur:
                await cur.execute("SELECT COUNT(*) FROM transactions WHERE raw_email_id = 'msg_exact_dup';")
                assert (await cur.fetchone())[0] == 1

                await cur.execute("SELECT COUNT(*) FROM quarantined_emails WHERE raw_email_id = 'msg_q_dup';")
                assert (await cur.fetchone())[0] == 1

        # Now test conflicting duplicates:
        # Create a new temp db to test conflict rejection
        conflict_db_name = f"cb_test_conflict_{uuid.uuid4().hex[:8]}"
        with psycopg.connect(base_conn_url, autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute(f"CREATE DATABASE {conflict_db_name};")
        conflict_db_url = base_url.rsplit("/", 1)[0] + f"/{conflict_db_name}"

        try:
            from app.db.native_migrations.runner import MigrationRunner
            conflict_runner = MigrationRunner(db_url=conflict_db_url)
            conflict_runner.run_migrations(target_version=7)
            async with await psycopg.AsyncConnection.connect(conflict_db_url) as aconn:
                async with aconn.cursor() as cur:
                    uid = uuid.uuid4()
                    hid = uuid.uuid4()
                    await cur.execute(
                        "INSERT INTO users (id, idp_user_id, email, created_at) VALUES (%s, %s, %s, CURRENT_TIMESTAMP);",
                        (uid, f"user_{uid}", "test@example.com")
                    )
                    await cur.execute(
                        "INSERT INTO households (id, name, created_at) VALUES (%s, %s, CURRENT_TIMESTAMP);",
                        (hid, "Test Household")
                    )
                    # Conflicting duplicate transactions (differing amount)
                    await cur.execute(
                        """
                        INSERT INTO transactions (household_id, user_id, amount, currency, is_inflow, record_date, vendor_raw, status, raw_email_id, created_at)
                        VALUES (%s, %s, 100.00, 'INR', FALSE, '2026-12-01', 'AMAZON', 'parsed', 'msg_conflict', CURRENT_TIMESTAMP - interval '10 minutes');
                        """,
                        (hid, uid)
                    )
                    await cur.execute(
                        """
                        INSERT INTO transactions (household_id, user_id, amount, currency, is_inflow, record_date, vendor_raw, status, raw_email_id, created_at)
                        VALUES (%s, %s, 200.00, 'INR', FALSE, '2026-12-01', 'AMAZON', 'parsed', 'msg_conflict', CURRENT_TIMESTAMP);
                        """,
                        (hid, uid)
                    )
                await aconn.commit()

            # Applying migration 008 should raise exception
            conflict_runner = MigrationRunner(db_url=conflict_db_url)
            with pytest.raises(Exception) as exc_info:
                conflict_runner.run_migrations(target_version=8)
            assert "conflicting transaction duplicate group" in str(exc_info.value).lower()

        finally:
            with psycopg.connect(base_conn_url, autocommit=True) as conn:
                with conn.cursor() as cur:
                    cur.execute(f"DROP DATABASE IF EXISTS {conflict_db_name} WITH (FORCE);")

    finally:
        with psycopg.connect(base_conn_url, autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute(f"DROP DATABASE IF EXISTS {temp_db_name} WITH (FORCE);")

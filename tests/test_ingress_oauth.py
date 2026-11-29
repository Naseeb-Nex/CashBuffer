"""Tests for per-household Gmail OAuth token loading, refresh, and error handling in Ingress microservice."""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch
import uuid

import pytest
from google.auth.exceptions import RefreshError
from googleapiclient.errors import HttpError
import httplib2

from app.core.crypto import encrypt_key
from apps.ingress.src.application.sync_service import IngressSyncService
from apps.ingress.src.domain.models import IngressJob, OAuthCredential
from apps.ingress.src.infrastructure.gmail.client import (
    GmailClient,
    OAuthDecryptionError,
    mask_email,
)
from apps.ingress.src.infrastructure.persistence.ingress_repository import (
    NativeIngressRepository,
)


def test_mask_email():
    assert mask_email("user@gmail.com") == "u**r@gmail.com"
    assert mask_email("me@domain.com") == "m*@domain.com"
    assert mask_email("a@b.com") == "*@b.com"
    assert mask_email("") == "***"
    assert mask_email(None) == "***"


@pytest.mark.asyncio
async def test_gmail_client_for_household_db_token():
    """Verify loading and building Credentials from DB encrypted OAuth credential."""
    mock_repo = AsyncMock()
    hid = uuid.uuid4()
    uid = uuid.uuid4()

    enc_access = encrypt_key("db-access-token-123")
    enc_refresh = encrypt_key("db-refresh-token-456")

    db_cred = OAuthCredential(
        id=42,
        user_id=uid,
        household_id=hid,
        source="gmail",
        encrypted_access_token=enc_access,
        encrypted_refresh_token=enc_refresh,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        is_valid=True,
        account_email="masked_user@gmail.com",
        scopes=["https://www.googleapis.com/auth/gmail.readonly"],
    )
    mock_repo.get_oauth_credential.return_value = db_cred

    client = await GmailClient.for_household(household_id=hid, repo=mock_repo)
    assert client is not None
    assert client.household_id == hid
    assert client.credential_id == 42
    assert client._credentials is not None
    assert client._credentials.token == "db-access-token-123"
    assert client._credentials.refresh_token == "db-refresh-token-456"
    mock_repo.get_oauth_credential.assert_awaited_once_with(household_id=hid, source="gmail")


@pytest.mark.asyncio
async def test_gmail_client_for_household_file_fallback(tmp_path):
    """Verify fallback to GMAIL_TOKEN_PATH when DB has no credential."""
    mock_repo = AsyncMock()
    hid = uuid.uuid4()
    mock_repo.get_oauth_credential.return_value = None

    token_file = tmp_path / "token.json"
    token_file.write_text(
        '{"token": "file-token", "refresh_token": "file-refresh", "client_id": "cid", "client_secret": "csec", "scopes": []}'
    )

    with patch.dict("os.environ", {"GMAIL_TOKEN_PATH": str(token_file)}):
        client = await GmailClient.for_household(household_id=hid, repo=mock_repo)
        assert client is not None
        assert client.household_id == hid
        assert client.credential_id is None
        assert client._credentials is not None
        assert client._credentials.token == "file-token"


@pytest.mark.asyncio
async def test_gmail_client_for_household_neither_present_skips():
    """Verify returning None when neither DB nor file credential exists."""
    mock_repo = AsyncMock()
    hid = uuid.uuid4()
    mock_repo.get_oauth_credential.return_value = None

    with patch.dict("os.environ", {"GMAIL_TOKEN_PATH": "/nonexistent/token.json"}):
        with patch("os.path.exists", return_value=False):
            client = await GmailClient.for_household(household_id=hid, repo=mock_repo)
            assert client is None


@pytest.mark.asyncio
async def test_expired_token_refresh_persists_ciphertext():
    """Verify expired token refresh calls creds.refresh and writes encrypted ciphertext to repo."""
    mock_repo = AsyncMock()
    hid = uuid.uuid4()

    mock_creds = MagicMock()
    mock_creds.expired = True
    mock_creds.token = "new-refreshed-access-token"
    mock_creds.refresh_token = "db-refresh-token"
    mock_creds.expiry = datetime.now(timezone.utc) + timedelta(hours=1)

    mock_service = MagicMock()
    mock_service.users().messages().list().execute.return_value = {"messages": []}

    client = GmailClient(
        service=mock_service,
        credentials=mock_creds,
        household_id=hid,
        credential_id=99,
        repo=mock_repo,
    )

    messages = await client.fetch_alert_messages()
    assert messages == []
    mock_creds.refresh.assert_called_once()
    mock_repo.update_oauth_credential.assert_awaited_once()

    call_args = mock_repo.update_oauth_credential.call_args[1]
    assert call_args["credential_id"] == 99
    # Verify ciphertext is not plaintext
    assert call_args["encrypted_access_token"] != "new-refreshed-access-token"
    from app.core.crypto import decrypt_key
    assert decrypt_key(call_args["encrypted_access_token"]) == "new-refreshed-access-token"


@pytest.mark.asyncio
async def test_sync_service_skips_when_no_credentials():
    """Verify sync_service gracefully skips household when no credentials exist and advances next_run_at."""
    mock_repo = AsyncMock()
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

    mock_repo.get_oauth_credential.return_value = None
    with patch("apps.ingress.src.infrastructure.gmail.client.os.path.exists", return_value=False):
        sync = IngressSyncService(repository=mock_repo, email_client=None, parser=None)
        res = await sync.execute_job(job)
        assert res["success"] is False
        assert res["skipped"] is True
        assert res["reason"] == "no_credentials"
        # Must advance next_run_at with at least 60m backoff to prevent scheduler busy-loop
        mock_repo.mark_job_status.assert_awaited_once_with(
            job_id=job.id,
            status="idle",
            interval_minutes=60,
            error="No Gmail credentials configured",
        )


@pytest.mark.asyncio
async def test_sync_service_skips_when_no_credentials_minimum_60m_backoff():
    """Verify missing credentials backoff enforces minimum 60m even if config interval is smaller."""
    mock_repo = AsyncMock()
    hid = uuid.uuid4()
    uid = uuid.uuid4()
    job = IngressJob(
        id=uuid.uuid4(),
        household_id=hid,
        user_id=uid,
        provider="gmail",
        interval_minutes=15,  # Smaller interval
        next_run_at=datetime.now(timezone.utc),
        status="idle",
    )

    mock_repo.get_oauth_credential.return_value = None
    with patch("apps.ingress.src.infrastructure.gmail.client.os.path.exists", return_value=False):
        sync = IngressSyncService(repository=mock_repo, email_client=None, parser=None)
        res = await sync.execute_job(job)
        assert res["success"] is False
        assert res["skipped"] is True
        assert res["reason"] == "no_credentials"
        # Must bump by max(interval, 60) -> 60 minutes
        mock_repo.mark_job_status.assert_awaited_once_with(
            job_id=job.id,
            status="idle",
            interval_minutes=60,
            error="No Gmail credentials configured",
        )


@pytest.mark.asyncio
async def test_gmail_client_for_household_db_decrypt_failure_no_file_fallback(tmp_path):
    """Verify decrypt failure of DB credential marks needs_reconnect and NEVER falls back to token file."""
    mock_repo = AsyncMock()
    hid = uuid.uuid4()
    uid = uuid.uuid4()

    db_cred = OAuthCredential(
        id=88,
        user_id=uid,
        household_id=hid,
        source="gmail",
        encrypted_access_token="corrupt-ciphertext-cannot-decrypt",
        encrypted_refresh_token="corrupt-refresh",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        is_valid=True,
        account_email="corrupt@gmail.com",
    )
    mock_repo.get_oauth_credential.return_value = db_cred

    # Create token.json file to prove it is NOT accessed
    token_file = tmp_path / "token.json"
    token_file.write_text('{"token": "fallback-token", "refresh_token": "fallback-refresh"}')

    with patch.dict("os.environ", {"GMAIL_TOKEN_PATH": str(token_file)}):
        with pytest.raises(OAuthDecryptionError) as exc_info:
            await GmailClient.for_household(household_id=hid, repo=mock_repo)

        assert "Failed to decrypt stored credentials" in str(exc_info.value)

        # Verified: DB credential marked invalid
        mock_repo.mark_oauth_credential_invalid.assert_awaited_once_with(credential_id=88)
        # Verified: Ingress config marked needs_reconnect with plain error
        mock_repo.update_ingress_config_status.assert_awaited_once_with(
            household_id=hid,
            status="needs_reconnect",
            error="Failed to decrypt stored credentials. Reconnection required.",
            provider="gmail",
        )


@pytest.mark.asyncio
async def test_sync_service_on_db_decrypt_failure_transitions_to_needs_reconnect(tmp_path):
    """Verify sync_service handles DB decrypt failure by marking needs_reconnect without using file fallback."""
    mock_repo = AsyncMock()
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

    db_cred = OAuthCredential(
        id=77,
        user_id=uid,
        household_id=hid,
        source="gmail",
        encrypted_access_token="bad-ciphertext",
        encrypted_refresh_token="bad-refresh",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        is_valid=True,
        account_email="bad@gmail.com",
    )
    mock_repo.get_oauth_credential.return_value = db_cred

    token_file = tmp_path / "token.json"
    token_file.write_text('{"token": "fallback-token"}')

    with patch.dict("os.environ", {"GMAIL_TOKEN_PATH": str(token_file)}):
        sync = IngressSyncService(repository=mock_repo, email_client=None, parser=None)
        res = await sync.execute_job(job)

        assert res["success"] is False
        assert res["status"] == "needs_reconnect"
        assert res["error"] == "Failed to decrypt stored credentials. Reconnection required."

        # Verified: mark_job_status set to needs_reconnect
        mock_repo.mark_job_status.assert_awaited_once_with(
            job_id=job.id,
            status="needs_reconnect",
            interval_minutes=60,
            error="Failed to decrypt stored credentials. Reconnection required.",
        )


@pytest.mark.asyncio
async def test_sync_service_on_refresh_error_transitions_to_needs_reconnect():
    """Verify RefreshError marks credential invalid and status to needs_reconnect."""
    mock_repo = AsyncMock()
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
    mock_client.fetch_alert_messages.side_effect = RefreshError("invalid_grant: Token has been revoked.")

    sync = IngressSyncService(repository=mock_repo, email_client=mock_client, parser=None)
    res = await sync.execute_job(job)

    assert res["success"] is False
    assert res["status"] == "needs_reconnect"
    assert "token" not in res["error"].lower() or "revoked" in res["error"].lower()

    # Credential invalidated
    mock_repo.mark_oauth_credential_invalid.assert_awaited_once_with(
        household_id=hid,
        source="gmail",
    )
    # Config marked needs_reconnect
    mock_repo.mark_job_status.assert_awaited_once_with(
        job_id=job.id,
        status="needs_reconnect",
        interval_minutes=60,
        error="Gmail access revoked or expired. Reconnection required.",
    )


@pytest.mark.asyncio
async def test_sync_service_on_http_401_transitions_to_needs_reconnect():
    """Verify HTTP 401 marks credential invalid and status to needs_reconnect."""
    mock_repo = AsyncMock()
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
    resp = httplib2.Response({"status": 401})
    mock_client.fetch_alert_messages.side_effect = HttpError(resp, b"Unauthorized")

    sync = IngressSyncService(repository=mock_repo, email_client=mock_client, parser=None)
    res = await sync.execute_job(job)

    assert res["success"] is False
    assert res["status"] == "needs_reconnect"
    mock_repo.mark_oauth_credential_invalid.assert_awaited_once_with(
        household_id=hid,
        source="gmail",
    )
    mock_repo.mark_job_status.assert_awaited_once()


@pytest.mark.asyncio
async def test_sync_service_skips_needs_reconnect_status():
    """Verify a job in needs_reconnect state is skipped and not retried."""
    mock_repo = AsyncMock()
    hid = uuid.uuid4()
    job = IngressJob(
        id=uuid.uuid4(),
        household_id=hid,
        user_id=uuid.uuid4(),
        provider="gmail",
        interval_minutes=60,
        next_run_at=datetime.now(timezone.utc),
        status="needs_reconnect",
    )

    sync = IngressSyncService(repository=mock_repo, email_client=None, parser=None)
    res = await sync.execute_job(job)
    assert res["success"] is False
    assert res["skipped"] is True
    assert res["reason"] == "needs_reconnect"


@pytest.mark.asyncio
async def test_sync_service_skips_disconnected_status():
    """Verify a job in disconnected state is skipped and not retried."""
    mock_repo = AsyncMock()
    hid = uuid.uuid4()
    job = IngressJob(
        id=uuid.uuid4(),
        household_id=hid,
        user_id=uuid.uuid4(),
        provider="gmail",
        interval_minutes=60,
        next_run_at=datetime.now(timezone.utc),
        status="disconnected",
    )

    sync = IngressSyncService(repository=mock_repo, email_client=None, parser=None)
    res = await sync.execute_job(job)
    assert res["success"] is False
    assert res["skipped"] is True
    assert res["reason"] == "disconnected"


@pytest.mark.asyncio
async def test_multi_household_token_isolation():
    """Verify Household A's credentials are never used for Household B."""
    mock_repo = AsyncMock()
    hid_a = uuid.uuid4()
    hid_b = uuid.uuid4()

    cred_a = OAuthCredential(
        id=1,
        user_id=uuid.uuid4(),
        household_id=hid_a,
        source="gmail",
        encrypted_access_token=encrypt_key("token-household-A"),
        encrypted_refresh_token=encrypt_key("refresh-A"),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        is_valid=True,
    )
    cred_b = OAuthCredential(
        id=2,
        user_id=uuid.uuid4(),
        household_id=hid_b,
        source="gmail",
        encrypted_access_token=encrypt_key("token-household-B"),
        encrypted_refresh_token=encrypt_key("refresh-B"),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        is_valid=True,
    )

    async def get_cred(household_id, source="gmail"):
        if household_id == hid_a:
            return cred_a
        elif household_id == hid_b:
            return cred_b
        return None

    mock_repo.get_oauth_credential.side_effect = get_cred

    client_a = await GmailClient.for_household(household_id=hid_a, repo=mock_repo)
    client_b = await GmailClient.for_household(household_id=hid_b, repo=mock_repo)

    assert client_a.household_id == hid_a
    assert client_b.household_id == hid_b
    assert client_a.credential_id == 1
    assert client_b.credential_id == 2
    assert client_a._credentials.token == "token-household-A"
    assert client_b._credentials.token == "token-household-B"
    assert client_a._credentials.token != client_b._credentials.token


@pytest.mark.asyncio
async def test_native_ingress_repository_oauth_methods():
    """Verify NativeIngressRepository methods for oauth_credentials and ingress_configs."""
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

    # 1. get_oauth_credential
    mock_cursor.fetchone.return_value = {
        "id": 10,
        "user_id": str(uid),
        "household_id": str(hid),
        "source": "gmail",
        "encrypted_access_token": "enc_access",
        "encrypted_refresh_token": "enc_refresh",
        "expires_at": datetime.now(timezone.utc),
        "is_valid": True,
        "account_email": "test@gmail.com",
        "scopes": ["gmail.readonly"],
        "created_at": None,
        "updated_at": None,
    }
    cred = await repo.get_oauth_credential(household_id=hid, source="gmail")
    assert cred is not None
    assert cred.id == 10
    assert cred.household_id == hid
    assert "SELECT id, user_id, household_id" in mock_cursor.execute.call_args[0][0]

    # 2. update_oauth_credential
    await repo.update_oauth_credential(
        credential_id=10,
        encrypted_access_token="new_enc_access",
        expires_at=datetime.now(timezone.utc),
    )
    assert "UPDATE oauth_credentials" in mock_cursor.execute.call_args[0][0]

    # 3. mark_oauth_credential_invalid
    await repo.mark_oauth_credential_invalid(household_id=hid, source="gmail")
    assert "is_valid = FALSE" in mock_cursor.execute.call_args[0][0]

    # 4. update_ingress_config_status
    await repo.update_ingress_config_status(
        household_id=hid,
        status="needs_reconnect",
        error="Reconnection required",
    )
    assert "UPDATE ingress_configs" in mock_cursor.execute.call_args[0][0]


@pytest.mark.asyncio
async def test_scheduler_loop_picks_up_household_immediately_after_connect():
    """
    End-to-end integration test against real database:
    1. Household starts with no credentials -> ingress sync executes and backs off 60m (status='idle', next_run_at = now + 60m).
    2. While backed off, fetch_due_jobs() excludes the household (no busy-loop).
    3. User connects Gmail -> ensure_ingress_config_enabled is invoked -> resets status='idle' AND next_run_at = CURRENT_TIMESTAMP.
    4. On the very next scheduler run_once() / fetch_due_jobs() loop, the household is immediately picked up and executed.
    """
    from app.core.config import settings
    from app.infrastructure.persistence.db_pool import get_db_pool
    from app.infrastructure.persistence.native_repository import (
        NativeRepository as BackendNativeRepo,
    )
    from apps.ingress.src.application.scheduler_service import IngressSchedulerService
    from apps.ingress.src.infrastructure.persistence.db_pool import (
        get_ingress_db_pool,
    )

    suffix = uuid.uuid4().hex[:6]
    backend_pool = await get_db_pool()
    backend_repo = BackendNativeRepo(backend_pool)

    ingress_pool = await get_ingress_db_pool()
    ingress_repo = NativeIngressRepository(ingress_pool)

    user = await backend_repo.get_or_create_user(f"sched_test_{suffix}")
    household_id_str = await backend_repo.get_primary_household_id(user.id)
    hid = uuid.UUID(household_id_str)
    uid = uuid.UUID(user.id)

    # Setup ingress_configs row due now
    now_utc = datetime.now(timezone.utc)
    async with ingress_pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO ingress_configs (household_id, user_id, provider, is_enabled, interval_minutes, status, next_run_at)
                    VALUES (%s, %s, 'gmail', TRUE, 60, 'idle', CURRENT_TIMESTAMP - interval '1 minute')
                    ON CONFLICT (household_id, provider) DO UPDATE SET
                        is_enabled = TRUE,
                        status = 'idle',
                        next_run_at = CURRENT_TIMESTAMP - interval '1 minute';
                    """,
                    (hid, uid),
                )

    # 1. First scheduler run without credentials: should skip and back off next_run_at by 60m
    sync_service = IngressSyncService(repository=ingress_repo, email_client=None, parser=None)
    scheduler = IngressSchedulerService(repository=ingress_repo, sync_service=sync_service)

    # Job is due initially
    due = await ingress_repo.fetch_due_jobs()
    our_jobs = [j for j in due if j.household_id == hid]
    assert len(our_jobs) == 1

    # Run once
    results = await scheduler.run_once()
    assert any(r.get("reason") == "no_credentials" for r in results)

    # 2. Verify household is backed off: NOT picked up by fetch_due_jobs
    due_after_backoff = await ingress_repo.fetch_due_jobs()
    assert not any(j.household_id == hid for j in due_after_backoff)

    # 3. User connects Gmail -> backend saves credential and calls ensure_ingress_config_enabled
    await backend_repo.upsert_oauth_credential(
        user_id=str(uid),
        household_id=str(hid),
        source="gmail",
        encrypted_access_token=encrypt_key("valid-token"),
        encrypted_refresh_token=encrypt_key("valid-refresh"),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        account_email=f"user_{suffix}@gmail.com",
    )
    await backend_repo.ensure_ingress_config_enabled(
        household_id=str(hid),
        user_id=str(uid),
        provider="gmail",
    )

    # 4. In the very next scheduler loop, household is immediately picked up!
    due_after_connect = await ingress_repo.fetch_due_jobs()
    picked_up = [j for j in due_after_connect if j.household_id == hid]
    assert len(picked_up) == 1
    assert picked_up[0].household_id == hid
    assert picked_up[0].status == "idle"


@pytest.mark.asyncio
async def test_needs_reconnect_household_resumes_after_reconnect():
    """
    End-to-end integration test against real database:
    1. Household has auth failure -> transitions to needs_reconnect.
    2. fetch_due_jobs() excludes the household while in needs_reconnect.
    3. User reconnects via ensure_ingress_config_enabled -> status reset to 'idle' and next_run_at = CURRENT_TIMESTAMP.
    4. Household immediately picked up again in due jobs.
    """
    from app.infrastructure.persistence.db_pool import get_db_pool
    from app.infrastructure.persistence.native_repository import (
        NativeRepository as BackendNativeRepo,
    )
    from apps.ingress.src.infrastructure.persistence.db_pool import (
        get_ingress_db_pool,
    )

    suffix = uuid.uuid4().hex[:6]
    backend_pool = await get_db_pool()
    backend_repo = BackendNativeRepo(backend_pool)
    ingress_pool = await get_ingress_db_pool()
    ingress_repo = NativeIngressRepository(ingress_pool)

    user = await backend_repo.get_or_create_user(f"reconn_test_{suffix}")
    household_id_str = await backend_repo.get_primary_household_id(user.id)
    hid = uuid.UUID(household_id_str)
    uid = uuid.UUID(user.id)

    # 1. Set config to needs_reconnect
    async with ingress_pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO ingress_configs (household_id, user_id, provider, is_enabled, interval_minutes, status, next_run_at)
                    VALUES (%s, %s, 'gmail', TRUE, 60, 'needs_reconnect', CURRENT_TIMESTAMP - interval '10 minutes')
                    ON CONFLICT (household_id, provider) DO UPDATE SET
                        is_enabled = TRUE,
                        status = 'needs_reconnect',
                        next_run_at = CURRENT_TIMESTAMP - interval '10 minutes';
                    """,
                    (hid, uid),
                )

    # 2. Excluded from due jobs while in needs_reconnect
    due_jobs = await ingress_repo.fetch_due_jobs()
    assert not any(j.household_id == hid for j in due_jobs)

    # 3. User reconnects Gmail -> backend enables config
    await backend_repo.ensure_ingress_config_enabled(
        household_id=str(hid),
        user_id=str(uid),
        provider="gmail",
    )

    # 4. Household resumes and is immediately picked up!
    due_jobs_after = await ingress_repo.fetch_due_jobs()
    resumed = [j for j in due_jobs_after if j.household_id == hid]
    assert len(resumed) == 1
    assert resumed[0].status == "idle"


@pytest.mark.asyncio
async def test_decrypt_failure_transitions_to_needs_reconnect_real_db(tmp_path):
    """
    Integration test against real database:
    DB credential with corrupt ciphertext raises OAuthDecryptionError,
    marks credential invalid and ingress_config needs_reconnect in DB,
    and never falls back to token file.
    """
    from app.infrastructure.persistence.db_pool import get_db_pool
    from app.infrastructure.persistence.native_repository import (
        NativeRepository as BackendNativeRepo,
    )
    from apps.ingress.src.infrastructure.persistence.db_pool import (
        get_ingress_db_pool,
    )

    suffix = uuid.uuid4().hex[:6]
    backend_pool = await get_db_pool()
    backend_repo = BackendNativeRepo(backend_pool)
    ingress_pool = await get_ingress_db_pool()
    ingress_repo = NativeIngressRepository(ingress_pool)

    user = await backend_repo.get_or_create_user(f"decrypt_fail_{suffix}")
    household_id_str = await backend_repo.get_primary_household_id(user.id)
    hid = uuid.UUID(household_id_str)
    uid = uuid.UUID(user.id)

    # Insert corrupt credential
    async with ingress_pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO oauth_credentials (
                        user_id, household_id, source, encrypted_access_token,
                        encrypted_refresh_token, expires_at, is_valid
                    ) VALUES (%s, %s, 'gmail', 'invalid-corrupt-ciphertext', 'invalid-corrupt-refresh', CURRENT_TIMESTAMP + interval '1 hour', TRUE);
                    """,
                    (uid, hid),
                )
                await cur.execute(
                    """
                    INSERT INTO ingress_configs (
                        household_id, user_id, provider, is_enabled, interval_minutes, status, next_run_at
                    ) VALUES (%s, %s, 'gmail', TRUE, 60, 'idle', CURRENT_TIMESTAMP - interval '1 minute')
                    ON CONFLICT (household_id, provider) DO UPDATE SET
                        status = 'idle',
                        is_enabled = TRUE,
                        next_run_at = CURRENT_TIMESTAMP - interval '1 minute';
                    """,
                    (hid, uid),
                )

    # Provide a valid token.json to ensure it is NOT used as fallback
    token_file = tmp_path / "token.json"
    token_file.write_text('{"token": "fallback-should-not-be-used"}')

    with patch.dict("os.environ", {"GMAIL_TOKEN_PATH": str(token_file)}):
        with pytest.raises(OAuthDecryptionError):
            await GmailClient.for_household(household_id=hid, repo=ingress_repo)

    # Check DB state
    cred = await ingress_repo.get_oauth_credential(household_id=hid, source="gmail")
    assert cred is None  # get_oauth_credential filters for is_valid = TRUE

    # Verify ingress_config transitioned to needs_reconnect in DB
    async with ingress_pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT status, last_error FROM ingress_configs WHERE household_id = %s AND provider = 'gmail';",
                (hid,),
            )
            row = await cur.fetchone()
            assert row is not None
            assert row[0] == "needs_reconnect"
            assert "Failed to decrypt" in row[1]

    # Verify excluded from due jobs
    due = await ingress_repo.fetch_due_jobs()
    assert not any(j.household_id == hid for j in due)


@pytest.mark.asyncio
async def test_two_households_token_isolation_real_db():
    """
    Integration test against real database:
    Two distinct households store different encrypted OAuth tokens.
    Loading credentials for each household retrieves ONLY that household's token.
    """
    from app.infrastructure.persistence.db_pool import get_db_pool
    from app.infrastructure.persistence.native_repository import (
        NativeRepository as BackendNativeRepo,
    )
    from apps.ingress.src.infrastructure.persistence.db_pool import (
        get_ingress_db_pool,
    )

    suffix_a = uuid.uuid4().hex[:6]
    suffix_b = uuid.uuid4().hex[:6]
    backend_pool = await get_db_pool()
    backend_repo = BackendNativeRepo(backend_pool)
    ingress_pool = await get_ingress_db_pool()
    ingress_repo = NativeIngressRepository(ingress_pool)

    user_a = await backend_repo.get_or_create_user(f"tenant_a_{suffix_a}")
    hid_a_str = await backend_repo.get_primary_household_id(user_a.id)
    hid_a = uuid.UUID(hid_a_str)

    user_b = await backend_repo.get_or_create_user(f"tenant_b_{suffix_b}")
    hid_b_str = await backend_repo.get_primary_household_id(user_b.id)
    hid_b = uuid.UUID(hid_b_str)

    token_a = f"access-token-house-A-{suffix_a}"
    token_b = f"access-token-house-B-{suffix_b}"

    await backend_repo.upsert_oauth_credential(
        user_id=user_a.id,
        household_id=str(hid_a),
        source="gmail",
        encrypted_access_token=encrypt_key(token_a),
        encrypted_refresh_token=encrypt_key(f"refresh-A-{suffix_a}"),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        account_email=f"alpha_{suffix_a}@gmail.com",
    )

    await backend_repo.upsert_oauth_credential(
        user_id=user_b.id,
        household_id=str(hid_b),
        source="gmail",
        encrypted_access_token=encrypt_key(token_b),
        encrypted_refresh_token=encrypt_key(f"refresh-B-{suffix_b}"),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        account_email=f"beta_{suffix_b}@gmail.com",
    )

    client_a = await GmailClient.for_household(household_id=hid_a, repo=ingress_repo)
    client_b = await GmailClient.for_household(household_id=hid_b, repo=ingress_repo)

    assert client_a is not None
    assert client_b is not None
    assert client_a._credentials.token == token_a
    assert client_b._credentials.token == token_b
    assert client_a._credentials.token != client_b._credentials.token


@pytest.mark.asyncio
async def test_token_refresh_persists_ciphertext_and_prevents_clobber_real_db():
    """
    Integration test against real database:
    1. Refresh persists encrypted ciphertext (never plaintext) in DB.
    2. Concurrent refresh safety: updating with an older expiry does not clobber
       a concurrent refresh from oauth_daemon with a newer expiry.
    """
    from app.core.crypto import decrypt_key
    from app.infrastructure.persistence.db_pool import get_db_pool
    from app.infrastructure.persistence.native_repository import (
        NativeRepository as BackendNativeRepo,
    )
    from apps.ingress.src.infrastructure.persistence.db_pool import (
        get_ingress_db_pool,
    )

    suffix = uuid.uuid4().hex[:6]
    backend_pool = await get_db_pool()
    backend_repo = BackendNativeRepo(backend_pool)
    ingress_pool = await get_ingress_db_pool()
    ingress_repo = NativeIngressRepository(ingress_pool)

    user = await backend_repo.get_or_create_user(f"refresh_clobber_{suffix}")
    hid_str = await backend_repo.get_primary_household_id(user.id)
    hid = uuid.UUID(hid_str)

    # Initial token: expired 10 minutes ago
    t_initial = datetime.now(timezone.utc) - timedelta(minutes=10)
    await backend_repo.upsert_oauth_credential(
        user_id=user.id,
        household_id=str(hid),
        source="gmail",
        encrypted_access_token=encrypt_key("old-expired-token"),
        encrypted_refresh_token=encrypt_key("refresh-token"),
        expires_at=t_initial,
        account_email=f"user_{suffix}@gmail.com",
    )

    db_cred = await ingress_repo.get_oauth_credential(household_id=hid, source="gmail")
    assert db_cred is not None
    cred_id = db_cred.id

    # 1. Ingress updates with new token expiring at T1 (now + 1 hour)
    t1 = datetime.now(timezone.utc) + timedelta(hours=1)
    new_token_ingress = f"ingress-refreshed-token-{suffix}"
    enc_access_ingress = encrypt_key(new_token_ingress)

    await ingress_repo.update_oauth_credential(
        credential_id=cred_id,
        encrypted_access_token=enc_access_ingress,
        expires_at=t1,
    )

    # Verify ciphertext in DB
    cred_after_ingress = await ingress_repo.get_oauth_credential(household_id=hid, source="gmail")
    assert cred_after_ingress is not None
    assert cred_after_ingress.encrypted_access_token != new_token_ingress  # Encrypted, not plaintext
    assert decrypt_key(cred_after_ingress.encrypted_access_token) == new_token_ingress

    # 2. Daemon concurrently refreshes token with newer expiry T2 (now + 2 hours)
    t2 = datetime.now(timezone.utc) + timedelta(hours=2)
    token_daemon_newer = f"daemon-refreshed-token-{suffix}"
    enc_access_daemon = encrypt_key(token_daemon_newer)

    await backend_repo.update_oauth_credential(
        cred_id=cred_id,
        encrypted_access_token=enc_access_daemon,
        expires_at=t2,
        is_valid=True,
    )

    # Verify daemon's update is in DB
    cred_after_daemon = await ingress_repo.get_oauth_credential(household_id=hid, source="gmail")
    assert decrypt_key(cred_after_daemon.encrypted_access_token) == token_daemon_newer

    # 3. Ingress worker with stale/older refresh (expiry T1) tries to update DB:
    # Must NOT clobber daemon's newer token because T1 < T2
    stale_ingress_token = f"stale-ingress-token-{suffix}"
    await ingress_repo.update_oauth_credential(
        credential_id=cred_id,
        encrypted_access_token=encrypt_key(stale_ingress_token),
        expires_at=t1,  # older than T2
    )

    # Verify DB still holds daemon's newer token and expiry T2 (NOT clobbered!)
    cred_final = await ingress_repo.get_oauth_credential(household_id=hid, source="gmail")
    assert cred_final is not None
    assert decrypt_key(cred_final.encrypted_access_token) == token_daemon_newer
    assert cred_final.expires_at == cred_after_daemon.expires_at


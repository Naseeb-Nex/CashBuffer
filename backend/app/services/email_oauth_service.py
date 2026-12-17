"""Gmail OAuth service: 3-legged OAuth, Fernet token sealing, refresh, and disconnect."""
from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from urllib.parse import urlencode

import httpx
import jwt
from cryptography.fernet import InvalidToken, MultiFernet
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.fernet_keys import email_secrets_fernet
from app.models.email_ingestion import (
    EmailConnection,
    EmailIngestionConfig,
    EmailIngestionRun,
)
from app.schemas.email_ingestion import GmailStatusRead

logger = logging.getLogger(__name__)

GMAIL_SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
GMAIL_PROFILE_URL = "https://gmail.googleapis.com/gmail/v1/users/me/profile"


class SealBroken(Exception):
    """Stored OAuth token could not be decrypted."""


def _fernet() -> MultiFernet:
    settings = get_settings()
    keys = [settings.secret_key.get_secret_value(), *settings.secret_key_fallbacks]
    return MultiFernet([email_secrets_fernet(k) for k in dict.fromkeys(keys)])


def seal_token(plaintext: str) -> str:
    return _fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def unseal_token(ciphertext: str) -> str:
    try:
        return _fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError) as exc:
        raise SealBroken("Stored OAuth token cannot be decrypted") from exc


def mask_email(email: Optional[str]) -> str:
    if not email or "@" not in email:
        return "***"
    local, domain = email.split("@", 1)
    if len(local) <= 2:
        masked = local[0] + "***"
    else:
        masked = local[0] + "***" + local[-1]
    return f"{masked}@{domain}"


def _state_secret() -> str:
    settings = get_settings()
    raw = settings.secret_key.get_secret_value()
    return hmac.new(raw.encode("utf-8"), b"email_oauth_state_v1", hashlib.sha256).hexdigest()


def generate_state(user_id: uuid.UUID, workspace_id: uuid.UUID) -> str:
    payload = {
        "sub": str(user_id),
        "user_id": str(user_id),
        "workspace_id": str(workspace_id),
        "nonce": secrets.token_urlsafe(16),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=10),
    }
    return jwt.encode(payload, _state_secret(), algorithm="HS256")


def verify_state(state: str) -> dict[str, Any]:
    payload = jwt.decode(state, _state_secret(), algorithms=["HS256"], options={"verify_exp": True})
    if not payload.get("user_id") or not payload.get("workspace_id"):
        raise ValueError("State payload missing user_id or workspace_id")
    return payload


async def get_connection(
    session: AsyncSession, workspace_id: uuid.UUID, provider: str = "gmail"
) -> Optional[EmailConnection]:
    res = await session.execute(
        select(EmailConnection).where(
            EmailConnection.workspace_id == workspace_id,
            EmailConnection.provider == provider,
        )
    )
    return res.scalar_one_or_none()


async def get_status(session: AsyncSession, workspace_id: uuid.UUID) -> GmailStatusRead:
    conn = await get_connection(session, workspace_id, "gmail")
    cfg_res = await session.execute(
        select(EmailIngestionConfig).where(EmailIngestionConfig.workspace_id == workspace_id)
    )
    config = cfg_res.scalar_one_or_none()

    run_res = await session.execute(
        select(EmailIngestionRun)
        .where(EmailIngestionRun.workspace_id == workspace_id)
        .order_by(EmailIngestionRun.started_at.desc())
        .limit(1)
    )
    last_run = run_res.scalar_one_or_none()

    last_synced_at = config.last_run_at if config else None
    interval_minutes = config.interval_minutes if config else 60
    is_enabled = config.is_enabled if config else False
    last_error = (conn.last_error if conn and not conn.is_valid else None) or (
        config.last_error if config else None
    )

    if not conn or not conn.encrypted_refresh_token:
        return GmailStatusRead(
            connected=False,
            status="not_connected",
            account_email=None,
            last_synced_at=last_synced_at,
            last_run_status=last_run.status if last_run else None,
            interval_minutes=interval_minutes,
            is_enabled=is_enabled,
            last_error=last_error,
        )

    if not conn.is_valid:
        return GmailStatusRead(
            connected=False,
            status="needs_reconnect",
            account_email=conn.account_email,
            last_synced_at=last_synced_at,
            last_run_status=last_run.status if last_run else None,
            interval_minutes=interval_minutes,
            is_enabled=is_enabled,
            last_error=last_error,
        )

    return GmailStatusRead(
        connected=True,
        status="connected",
        account_email=conn.account_email,
        last_synced_at=last_synced_at,
        last_run_status=last_run.status if last_run else None,
        interval_minutes=interval_minutes,
        is_enabled=is_enabled,
        last_error=last_error,
    )


def get_authorize_url(user_id: uuid.UUID, workspace_id: uuid.UUID) -> str:
    settings = get_settings()
    client_secret = settings.google_client_secret.get_secret_value()
    if not settings.google_client_id or not client_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Gmail OAuth is not configured on the server",
        )
    state = generate_state(user_id=user_id, workspace_id=workspace_id)
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_oauth_redirect_uri,
        "response_type": "code",
        "scope": " ".join(GMAIL_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


async def handle_callback(
    session: AsyncSession,
    code: Optional[str],
    state: Optional[str],
    error: Optional[str] = None,
    http_client: Optional[httpx.AsyncClient] = None,
) -> str:
    settings = get_settings()
    base_url = settings.frontend_url.rstrip("/")
    settings_url = f"{base_url}/workspace/settings"

    if error:
        logger.warning("Gmail OAuth callback error: %s", error)
        return f"{settings_url}?gmail_error={error}"

    if not state:
        return f"{settings_url}?gmail_error=invalid_state"

    try:
        state_data = verify_state(state)
        user_id = uuid.UUID(state_data["user_id"])
        workspace_id = uuid.UUID(state_data["workspace_id"])
    except Exception:
        return f"{settings_url}?gmail_error=invalid_state"

    if not code:
        return f"{settings_url}?gmail_error=missing_code"

    payload = {
        "client_id": settings.google_client_id,
        "client_secret": settings.google_client_secret.get_secret_value(),
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": settings.google_oauth_redirect_uri,
    }

    async def _post_token() -> httpx.Response:
        if http_client is not None:
            return await http_client.post(GOOGLE_TOKEN_URL, data=payload)
        async with httpx.AsyncClient(timeout=15.0) as client:
            return await client.post(GOOGLE_TOKEN_URL, data=payload)

    try:
        token_resp = await _post_token()
    except Exception as exc:
        logger.error("Gmail token exchange network error: %s", exc)
        return f"{settings_url}?gmail_error=token_exchange_failed"

    if token_resp.status_code != 200:
        logger.error("Gmail token exchange failed with status %d", token_resp.status_code)
        return f"{settings_url}?gmail_error=token_exchange_failed"

    token_json = token_resp.json()
    access_token = token_json.get("access_token")
    refresh_token = token_json.get("refresh_token")
    expires_in = int(token_json.get("expires_in", 3600))
    scopes = token_json.get("scope", "").split() if token_json.get("scope") else list(GMAIL_SCOPES)

    if not access_token:
        return f"{settings_url}?gmail_error=token_exchange_failed"

    existing = await get_connection(session, workspace_id, "gmail")
    if not refresh_token:
        if existing and existing.encrypted_refresh_token:
            encrypted_refresh = existing.encrypted_refresh_token
        else:
            logger.warning("No refresh token returned by Google for workspace %s", workspace_id)
            return f"{settings_url}?gmail_error=no_refresh_token"
    else:
        encrypted_refresh = seal_token(refresh_token)

    encrypted_access = seal_token(access_token)
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

    # Fetch connected Gmail address via Gmail profile (requires only gmail.readonly)
    account_email: Optional[str] = None

    async def _get_profile() -> httpx.Response:
        headers = {"Authorization": f"Bearer {access_token}"}
        if http_client is not None:
            return await http_client.get(GMAIL_PROFILE_URL, headers=headers)
        async with httpx.AsyncClient(timeout=10.0) as client:
            return await client.get(GMAIL_PROFILE_URL, headers=headers)

    try:
        profile_resp = await _get_profile()
        if profile_resp.status_code == 200:
            account_email = profile_resp.json().get("emailAddress")
    except Exception as exc:
        logger.warning("Failed to fetch Gmail profile email: %s", exc)

    now = datetime.now(timezone.utc)
    if existing:
        existing.user_id = user_id
        existing.account_email = account_email or existing.account_email
        existing.encrypted_access_token = encrypted_access
        existing.encrypted_refresh_token = encrypted_refresh
        existing.expires_at = expires_at
        existing.scopes = scopes
        existing.is_valid = True
        existing.last_error = None
        existing.updated_at = now
    else:
        session.add(
            EmailConnection(
                workspace_id=workspace_id,
                user_id=user_id,
                provider="gmail",
                account_email=account_email,
                encrypted_access_token=encrypted_access,
                encrypted_refresh_token=encrypted_refresh,
                expires_at=expires_at,
                scopes=scopes,
                is_valid=True,
                last_error=None,
            )
        )

    cfg_res = await session.execute(
        select(EmailIngestionConfig).where(EmailIngestionConfig.workspace_id == workspace_id)
    )
    config = cfg_res.scalar_one_or_none()
    if config is None:
        session.add(
            EmailIngestionConfig(
                workspace_id=workspace_id,
                is_enabled=True,
                interval_minutes=60,
                next_run_at=now + timedelta(minutes=60),
            )
        )
    else:
        config.is_enabled = True
        config.last_error = None
        if config.next_run_at is None:
            config.next_run_at = now + timedelta(minutes=config.interval_minutes)

    await session.commit()
    logger.info("Connected Gmail for workspace %s (%s)", workspace_id, mask_email(account_email))
    return f"{settings_url}?gmail=connected"


async def disconnect(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    http_client: Optional[httpx.AsyncClient] = None,
) -> None:
    conn = await get_connection(session, workspace_id, "gmail")
    if conn and conn.encrypted_access_token:
        try:
            raw_token = unseal_token(conn.encrypted_access_token)
            if http_client is not None:
                await http_client.post(GOOGLE_REVOKE_URL, params={"token": raw_token})
            else:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    await client.post(GOOGLE_REVOKE_URL, params={"token": raw_token})
        except Exception as exc:
            logger.warning("Best-effort Google token revoke failed: %s", exc)

    if conn:
        conn.encrypted_access_token = None
        conn.encrypted_refresh_token = None
        conn.is_valid = False
        conn.last_error = None
        conn.updated_at = datetime.now(timezone.utc)

    cfg_res = await session.execute(
        select(EmailIngestionConfig).where(EmailIngestionConfig.workspace_id == workspace_id)
    )
    config = cfg_res.scalar_one_or_none()
    if config:
        config.is_enabled = False
        config.next_run_at = None

    await session.commit()


async def refresh_connection_token(
    session: AsyncSession,
    conn: EmailConnection,
    http_client: Optional[httpx.AsyncClient] = None,
) -> str:
    """Refresh an OAuth access token using the stored refresh token.

    Returns the fresh plaintext access token, or marks the connection invalid
    and raises SealBroken / RuntimeError if refresh fails.
    """
    settings = get_settings()
    if not conn.encrypted_refresh_token:
        conn.is_valid = False
        conn.last_error = "Missing refresh token; reconnect Gmail."
        await session.commit()
        raise RuntimeError(conn.last_error)

    try:
        refresh_token = unseal_token(conn.encrypted_refresh_token)
    except SealBroken:
        conn.is_valid = False
        conn.last_error = "Failed to decrypt stored credentials. Reconnect Gmail."
        await session.commit()
        raise

    payload = {
        "client_id": settings.google_client_id,
        "client_secret": settings.google_client_secret.get_secret_value(),
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }

    if http_client is not None:
        resp = await http_client.post(GOOGLE_TOKEN_URL, data=payload)
    else:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(GOOGLE_TOKEN_URL, data=payload)

    if resp.status_code != 200:
        err_text = resp.text[:300]
        if "invalid_grant" in err_text.lower() or resp.status_code in (400, 401):
            conn.is_valid = False
            conn.last_error = "Gmail authorization expired or revoked. Reconnect Gmail."
            await session.commit()
        raise RuntimeError(f"Token refresh failed ({resp.status_code})")

    data = resp.json()
    new_access = data.get("access_token")
    if not new_access:
        raise RuntimeError("Token refresh response missing access_token")

    expires_in = int(data.get("expires_in", 3600))
    conn.encrypted_access_token = seal_token(new_access)
    if data.get("refresh_token"):
        conn.encrypted_refresh_token = seal_token(data["refresh_token"])
    conn.expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
    conn.is_valid = True
    conn.last_error = None
    conn.updated_at = datetime.now(timezone.utc)
    await session.commit()
    return new_access


async def get_valid_access_token(
    session: AsyncSession,
    conn: EmailConnection,
    http_client: Optional[httpx.AsyncClient] = None,
) -> str:
    now = datetime.now(timezone.utc)
    expires_at = conn.expires_at
    if expires_at is not None and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if (
        conn.encrypted_access_token
        and expires_at is not None
        and expires_at > now + timedelta(minutes=5)
    ):
        return unseal_token(conn.encrypted_access_token)

    return await refresh_connection_token(session, conn, http_client=http_client)


async def refresh_expiring_tokens(session: AsyncSession, within_minutes: int = 15) -> int:
    """Refresh all valid connections expiring within `within_minutes`."""
    cutoff = datetime.now(timezone.utc) + timedelta(minutes=within_minutes)
    res = await session.execute(
        select(EmailConnection).where(
            EmailConnection.is_valid.is_(True),
            EmailConnection.encrypted_refresh_token.is_not(None),
        )
    )
    refreshed = 0
    for conn in res.scalars().all():
        exp = conn.expires_at
        if exp is not None and exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp is None or exp <= cutoff:
            try:
                await refresh_connection_token(session, conn)
                refreshed += 1
            except Exception as exc:
                logger.warning("Periodic token refresh failed for workspace %s: %s", conn.workspace_id, exc)
    return refreshed

"""Local authentication service (Argon2id, lockout, HS256 access JWT, refresh token families)."""

from __future__ import annotations

import asyncio
import functools
import hashlib
import math
import secrets
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt
import psycopg.errors
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.core.config import settings
from app.domain.models import User
from app.infrastructure.persistence.db_pool import get_db_pool
from app.infrastructure.persistence.native_repository import NativeRepository

MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128
MAX_FAILED_LOGIN_ATTEMPTS = 5
LOCKOUT_DURATION = timedelta(minutes=15)
ACCESS_TOKEN_TTL_SECONDS = 900
REFRESH_TOKEN_TTL = timedelta(days=14)

# Argon2id with argon2-cffi default RFC 9106 low-memory parameters (t=3, m=65536, p=4).
_password_hasher = PasswordHasher()


class LocalAuthError(Exception):
    """Base exception for local authentication errors."""


class InvalidCredentialsError(LocalAuthError):
    """Raised for unknown email, wrong password, locked account, or invalid/revoked refresh token."""


class EmailAlreadyRegisteredError(LocalAuthError):
    """Raised when attempting to register an email that already exists."""


class PasswordValidationError(ValueError, LocalAuthError):
    """Raised when a password violates length constraints."""


class RateLimitExceededError(LocalAuthError):
    """Raised when per-IP login rate limit is exceeded."""

    def __init__(self, retry_after: int) -> None:
        self.retry_after = retry_after
        super().__init__("Too many attempts")


# Shortcut: single-process only (in-memory sliding window; does not share state across workers).
class SlidingWindowRateLimiter:
    """Per-IP in-memory sliding-window rate limiter (single-process only)."""

    def __init__(self, max_attempts: int = 20, window_seconds: int = 60) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._attempts.get(key)
            if bucket is None:
                bucket = deque()
                self._attempts[key] = bucket
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_attempts:
                retry_after = max(1, math.ceil(bucket[0] + self.window_seconds - now))
                raise RateLimitExceededError(retry_after=retry_after)
            bucket.append(now)
            if len(self._attempts) > 10000:
                stale = [k for k, q in self._attempts.items() if not q or q[-1] <= cutoff]
                for k in stale:
                    del self._attempts[k]

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._attempts.clear()
            else:
                self._attempts.pop(key, None)


login_rate_limiter = SlidingWindowRateLimiter(max_attempts=20, window_seconds=60)


@dataclass(frozen=True)
class TokenPair:
    access_token: str
    access_expires_at: datetime
    refresh_token: str
    refresh_expires_at: datetime
    family_id: str
    session_id: str


@dataclass(frozen=True)
class RefreshResult:
    user: User
    tokens: TokenPair


@functools.lru_cache(maxsize=1)
def _get_dummy_hash() -> str:
    return _password_hasher.hash("dummy-password-for-constant-time-verify")


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id (RFC 9106 low-memory defaults)."""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    """Verify a password against an Argon2id hash, running a dummy verify when hash is absent."""
    target_hash = password_hash if password_hash else _get_dummy_hash()
    try:
        verified = _password_hasher.verify(target_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False
    return bool(verified) and bool(password_hash)


def _normalize_email(email: str) -> str:
    normalized = (email or "").strip().lower()
    if not normalized or "@" not in normalized or len(normalized) > 255:
        raise ValueError("Invalid email address")
    return normalized


def _validate_password(password: str) -> None:
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH or len(password) > MAX_PASSWORD_LENGTH:
        raise PasswordValidationError(
            f"Password must be between {MIN_PASSWORD_LENGTH} and {MAX_PASSWORD_LENGTH} characters"
        )


def _hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _row_to_user(row: dict) -> User:
    return User(
        id=str(row["id"]),
        idp_user_id=row["idp_user_id"],
        email=row["email"],
        telegram_chat_id=row.get("telegram_chat_id"),
        display_name=row.get("display_name"),
        auth_provider=row.get("auth_provider", "local"),
        created_at=row.get("created_at"),
        updated_at=row.get("updated_at"),
    )


async def _resolve_pool(db: NativeRepository | AsyncConnectionPool | None = None) -> AsyncConnectionPool:
    if isinstance(db, NativeRepository):
        return db.pool
    if isinstance(db, AsyncConnectionPool):
        return db
    pool = await get_db_pool()
    if pool is None:
        raise RuntimeError("Native psycopg 3 database connection pool is not available.")
    return pool


def _build_access_jwt(idp_user_id: str, now: datetime) -> tuple[str, datetime]:
    secret = settings.LOCAL_JWT_SECRET
    if not secret or len(secret) < 32:
        raise ValueError("LOCAL_JWT_SECRET must be at least 32 characters")
    iat = int(now.timestamp())
    exp = iat + ACCESS_TOKEN_TTL_SECONDS
    access_expires_at = datetime.fromtimestamp(exp, tz=timezone.utc)
    token = jwt.encode(
        {"sub": idp_user_id, "iat": iat, "exp": exp, "typ": "access"},
        secret,
        algorithm="HS256",
    )
    return token, access_expires_at


async def create_user(
    email: str,
    password: str,
    display_name: str | None = None,
    *,
    db: NativeRepository | AsyncConnectionPool | None = None,
) -> User:
    """Create a local user with Argon2id password hash and default household."""
    normalized_email = _normalize_email(email)
    _validate_password(password)
    clean_display_name = display_name.strip() if display_name and display_name.strip() else None

    pw_hash = await asyncio.to_thread(hash_password, password)
    user_id = str(uuid.uuid4())
    idp_user_id = f"local:{user_id}"
    pool = await _resolve_pool(db)

    try:
        async with pool.connection() as conn:
            async with conn.transaction():
                async with conn.cursor(row_factory=dict_row) as cur:
                    await cur.execute(
                        "SELECT id FROM users WHERE lower(email) = %s;",
                        (normalized_email,),
                    )
                    if await cur.fetchone():
                        raise EmailAlreadyRegisteredError("Email already registered")

                    await cur.execute(
                        """
                        INSERT INTO users (
                            id, idp_user_id, email, password_hash, auth_provider,
                            display_name, created_at, updated_at
                        )
                        VALUES (%s, %s, %s, %s, 'local', %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                        RETURNING id, idp_user_id, email, telegram_chat_id,
                                  display_name, auth_provider, created_at, updated_at;
                        """,
                        (user_id, idp_user_id, normalized_email, pw_hash, clean_display_name),
                    )
                    row = await cur.fetchone()
                    user = _row_to_user(row)

                    household_id = str(uuid.uuid4())
                    await cur.execute(
                        """
                        INSERT INTO households (id, name, created_by, created_at, updated_at)
                        VALUES (%s, %s, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
                        """,
                        (household_id, f"{idp_user_id}'s Household", user.id),
                    )
                    await cur.execute(
                        """
                        INSERT INTO household_members (household_id, user_id, role, joined_at)
                        VALUES (%s, %s, 'owner', CURRENT_TIMESTAMP)
                        ON CONFLICT (household_id, user_id) DO NOTHING;
                        """,
                        (household_id, user.id),
                    )
                    return user
    except psycopg.errors.UniqueViolation as exc:
        raise EmailAlreadyRegisteredError("Email already registered") from exc


async def authenticate(
    email: str,
    password: str,
    ip: str | None = None,
    *,
    db: NativeRepository | AsyncConnectionPool | None = None,
) -> User:
    """Authenticate a local user by email and password with 5-failure 15-minute lockout."""
    if ip:
        login_rate_limiter.check(ip)

    normalized_email = (email or "").strip().lower()
    if not normalized_email or not password:
        await asyncio.to_thread(verify_password, password or "", None)
        raise InvalidCredentialsError("Invalid credentials")

    pool = await _resolve_pool(db)
    auth_failed = False
    authenticated_user: User | None = None

    async with pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(
                    """
                    SELECT id, idp_user_id, email, telegram_chat_id, password_hash,
                           auth_provider, failed_login_count, locked_until,
                           display_name, created_at, updated_at
                    FROM users
                    WHERE lower(email) = %s AND auth_provider = 'local'
                    FOR UPDATE;
                    """,
                    (normalized_email,),
                )
                row = await cur.fetchone()
                now = datetime.now(timezone.utc)
                is_locked = bool(row and row["locked_until"] is not None and row["locked_until"] > now)

                password_ok = await asyncio.to_thread(
                    verify_password,
                    password,
                    row["password_hash"] if row else None,
                )

                if row is None or is_locked:
                    auth_failed = True
                elif not password_ok:
                    prev_count = 0 if row["locked_until"] is not None else int(row["failed_login_count"] or 0)
                    new_count = prev_count + 1
                    new_locked_until = (now + LOCKOUT_DURATION) if new_count >= MAX_FAILED_LOGIN_ATTEMPTS else None
                    await cur.execute(
                        """
                        UPDATE users
                        SET failed_login_count = %s,
                            locked_until = %s,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s;
                        """,
                        (new_count, new_locked_until, row["id"]),
                    )
                    auth_failed = True
                else:
                    await cur.execute(
                        """
                        UPDATE users
                        SET failed_login_count = 0,
                            locked_until = NULL,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s
                        RETURNING id, idp_user_id, email, telegram_chat_id,
                                  display_name, auth_provider, created_at, updated_at;
                        """,
                        (row["id"],),
                    )
                    updated_row = await cur.fetchone()
                    authenticated_user = _row_to_user(updated_row)

    if auth_failed or authenticated_user is None:
        raise InvalidCredentialsError("Invalid credentials")
    return authenticated_user


async def issue_tokens(
    user: User,
    *,
    user_agent: str | None = None,
    ip: str | None = None,
    family_id: str | None = None,
    db: NativeRepository | AsyncConnectionPool | None = None,
) -> TokenPair:
    """Issue an HS256 access JWT (15m) and opaque refresh token (14d) stored hashed in auth_sessions."""
    now = datetime.now(timezone.utc)
    access_token, access_expires_at = _build_access_jwt(user.idp_user_id, now)
    refresh_token = secrets.token_urlsafe(48)
    token_hash = _hash_refresh_token(refresh_token)
    refresh_expires_at = now + REFRESH_TOKEN_TTL
    session_id = str(uuid.uuid4())
    resolved_family_id = family_id or str(uuid.uuid4())

    pool = await _resolve_pool(db)
    async with pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO auth_sessions (
                        id, user_id, family_id, token_hash, created_at, expires_at, user_agent, ip
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                    """,
                    (
                        session_id,
                        user.id,
                        resolved_family_id,
                        token_hash,
                        now,
                        refresh_expires_at,
                        user_agent,
                        ip,
                    ),
                )

    return TokenPair(
        access_token=access_token,
        access_expires_at=access_expires_at,
        refresh_token=refresh_token,
        refresh_expires_at=refresh_expires_at,
        family_id=resolved_family_id,
        session_id=session_id,
    )


async def rotate_refresh(
    token: str,
    *,
    user_agent: str | None = None,
    ip: str | None = None,
    db: NativeRepository | AsyncConnectionPool | None = None,
) -> RefreshResult:
    """Rotate a refresh token; reuse of a rotated or revoked token revokes the entire family."""
    if not token:
        raise InvalidCredentialsError("Invalid credentials")

    token_hash = _hash_refresh_token(token)
    pool = await _resolve_pool(db)
    invalid_reason = False
    result: RefreshResult | None = None

    async with pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(
                    """
                    SELECT s.id, s.user_id, s.family_id, s.expires_at, s.rotated_at, s.revoked_at,
                           u.idp_user_id, u.email, u.telegram_chat_id, u.display_name,
                           u.auth_provider, u.created_at AS user_created_at, u.updated_at AS user_updated_at
                    FROM auth_sessions s
                    JOIN users u ON u.id = s.user_id
                    WHERE s.token_hash = %s
                    FOR UPDATE OF s;
                    """,
                    (token_hash,),
                )
                row = await cur.fetchone()
                now = datetime.now(timezone.utc)

                if row is None:
                    invalid_reason = True
                elif row["rotated_at"] is not None or row["revoked_at"] is not None:
                    await cur.execute(
                        """
                        UPDATE auth_sessions
                        SET revoked_at = COALESCE(revoked_at, CURRENT_TIMESTAMP)
                        WHERE family_id = %s;
                        """,
                        (row["family_id"],),
                    )
                    invalid_reason = True
                elif row["expires_at"] <= now:
                    invalid_reason = True
                else:
                    await cur.execute(
                        """
                        UPDATE auth_sessions
                        SET rotated_at = CURRENT_TIMESTAMP
                        WHERE id = %s;
                        """,
                        (row["id"],),
                    )
                    user = User(
                        id=str(row["user_id"]),
                        idp_user_id=row["idp_user_id"],
                        email=row["email"],
                        telegram_chat_id=row["telegram_chat_id"],
                        display_name=row["display_name"],
                        auth_provider=row["auth_provider"],
                        created_at=row["user_created_at"],
                        updated_at=row["user_updated_at"],
                    )
                    access_token, access_expires_at = _build_access_jwt(user.idp_user_id, now)
                    new_refresh_token = secrets.token_urlsafe(48)
                    new_token_hash = _hash_refresh_token(new_refresh_token)
                    refresh_expires_at = now + REFRESH_TOKEN_TTL
                    new_session_id = str(uuid.uuid4())
                    family_id = str(row["family_id"])

                    await cur.execute(
                        """
                        INSERT INTO auth_sessions (
                            id, user_id, family_id, token_hash, created_at, expires_at, user_agent, ip
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                        """,
                        (
                            new_session_id,
                            user.id,
                            family_id,
                            new_token_hash,
                            now,
                            refresh_expires_at,
                            user_agent,
                            ip,
                        ),
                    )
                    result = RefreshResult(
                        user=user,
                        tokens=TokenPair(
                            access_token=access_token,
                            access_expires_at=access_expires_at,
                            refresh_token=new_refresh_token,
                            refresh_expires_at=refresh_expires_at,
                            family_id=family_id,
                            session_id=new_session_id,
                        ),
                    )

    if invalid_reason or result is None:
        raise InvalidCredentialsError("Invalid credentials")
    return result


async def revoke_family(
    family_id: str,
    *,
    db: NativeRepository | AsyncConnectionPool | None = None,
) -> int:
    """Revoke all sessions in a refresh token family."""
    try:
        uuid.UUID(str(family_id))
    except ValueError:
        return 0

    pool = await _resolve_pool(db)
    async with pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    UPDATE auth_sessions
                    SET revoked_at = COALESCE(revoked_at, CURRENT_TIMESTAMP)
                    WHERE family_id = %s AND revoked_at IS NULL;
                    """,
                    (str(family_id),),
                )
                return cur.rowcount


async def revoke_family_by_token(
    token: str,
    *,
    db: NativeRepository | AsyncConnectionPool | None = None,
) -> int:
    """Revoke the session family associated with a presented refresh token."""
    if not token:
        return 0
    token_hash = _hash_refresh_token(token)
    pool = await _resolve_pool(db)
    async with pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    UPDATE auth_sessions
                    SET revoked_at = COALESCE(revoked_at, CURRENT_TIMESTAMP)
                    WHERE family_id = (
                        SELECT family_id FROM auth_sessions WHERE token_hash = %s
                    )
                      AND revoked_at IS NULL;
                    """,
                    (token_hash,),
                )
                return cur.rowcount


async def revoke_all_for_user(
    user_id: str,
    *,
    db: NativeRepository | AsyncConnectionPool | None = None,
) -> int:
    """Revoke all active refresh sessions for a user (accepts users.id UUID or local:<uuid>)."""
    pool = await _resolve_pool(db)
    async with pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                resolved_user_id = await _resolve_user_uuid(cur, user_id)
                if resolved_user_id is None:
                    return 0
                await cur.execute(
                    """
                    UPDATE auth_sessions
                    SET revoked_at = COALESCE(revoked_at, CURRENT_TIMESTAMP)
                    WHERE user_id = %s AND revoked_at IS NULL;
                    """,
                    (resolved_user_id,),
                )
                return cur.rowcount


async def _resolve_user_uuid(cur, user_id: str) -> str | None:
    try:
        return str(uuid.UUID(str(user_id)))
    except ValueError:
        if str(user_id).startswith("local:"):
            await cur.execute(
                "SELECT id FROM users WHERE idp_user_id = %s;",
                (str(user_id),),
            )
            row = await cur.fetchone()
            if row:
                return str(row["id"] if isinstance(row, dict) else row[0])
        return None


async def change_password(
    user_id: str,
    current_password: str,
    new_password: str,
    *,
    db: NativeRepository | AsyncConnectionPool | None = None,
) -> None:
    """Verify current password, update to new Argon2id hash, and revoke all user sessions."""
    _validate_password(new_password)
    pool = await _resolve_pool(db)
    auth_failed = False

    async with pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor(row_factory=dict_row) as cur:
                resolved_user_id = await _resolve_user_uuid(cur, user_id)
                row = None
                if resolved_user_id is not None:
                    await cur.execute(
                        """
                        SELECT id, password_hash
                        FROM users
                        WHERE id = %s AND auth_provider = 'local'
                        FOR UPDATE;
                        """,
                        (resolved_user_id,),
                    )
                    row = await cur.fetchone()

                password_ok = await asyncio.to_thread(
                    verify_password,
                    current_password or "",
                    row["password_hash"] if row else None,
                )
                if row is None or not password_ok:
                    auth_failed = True
                else:
                    new_hash = await asyncio.to_thread(hash_password, new_password)
                    await cur.execute(
                        """
                        UPDATE users
                        SET password_hash = %s,
                            failed_login_count = 0,
                            locked_until = NULL,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s;
                        """,
                        (new_hash, row["id"]),
                    )
                    await cur.execute(
                        """
                        UPDATE auth_sessions
                        SET revoked_at = COALESCE(revoked_at, CURRENT_TIMESTAMP)
                        WHERE user_id = %s AND revoked_at IS NULL;
                        """,
                        (row["id"],),
                    )

    if auth_failed:
        raise InvalidCredentialsError("Invalid credentials")

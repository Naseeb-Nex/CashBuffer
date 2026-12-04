"""Local authentication HTTP routes (/auth/mode and /auth/local/*)."""

from __future__ import annotations

import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field, field_validator

from app.api.auth import get_current_user
from app.core.config import settings
from app.core.local_auth import (
    EmailAlreadyRegisteredError,
    InvalidCredentialsError,
    PasswordValidationError,
    RateLimitExceededError,
    TokenPair,
    authenticate,
    change_password,
    create_user,
    issue_tokens,
    revoke_family_by_token,
    rotate_refresh,
)
from app.domain.models import User
from app.infrastructure.persistence.deps import get_repository
from app.infrastructure.persistence.native_repository import NativeRepository

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


async def set_no_store_header(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


async def require_local_mode() -> None:
    if settings.AUTH_MODE != "local":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")


router = APIRouter(
    prefix="/auth",
    tags=["Auth"],
    dependencies=[Depends(set_no_store_header)],
)


def _validate_email_value(value: str) -> str:
    cleaned = value.strip().lower()
    if not cleaned or len(cleaned) > 255 or not _EMAIL_RE.match(cleaned):
        raise ValueError("Invalid email address")
    return cleaned


class RegisterRequest(BaseModel):
    email: str
    password: str = Field(..., min_length=12, max_length=128)
    display_name: str | None = Field(default=None, max_length=120)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        return _validate_email_value(v)


class LoginRequest(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        return _validate_email_value(v)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=1)


class LogoutRequest(BaseModel):
    refresh_token: str | None = None


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=12, max_length=128)


def _get_client_ip(request: Request) -> str | None:
    # Shortcut: use direct peer IP only; do not trust X-Forwarded-For without trusted proxy config.
    return request.client.host if request.client else None


def _format_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _serialize_user(user: User) -> dict[str, str | None]:
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
    }


def _serialize_auth_response(user: User, tokens: TokenPair) -> dict[str, object]:
    return {
        "user": _serialize_user(user),
        "access_token": tokens.access_token,
        "access_expires_at": _format_utc(tokens.access_expires_at),
        "refresh_token": tokens.refresh_token,
        "refresh_expires_at": _format_utc(tokens.refresh_expires_at),
    }


async def _has_local_user(repo: NativeRepository) -> bool:
    async with repo.pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute("SELECT EXISTS(SELECT 1 FROM users WHERE auth_provider = 'local');")
            row = await cur.fetchone()
            return bool(row and row[0])


@router.get("/mode", summary="Get active authentication mode and registration status")
async def get_auth_mode(repo: NativeRepository = Depends(get_repository)):
    if settings.AUTH_MODE != "local":
        return {
            "mode": settings.AUTH_MODE,
            "registration_open": False,
            "needs_bootstrap": False,
        }

    needs_bootstrap = not await _has_local_user(repo)
    registration_open = needs_bootstrap or settings.ALLOW_REGISTRATION
    return {
        "mode": settings.AUTH_MODE,
        "registration_open": registration_open,
        "needs_bootstrap": needs_bootstrap,
    }


@router.post(
    "/local/register",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_local_mode)],
    summary="Register a local user account",
)
async def register_local_user(
    payload: RegisterRequest,
    repo: NativeRepository = Depends(get_repository),
):
    # Shortcut: pre-insert existence check for first-user bootstrap (narrow TOCTOU window on concurrent first signup).
    if not settings.ALLOW_REGISTRATION and await _has_local_user(repo):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Registration is closed",
        )

    try:
        user = await create_user(
            payload.email,
            payload.password,
            display_name=payload.display_name,
            db=repo,
        )
    except EmailAlreadyRegisteredError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )
    except PasswordValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )

    return {"user": _serialize_user(user)}


@router.post(
    "/local/login",
    dependencies=[Depends(require_local_mode)],
    summary="Authenticate local user and issue access/refresh tokens",
)
async def login_local_user(
    payload: LoginRequest,
    request: Request,
    repo: NativeRepository = Depends(get_repository),
):
    client_ip = _get_client_ip(request)
    try:
        user = await authenticate(payload.email, payload.password, ip=client_ip, db=repo)
    except RateLimitExceededError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts",
            headers={"Retry-After": str(exc.retry_after)},
        )
    except InvalidCredentialsError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    tokens = await issue_tokens(
        user,
        user_agent=request.headers.get("user-agent"),
        ip=client_ip,
        db=repo,
    )
    return _serialize_auth_response(user, tokens)


@router.post(
    "/local/refresh",
    dependencies=[Depends(require_local_mode)],
    summary="Rotate refresh token and issue a new token pair",
)
async def refresh_local_tokens(
    payload: RefreshRequest,
    request: Request,
    repo: NativeRepository = Depends(get_repository),
):
    client_ip = _get_client_ip(request)
    try:
        result = await rotate_refresh(
            payload.refresh_token,
            user_agent=request.headers.get("user-agent"),
            ip=client_ip,
            db=repo,
        )
    except InvalidCredentialsError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    return _serialize_auth_response(result.user, result.tokens)


@router.post(
    "/local/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_local_mode)],
    summary="Revoke refresh token session family",
)
async def logout_local_user(
    payload: LogoutRequest | None = None,
    _user_id: str = Depends(get_current_user),
    repo: NativeRepository = Depends(get_repository),
):
    if payload and payload.refresh_token:
        await revoke_family_by_token(payload.refresh_token, db=repo)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/local/change-password",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_local_mode)],
    summary="Change local user password and revoke all sessions",
)
async def change_local_password(
    payload: ChangePasswordRequest,
    user_id: str = Depends(get_current_user),
    repo: NativeRepository = Depends(get_repository),
):
    try:
        await change_password(
            user_id,
            payload.current_password,
            payload.new_password,
            db=repo,
        )
    except InvalidCredentialsError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )
    except PasswordValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)

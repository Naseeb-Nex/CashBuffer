import asyncio
import inspect
from datetime import datetime, timezone
from typing import Any

from app.domain.ingress_schemas import (
    IngressConfigResponse,
    IngressRunItem,
    IngressRunsListResponse,
    IngressStatusResponse,
    IngressTriggerResponse,
    UpdateIngressConfigRequest,
)
from google.auth.exceptions import RefreshError
from googleapiclient.errors import HttpError
from apps.ingress.src.infrastructure.gmail.client import OAuthDecryptionError

def map_error_kind(exc: Exception) -> str:
    """Map exception to a tight, well-defined error kind."""
    if isinstance(exc, (RefreshError, OAuthDecryptionError)):
        return "auth/revoked"
    if isinstance(exc, (ValueError, TypeError, KeyError, SyntaxError)):
        return "parse"
    if isinstance(exc, HttpError):
        status = getattr(exc, "status_code", None)
        if status is None and getattr(exc, "resp", None) is not None:
            status = getattr(exc.resp, "status", None)
        if status in (401, 403):
            return "auth/revoked"
        if status == 429:
            return "rate_limit"
        if status is not None and status >= 500:
            return "server"
        return "unknown"
    if isinstance(exc, (TimeoutError, ConnectionError, OSError)):
        return "network"
    name = exc.__class__.__name__
    msg = str(exc)
    if any(k in name.lower() or k in msg.lower() for k in ["auth", "unauthorized", "forbidden", "credential", "revoke", "token", "401", "403"]):
        return "auth/revoked"
    return "unknown"

class IngressControlService:
    """Business logic for web-controlled ingress configuration, scheduling, and sync triggers."""

    def __init__(self, repo):
        self.repo = repo

    async def get_config(
        self, idp_user_id: str, provider: str = "gmail"
    ) -> IngressConfigResponse:
        user_id, household_id = await self.repo.get_or_create_user_and_household(idp_user_id)
        config = await self.repo.get_or_create_config(
            household_id=household_id, user_id=user_id, provider=provider
        )
        return IngressConfigResponse(**config)

    async def update_config(
        self, idp_user_id: str, request: UpdateIngressConfigRequest
    ) -> IngressConfigResponse:
        user_id, household_id = await self.repo.get_or_create_user_and_household(idp_user_id)
        config = await self.repo.update_config(
            household_id=household_id,
            user_id=user_id,
            provider=request.provider,
            interval_minutes=request.interval_minutes,
            is_enabled=request.is_enabled,
        )
        return IngressConfigResponse(**config)

    async def run_check(
        self,
        household_id: str,
        trigger: str,
        check_func: Any = None,
        *args,
        **kwargs,
    ) -> Any:
        started_at = datetime.now(timezone.utc)
        emails_checked = 0
        transactions_added = 0
        unparsed_count = 0
        try:
            if check_func:
                if inspect.iscoroutinefunction(check_func):
                    res = await check_func(*args, **kwargs)
                else:
                    res = check_func(*args, **kwargs)
            else:
                res = None

            if isinstance(res, dict):
                emails_checked = res.get("emails_checked", res.get("inserted", 0) + res.get("skipped", 0) + res.get("quarantined", 0))
                transactions_added = res.get("transactions_added", res.get("inserted", 0))
                unparsed_count = res.get("unparsed_count", res.get("quarantined", 0))

            finished_at = datetime.now(timezone.utc)
            status = "partial" if unparsed_count > 0 else "success"
            await self.repo.record_run(
                household_id=household_id,
                trigger=trigger,
                started_at=started_at,
                finished_at=finished_at,
                status=status,
                emails_checked=emails_checked,
                transactions_added=transactions_added,
                unparsed_count=unparsed_count,
            )
            return res
        except Exception as e:
            finished_at = datetime.now(timezone.utc)
            error_kind = map_error_kind(e)
            error_message = f"Check failed: {e.__class__.__name__}"
            await self.repo.record_run(
                household_id=household_id,
                trigger=trigger,
                started_at=started_at,
                finished_at=finished_at,
                status="failed",
                emails_checked=emails_checked,
                transactions_added=transactions_added,
                unparsed_count=unparsed_count,
                error_kind=error_kind,
                error_message=error_message,
            )
            raise

    async def trigger_sync(
        self, idp_user_id: str, provider: str = "gmail"
    ) -> IngressTriggerResponse:
        user_id, household_id = await self.repo.get_or_create_user_and_household(idp_user_id)
        config = await self.repo.trigger_sync(
            household_id=household_id, user_id=user_id, provider=provider
        )
        cfg_resp = IngressConfigResponse(**config)
        return IngressTriggerResponse(
            message="Sync triggered successfully",
            next_run_at=cfg_resp.next_run_at,
            status=cfg_resp.status,
            config=cfg_resp,
        )

    async def get_status(
        self, idp_user_id: str, provider: str = "gmail"
    ) -> IngressStatusResponse:
        user_id, household_id = await self.repo.get_or_create_user_and_household(idp_user_id)
        status_data = await self.repo.get_status(
            household_id=household_id, user_id=user_id, provider=provider
        )
        if status_data.get("last_run"):
            status_data["last_run"] = IngressRunItem(**status_data["last_run"])
        return IngressStatusResponse(**status_data)

    async def list_runs(
        self, idp_user_id: str, limit: int = 20, offset: int = 0
    ) -> IngressRunsListResponse:
        _, household_id = await self.repo.get_or_create_user_and_household(idp_user_id)
        limit = min(max(1, limit), 100)
        offset = max(0, offset)
        items, total = await self.repo.get_runs(household_id, limit=limit, offset=offset)
        return IngressRunsListResponse(
            items=[IngressRunItem(**i) for i in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_runs(
        self, idp_user_id: str, limit: int = 20, offset: int = 0
    ) -> IngressRunsListResponse:
        return await self.list_runs(idp_user_id, limit=limit, offset=offset)

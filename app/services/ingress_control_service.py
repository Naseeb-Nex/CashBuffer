import asyncio
import inspect
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status

from app.domain.ingress_schemas import (
    AllowedSenderItem,
    AllowedSendersListResponse,
    CreateAllowedSenderRequest,
    DeleteAllowedSenderResponse,
    IngressConfigResponse,
    IngressRunItem,
    IngressRunsListResponse,
    IngressStatusResponse,
    IngressTriggerResponse,
    ParserOption,
    UpdateIngressConfigRequest,
)
from app.infrastructure.persistence.ingress_repository import DuplicateAllowedSenderError
from apps.ingress.src.infrastructure.gmail.parsers.registry import PARSERS_BY_KEY, list_available_parsers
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

    async def _require_owner(self, household_id: str, user_id: str) -> None:
        if hasattr(self.repo, "get_household_member_role"):
            role = await self.repo.get_household_member_role(household_id=household_id, user_id=user_id)
            if role is not None and role != "owner":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only the household owner can manage allowed senders",
                )

    def _to_allowed_sender_item(self, row: dict[str, Any]) -> AllowedSenderItem:
        entry = PARSERS_BY_KEY.get(row["parser_key"])
        parser_label = entry.label if entry else row["parser_key"]
        return AllowedSenderItem(
            id=row["id"],
            household_id=row["household_id"],
            sender_address=row["sender_address"],
            parser_key=row["parser_key"],
            parser_label=parser_label,
            created_at=row["created_at"],
        )

    async def list_allowed_senders(self, idp_user_id: str) -> AllowedSendersListResponse:
        user_id, household_id = await self.repo.get_or_create_user_and_household(idp_user_id)
        await self._require_owner(household_id, user_id)
        rows = await self.repo.list_allowed_senders(household_id)
        parsers = [ParserOption(**p) for p in list_available_parsers()]
        return AllowedSendersListResponse(
            items=[self._to_allowed_sender_item(r) for r in rows],
            parsers=parsers,
        )

    async def add_allowed_sender(
        self, idp_user_id: str, request: CreateAllowedSenderRequest
    ) -> AllowedSenderItem:
        user_id, household_id = await self.repo.get_or_create_user_and_household(idp_user_id)
        await self._require_owner(household_id, user_id)
        try:
            row = await self.repo.add_allowed_sender(
                household_id=household_id,
                sender_address=request.sender_address,
                parser_key=request.parser_key,
            )
        except DuplicateAllowedSenderError as e:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This sender address is already in the allowlist",
            ) from e
        return self._to_allowed_sender_item(row)

    async def delete_allowed_sender(
        self, idp_user_id: str, sender_id: str
    ) -> DeleteAllowedSenderResponse:
        user_id, household_id = await self.repo.get_or_create_user_and_household(idp_user_id)
        await self._require_owner(household_id, user_id)
        deleted = await self.repo.delete_allowed_sender(household_id=household_id, sender_id=sender_id)
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Allowed sender not found",
            )
        return DeleteAllowedSenderResponse(success=True, id=sender_id)

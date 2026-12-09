import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from apps.ingress.src.infrastructure.gmail.parsers.registry import get_parser_by_key

ALLOWED_INTERVALS = (15, 30, 60, 360, 1440)
AllowedInterval = Literal[15, 30, 60, 360, 1440]

EMAIL_ADDRESS_RE = re.compile(
    r"^[a-z0-9][a-z0-9._%+-]{0,63}@[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$"
)

class IngressConfigResponse(BaseModel):
    id: str
    household_id: str
    user_id: str
    provider: str = "gmail"
    is_enabled: bool
    interval_minutes: int
    last_run_at: datetime | None = None
    next_run_at: datetime | None = None
    status: str = "idle"
    last_error: str | None = None
    created_at: datetime | None = None

class UpdateIngressConfigRequest(BaseModel):
    interval_minutes: int | None = Field(None, description="Polling interval in minutes (15, 30, 60, 360, 1440)")
    is_enabled: bool | None = Field(None, description="Enable or disable automated sync")
    provider: str = Field("gmail", description="Ingress provider")

    @field_validator("interval_minutes")
    @classmethod
    def validate_interval(cls, v: int | None) -> int | None:
        if v is not None and v not in ALLOWED_INTERVALS:
            raise ValueError(f"interval_minutes must be one of {ALLOWED_INTERVALS}, got {v}")
        return v

# Alias for compatibility with Clean Architecture spec
UpdateConfig = UpdateIngressConfigRequest

class IngressTriggerResponse(BaseModel):
    message: str = "Sync triggered successfully"
    next_run_at: datetime
    status: str
    config: IngressConfigResponse

class IngressRunItem(BaseModel):
    id: str
    household_id: str
    trigger: Literal["scheduled", "manual"]
    started_at: datetime
    finished_at: datetime | None = None
    status: Literal["success", "partial", "failed"]
    emails_checked: int = 0
    transactions_added: int = 0
    unparsed_count: int = 0
    error_kind: str | None = None
    error_message: str | None = None

class IngressRunsListResponse(BaseModel):
    items: list[IngressRunItem]
    total: int
    limit: int
    offset: int

class IngressStatusResponse(BaseModel):
    household_id: str
    provider: str = "gmail"
    status: str
    is_enabled: bool
    interval_minutes: int
    last_run_at: datetime | None = None
    next_run_at: datetime | None = None
    last_error: str | None = None
    total_processed: int = 0
    total_transactions_added: int = 0
    last_history_id: str | None = None
    last_email_internal_date: int | None = None
    checkpoint_updated_at: datetime | None = None
    last_run: IngressRunItem | None = None


class ParserOption(BaseModel):
    key: str
    label: str


class AllowedSenderItem(BaseModel):
    id: str
    household_id: str
    sender_address: str
    parser_key: str
    parser_label: str
    created_at: datetime


class AllowedSendersListResponse(BaseModel):
    items: list[AllowedSenderItem]
    parsers: list[ParserOption]


class CreateAllowedSenderRequest(BaseModel):
    sender_address: str = Field(..., description="Lower-cased sender email address")
    parser_key: str = Field(..., description="Stable parser key from registry")

    @field_validator("sender_address")
    @classmethod
    def validate_sender_address(cls, v: str) -> str:
        normalized = v.strip().lower()
        if not normalized or len(normalized) > 254 or not EMAIL_ADDRESS_RE.match(normalized):
            raise ValueError("Invalid email address format")
        return normalized

    @field_validator("parser_key")
    @classmethod
    def validate_parser_key(cls, v: str) -> str:
        normalized = v.strip()
        if not normalized or get_parser_by_key(normalized) is None:
            raise ValueError(f"Unknown parser_key: {normalized}")
        return normalized


class DeleteAllowedSenderResponse(BaseModel):
    success: bool = True
    id: str

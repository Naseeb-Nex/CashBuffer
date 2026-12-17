"""Pydantic schemas for email ingestion endpoints."""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field


class GmailStatusRead(BaseModel):
    connected: bool
    status: Literal["connected", "needs_reconnect", "not_connected"]
    account_email: Optional[str] = None
    last_synced_at: Optional[datetime] = None
    last_run_status: Optional[str] = None
    interval_minutes: int = 60
    is_enabled: bool = False
    last_error: Optional[str] = None


class GmailAuthorizeResponse(BaseModel):
    authorize_url: str


class AllowedSenderCreate(BaseModel):
    sender_address: str = Field(min_length=3, max_length=255)
    parser_key: str = Field(default="generic", min_length=1, max_length=64)
    label: Optional[str] = Field(default=None, max_length=128)
    is_active: bool = True


class AllowedSenderUpdate(BaseModel):
    parser_key: Optional[str] = Field(default=None, min_length=1, max_length=64)
    label: Optional[str] = Field(default=None, max_length=128)
    is_active: Optional[bool] = None


class AllowedSenderRead(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    sender_address: str
    parser_key: str
    label: Optional[str] = None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ParserInfoRead(BaseModel):
    key: str
    label: str
    default_senders: list[str] = []


class EmailIngestionConfigRead(BaseModel):
    workspace_id: uuid.UUID
    default_account_id: Optional[uuid.UUID] = None
    is_enabled: bool
    interval_minutes: int
    backfill_window_days: int
    next_run_at: Optional[datetime] = None
    last_run_at: Optional[datetime] = None
    manual_requested_at: Optional[datetime] = None
    last_error: Optional[str] = None

    model_config = {"from_attributes": True}


class EmailIngestionConfigUpdate(BaseModel):
    default_account_id: Optional[uuid.UUID] = None
    is_enabled: Optional[bool] = None
    interval_minutes: Optional[int] = Field(default=None, ge=5, le=1440)
    backfill_window_days: Optional[int] = Field(default=None, ge=1, le=365)


class EmailIngestionRunRead(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    trigger: str
    started_at: datetime
    finished_at: Optional[datetime] = None
    status: str
    emails_checked: int
    transactions_added: int
    unparsed_count: int
    skipped_count: int
    error_kind: Optional[str] = None
    error_message: Optional[str] = None
    logs: Optional[list[str]] = None

    model_config = {"from_attributes": True}


class TriggerResponse(BaseModel):
    queued: bool
    run: Optional[EmailIngestionRunRead] = None


class QuarantinedEmailRead(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    external_message_id: str
    sender: Optional[str] = None
    subject: Optional[str] = None
    received_at: Optional[datetime] = None
    email_url: Optional[str] = None
    error_reason: str
    email_text: Optional[str] = None
    resolved: bool
    resolved_transaction_id: Optional[uuid.UUID] = None
    resolved_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ResolveQuarantineRequest(BaseModel):
    action: Literal["create_transaction", "ignore"] = "create_transaction"
    account_id: Optional[uuid.UUID] = None
    category_id: Optional[uuid.UUID] = None
    description: Optional[str] = Field(default=None, max_length=255)
    amount: Optional[Decimal] = Field(default=None, gt=0)
    type: Literal["debit", "credit"] = "debit"
    date: Optional[str] = None  # YYYY-MM-DD
    currency: Optional[str] = Field(default=None, max_length=10)
    remember_sender: bool = False
    parser_key: Optional[str] = None

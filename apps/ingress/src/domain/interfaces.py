"""Domain interfaces for Ingress microservice."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any
import uuid

from apps.ingress.src.domain.models import (
    IngressJob,
    OAuthCredential,
    ParsedAlert,
    SyncCheckpoint,
)

class EmailClient(ABC):
    """Abstract interface for email fetching clients (e.g. Gmail)."""

    @abstractmethod
    async def fetch_alert_messages(
        self,
        query: str = "label:INBOX",
        after_internal_date: int | None = None,
        max_results: int = 50,
    ) -> list[dict[str, Any]]:
        """Fetch raw messages matching criteria."""
        pass

    @abstractmethod
    def build_email_url(self, raw_message_id: str | None) -> str | None:
        """Generate web URL for viewing the email."""
        pass

class AlertParser(ABC):
    """Abstract interface for parsing email text into structured transactions."""

    @abstractmethod
    def parse(self, text: str, raw_email_id: str | None = None) -> ParsedAlert | None:
        """Parses email content into a ParsedAlert or None if unrecognized."""
        pass

class IngressRepository(ABC):
    """Abstract interface for persisting ingress data via pure SQL."""

    @abstractmethod
    async def fetch_due_jobs(self) -> list[IngressJob]:
        """Fetch jobs where next_run_at <= CURRENT_TIMESTAMP and is_enabled = TRUE."""
        pass

    @abstractmethod
    async def save_transaction(
        self,
        household_id: uuid.UUID,
        user_id: uuid.UUID,
        alert: ParsedAlert,
    ) -> bool:
        """Insert transaction with dedupe protection. Returns True if inserted, False if duplicate (ON CONFLICT DO NOTHING on (household_id, raw_email_id))."""
        pass

    @abstractmethod
    async def quarantine_email(
        self,
        household_id: uuid.UUID,
        user_id: uuid.UUID,
        raw_email_id: str | None,
        email_url: str | None,
        email_text: str | None,
        error_reason: str,
        sender: str | None = None,
        received_at: datetime | None = None,
    ) -> bool:
        """Record unparseable or erroring alert into quarantined_emails. Returns True if inserted, False if duplicate (ON CONFLICT DO NOTHING on (household_id, raw_email_id)). Never persists the email body (email_text stored as None)."""
        pass

    @abstractmethod
    async def get_checkpoint(self, household_id: uuid.UUID) -> SyncCheckpoint | None:
        """Get current sync checkpoint for a household."""
        pass

    @abstractmethod
    async def update_checkpoint(
        self,
        household_id: uuid.UUID,
        last_email_internal_date: int | None,
        increment_processed: int = 1,
    ) -> None:
        """Update or create sync checkpoint for a household."""
        pass

    @abstractmethod
    async def record_run(
        self,
        household_id: uuid.UUID,
        trigger: str,
        started_at: datetime,
        finished_at: datetime,
        status: str,
        emails_checked: int = 0,
        transactions_added: int = 0,
        unparsed_count: int = 0,
        error_kind: str | None = None,
        error_message: str | None = None,
    ) -> None:
        """Record sync run outcome."""
        pass

    @abstractmethod
    async def mark_job_status(
        self,
        job_id: uuid.UUID,
        status: str,
        interval_minutes: int | None = None,
        error: str | None = None,
    ) -> None:
        """Mark job status, update next run time, and clear/set error."""
        pass

    @abstractmethod
    async def get_oauth_credential(
        self,
        household_id: uuid.UUID,
        source: str = "gmail",
    ) -> OAuthCredential | None:
        """Fetch valid OAuth credential for a household and source."""
        pass

    @abstractmethod
    async def update_oauth_credential(
        self,
        credential_id: int,
        encrypted_access_token: str,
        expires_at: datetime,
        encrypted_refresh_token: str | None = None,
    ) -> None:
        """Update tokens and expiration for an OAuth credential."""
        pass

    @abstractmethod
    async def mark_oauth_credential_invalid(
        self,
        credential_id: int | None = None,
        household_id: uuid.UUID | None = None,
        source: str = "gmail",
    ) -> None:
        """Mark an OAuth credential as invalid."""
        pass

    @abstractmethod
    async def update_ingress_config_status(
        self,
        household_id: uuid.UUID,
        status: str,
        error: str | None = None,
        provider: str = "gmail",
    ) -> None:
        """Update ingress config status and last_error for a household and provider."""
        pass

    @abstractmethod
    async def get_allowed_senders(
        self,
        household_id: uuid.UUID,
    ) -> list[dict[str, str]]:
        """Fetch allowed sender addresses and attached parser keys for a household."""
        pass


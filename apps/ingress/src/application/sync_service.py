"""Ingress synchronization service orchestrating fetch -> parse -> dedupe -> insert."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from google.auth.exceptions import RefreshError
from googleapiclient.errors import HttpError

from apps.ingress.src.domain.interfaces import AlertParser, EmailClient, IngressRepository
from apps.ingress.src.domain.models import IngressJob
from apps.ingress.src.infrastructure.gmail.parsers.registry import get_parser_for_sender, verify_sender_authentication
from apps.ingress.src.infrastructure.gmail.client import (
    GmailClient,
    OAuthDecryptionError,
)

logger = logging.getLogger(__name__)


def is_auth_error(exc: Exception) -> bool:
    """Check if exception represents an OAuth token revocation, auth failure, or decrypt failure."""
    if isinstance(exc, (RefreshError, OAuthDecryptionError)):
        return True
    if isinstance(exc, HttpError):
        if getattr(exc, "status_code", None) in (401, 403) or (
            getattr(exc, "resp", None) is not None and exc.resp.status in (401, 403)
        ):
            return True
    err_str = str(exc).lower()
    if (
        "invalid_grant" in err_str
        or "token has been expired or revoked" in err_str
        or "reconnection required" in err_str
        or "failed to decrypt" in err_str
    ):
        return True
    return False


class IngressSyncService:
    """Coordinates parsing, deduplication, transaction persistence, and error quarantine."""

    def __init__(
        self,
        repository: IngressRepository,
        email_client: EmailClient | None = None,
        parser: AlertParser | None = None,
    ):
        self.repository = repository
        self.email_client = email_client
        self.parser = parser

    async def execute_job(self, job: IngressJob) -> dict[str, Any]:
        """Executes a single ingress synchronization job for a household."""
        logger.info("Executing ingress job for household=%s user=%s", job.household_id, job.user_id)

        if job.status in ("needs_reconnect", "disconnected"):
            logger.info("Skipping household=%s in %s state", job.household_id, job.status)
            return {"success": False, "skipped": True, "reason": job.status}

        inserted_count = 0
        quarantined_count = 0
        skipped_count = 0

        started_at = datetime.now(timezone.utc)
        inserted_count = 0
        quarantined_count = 0
        skipped_count = 0
        messages_count = 0

        try:
            # Resolve email client: use provided client or per-household client
            client = self.email_client
            if client is None:
                client = await GmailClient.for_household(household_id=job.household_id, repo=self.repository)

            if client is None:
                logger.warning(
                    "No Gmail credentials available for household=%s. Skipping job without error.",
                    job.household_id,
                )
                await self.repository.mark_job_status(
                    job_id=job.id,
                    status="idle",
                    interval_minutes=max(job.interval_minutes, 60),
                    error="No Gmail credentials configured",
                )
                return {"success": False, "skipped": True, "reason": "no_credentials"}

            checkpoint = await self.repository.get_checkpoint(job.household_id)
            after_date = None
            if checkpoint and checkpoint.last_email_internal_date:
                after_date = checkpoint.last_email_internal_date
            else:
                import time
                window_days = getattr(job, "backfill_window_days", 30) or 30
                after_date = int((time.time() - window_days * 86400) * 1000)

            messages = await client.fetch_alert_messages(
                query="label:INBOX",
                after_internal_date=after_date,
            )
            messages_count = len(messages)

            for msg in messages:
                raw_id = msg.get("id")
                internal_date = msg.get("internalDate")
                body = msg.get("text", "")
                sender = msg.get("sender")

                email_url = client.build_email_url(raw_id)
                parsed = None
                reason = "Unrecognized alert pattern"
                if not verify_sender_authentication(sender, msg.get("auth_results")):
                    reason = "Sender not authenticated"
                else:
                    parser = get_parser_for_sender(sender)
                    if parser is None:
                        reason = "No parser for sender"
                    else:
                        try:
                            parsed = parser.parse(body, raw_email_id=raw_id)
                            if parsed is None:
                                reason = getattr(parser, "last_error_reason", None) or reason
                        except Exception:
                            reason = "parser error"  # never str(e): may leak email text

                if parsed is not None:
                    inserted = await self.repository.save_transaction(
                        household_id=job.household_id,
                        user_id=job.user_id,
                        alert=parsed,
                    )
                    if inserted:
                        inserted_count += 1
                    else:
                        skipped_count += 1

                    await self.repository.update_checkpoint(
                        household_id=job.household_id,
                        last_email_internal_date=internal_date,
                        increment_processed=1,
                    )
                else:
                    # Unrecognized alert format -> Quarantine (without storing email body)
                    # Note: checkpoint is updated for both successful quarantine and duplicate skip
                    quarantined = await self.repository.quarantine_email(
                        household_id=job.household_id,
                        user_id=job.user_id,
                        raw_email_id=raw_id,
                        email_url=email_url,
                        email_text=None,
                        error_reason=reason,
                        sender=sender,
                        received_at=datetime.fromtimestamp(internal_date / 1000, tz=timezone.utc) if internal_date else None,
                    )
                    if quarantined:
                        quarantined_count += 1
                    else:
                        skipped_count += 1

                    await self.repository.update_checkpoint(
                        household_id=job.household_id,
                        last_email_internal_date=internal_date,
                        increment_processed=1,
                    )

            # Determine trigger
            trigger = "manual" if job.manual_requested_at else "scheduled"
            finished_at = datetime.now(timezone.utc)

            try:
                await self.repository.record_run(
                    household_id=job.household_id,
                    trigger=trigger,
                    started_at=started_at,
                    finished_at=finished_at,
                    status="partial" if quarantined_count > 0 else "success",
                    emails_checked=messages_count,
                    transactions_added=inserted_count,
                    unparsed_count=quarantined_count,
                )
            except Exception as rec_err:
                logger.warning("Failed to record successful run: %s", rec_err)

            await self.repository.mark_job_status(
                job_id=job.id,
                status="idle",
                interval_minutes=job.interval_minutes,
                error=None,
            )
            return {
                "success": True,
                "inserted": inserted_count,
                "skipped": skipped_count,
                "quarantined": quarantined_count,
            }

        except Exception as e:
            finished_at = datetime.now(timezone.utc)
            error_kind = "unknown"
            if isinstance(e, (RefreshError, OAuthDecryptionError)):
                error_kind = "auth/revoked"
            elif isinstance(e, HttpError):
                status = getattr(e, "status_code", None)
                if status is None and getattr(e, "resp", None) is not None:
                    status = getattr(e.resp, "status", None)
                if status in (401, 403):
                    error_kind = "auth/revoked"
                elif status == 429:
                    error_kind = "rate_limit"
                elif status is not None and status >= 500:
                    error_kind = "server"
                else:
                    error_kind = "unknown"
            elif isinstance(e, (TimeoutError, ConnectionError, OSError)):
                error_kind = "network"
            else:
                error_kind = "unknown"

            error_message = e.__class__.__name__
            trigger = "manual" if job.manual_requested_at else "scheduled"
            try:
                await self.repository.record_run(
                    household_id=job.household_id,
                    trigger=trigger,
                    started_at=started_at,
                    finished_at=finished_at,
                    status="failed",
                    emails_checked=messages_count,
                    transactions_added=inserted_count,
                    unparsed_count=quarantined_count,
                    error_kind=error_kind,
                    error_message=error_message,
                )
            except Exception as rec_err:
                logger.warning("Failed to record failed run: %s", rec_err)

            if is_auth_error(e):
                readable_error = (
                    "Failed to decrypt stored credentials. Reconnection required."
                    if isinstance(e, OAuthDecryptionError)
                    else "Gmail access revoked or expired. Reconnection required."
                )
                logger.error(
                    "Auth failure for household=%s. Marking needs_reconnect: %s",
                    job.household_id,
                    readable_error,
                )
                await self.repository.mark_oauth_credential_invalid(
                    household_id=job.household_id,
                    source="gmail",
                )
                await self.repository.mark_job_status(
                    job_id=job.id,
                    status="needs_reconnect",
                    interval_minutes=job.interval_minutes,
                    error=readable_error,
                )
                return {
                    "success": False,
                    "error": readable_error,
                    "status": "needs_reconnect",
                }

            logger.error("Ingress job failed for household=%s: %s", job.household_id, e)
            await self.repository.mark_job_status(
                job_id=job.id,
                status="failed",
                interval_minutes=job.interval_minutes,
                error=str(e),
            )
            return {
                "success": False,
                "error": str(e),
                "inserted": inserted_count,
                "quarantined": quarantined_count,
            }

"""Pure psycopg 3 repository for Ingress microservice."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any
import uuid

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.domain.vendor_key import normalize_vendor
from app.infrastructure.persistence.categorization_repository import CategorizationRepository
from app.services.categorization_engine import Decision, decide, record_auto_assignment
from apps.ingress.src.domain.interfaces import IngressRepository
from apps.ingress.src.domain.models import (
    IngressJob,
    OAuthCredential,
    ParsedAlert,
    SyncCheckpoint,
)

logger = logging.getLogger(__name__)

class NativeIngressRepository(IngressRepository):
    """psycopg 3 parameterized repository with zero ORM overhead."""

    def __init__(self, pool: Any, categorization_repo: CategorizationRepository | None = None):
        self.pool = pool
        self.categorization_repo = categorization_repo

    async def fetch_due_jobs(self) -> list[IngressJob]:
        query = """
            SELECT id, household_id, user_id, provider, interval_minutes, next_run_at, status, manual_requested_at, COALESCE(backfill_window_days, 30) AS backfill_window_days
            FROM ingress_configs
            WHERE is_enabled = TRUE
              AND next_run_at <= CURRENT_TIMESTAMP
              AND status NOT IN ('running', 'needs_reconnect', 'disconnected')
            ORDER BY next_run_at ASC;
        """
        async with self.pool.connection() as conn:
            async with conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(query)
                rows = await cur.fetchall()
                jobs: list[IngressJob] = []
                for r in rows:
                    jobs.append(
                        IngressJob(
                            id=uuid.UUID(str(r["id"])),
                            household_id=uuid.UUID(str(r["household_id"])),
                            user_id=uuid.UUID(str(r["user_id"])),
                            provider=r["provider"],
                            interval_minutes=int(r["interval_minutes"]),
                            next_run_at=r["next_run_at"],
                            status=r["status"],
                            manual_requested_at=r.get("manual_requested_at"),
                            backfill_window_days=int(r.get("backfill_window_days", 30)),
                        )
                    )
                return jobs

    async def save_transaction(
        self,
        household_id: uuid.UUID,
        user_id: uuid.UUID,
        alert: ParsedAlert,
    ) -> bool:
        dedupe_hash = alert.compute_dedupe_hash(household_id)
        cat_repo = self.categorization_repo
        if cat_repo is None and isinstance(self.pool, AsyncConnectionPool):
            cat_repo = CategorizationRepository(self.pool)

        if cat_repo is not None:
            decision = await decide(cat_repo, household_id, alert.vendor_raw, alert.is_inflow)
        else:
            vk = normalize_vendor(alert.vendor_raw)
            decision = Decision(
                vk.key,
                review_reason="no_vendor" if vk.key is None else "new_vendor",
            )

        if decision.category_id is not None:
            tx_status = "categorized"
            category_id = decision.category_id
            category_source = "rule"
            rule_id = decision.rule_id
            review_reason = None
        else:
            tx_status = "needs_review"
            category_id = None
            category_source = None
            rule_id = None
            review_reason = decision.review_reason

        insert_sql = """
            INSERT INTO transactions (
                user_id, household_id, amount, currency, is_inflow,
                record_date, vendor_raw, vendor_key, category_id,
                category_source, rule_id, review_reason,
                tx_hash, dedupe_hash, status,
                raw_source, raw_email_id, email_url, created_at
            )
            VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s, CURRENT_TIMESTAMP
            )
            ON CONFLICT (dedupe_hash) DO NOTHING
            RETURNING id;
        """
        try:
            async with self.pool.connection() as conn:
                async with conn.cursor(row_factory=dict_row) as cur:
                    await cur.execute(
                        insert_sql,
                        (
                            user_id,
                            household_id,
                            alert.amount,
                            alert.currency,
                            alert.is_inflow,
                            alert.record_date,
                            alert.vendor_raw,
                            decision.vendor_key,
                            category_id,
                            category_source,
                            rule_id,
                            review_reason,
                            dedupe_hash,  # tx_hash
                            dedupe_hash,  # dedupe_hash
                            tx_status,
                            alert.raw_source,
                            alert.raw_email_id,
                            alert.email_url,
                        ),
                    )
                    row = await cur.fetchone()
                    if row is not None and decision.category_id is not None and cat_repo is not None:
                        try:
                            await record_auto_assignment(
                                cat_repo,
                                household_id,
                                user_id,
                                int(row["id"]),
                                decision,
                                prev_status=alert.status,
                            )
                        except Exception:
                            logger.exception(
                                "Failed to record auto categorization audit for tx_id=%s",
                                row["id"],
                            )
                    return row is not None
        except Exception as e:
            err_str = str(e).lower()
            if "unique constraint" in err_str or "duplicate key" in err_str or "violates unique constraint" in err_str:
                logger.info("Duplicate transaction skipped via exception handler: household=%s, email_id=%s", household_id, alert.raw_email_id)
                return False
            raise e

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
        insert_sql = """
            INSERT INTO quarantined_emails (
                household_id, user_id, raw_email_id, email_url, email_text, error_reason, created_at, sender, received_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP, %s, %s)
            ON CONFLICT DO NOTHING
            RETURNING id;
        """
        try:
            async with self.pool.connection() as conn:
                async with conn.cursor(row_factory=dict_row) as cur:
                    await cur.execute(
                        insert_sql,
                        (household_id, user_id, raw_email_id, email_url, None, error_reason, sender, received_at),
                    )
                    row = await cur.fetchone()
                    return row is not None
        except Exception as e:
            err_str = str(e).lower()
            if "unique constraint" in err_str or "duplicate key" in err_str or "violates unique constraint" in err_str:
                logger.info("Duplicate quarantined email skipped: household=%s, email_id=%s", household_id, raw_email_id)
                return False
            raise e

    async def get_checkpoint(self, household_id: uuid.UUID) -> SyncCheckpoint | None:
        query = """
            SELECT household_id, last_history_id, last_email_internal_date, total_processed, updated_at
            FROM ingress_sync_state
            WHERE household_id = %s;
        """
        async with self.pool.connection() as conn:
            async with conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(query, (household_id,))
                row = await cur.fetchone()
                if not row:
                    return None
                return SyncCheckpoint(
                    household_id=uuid.UUID(str(row["household_id"])),
                    last_history_id=row.get("last_history_id"),
                    last_email_internal_date=row.get("last_email_internal_date"),
                    total_processed=row.get("total_processed", 0),
                    updated_at=row.get("updated_at"),
                )

    async def update_checkpoint(
        self,
        household_id: uuid.UUID,
        last_email_internal_date: int | None,
        increment_processed: int = 1,
    ) -> None:
        query = """
            INSERT INTO ingress_sync_state (
                household_id, last_email_internal_date, total_processed, updated_at
            )
            VALUES (%s, %s, %s, CURRENT_TIMESTAMP)
            ON CONFLICT (household_id) DO UPDATE SET
                last_email_internal_date = GREATEST(COALESCE(ingress_sync_state.last_email_internal_date, 0), EXCLUDED.last_email_internal_date),
                total_processed = ingress_sync_state.total_processed + EXCLUDED.total_processed,
                updated_at = CURRENT_TIMESTAMP;
        """
        async with self.pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    query,
                    (household_id, last_email_internal_date, increment_processed),
                )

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
        query = """
            INSERT INTO ingress_runs (
                id, household_id, trigger, started_at, finished_at,
                status, emails_checked, transactions_added, unparsed_count,
                error_kind, error_message
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
        """
        async with self.pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    query,
                    (
                        uuid.uuid4(),
                        household_id,
                        trigger,
                        started_at,
                        finished_at,
                        status,
                        emails_checked,
                        transactions_added,
                        unparsed_count,
                        error_kind,
                        error_message,
                    ),
                )

        # Retention: delete runs beyond newest 200
        delete_query = """
            DELETE FROM ingress_runs
            WHERE household_id = %s
              AND id NOT IN (
                  SELECT id FROM ingress_runs
                  WHERE household_id = %s
                  ORDER BY started_at DESC
                  LIMIT 200
              );
        """
        async with self.pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(delete_query, (household_id, household_id))

    async def mark_job_status(
        self,
        job_id: uuid.UUID,
        status: str,
        interval_minutes: int,
        error: str | None = None,
    ) -> None:
        query = """
            UPDATE ingress_configs
            SET status = %s,
                last_run_at = CURRENT_TIMESTAMP,
                next_run_at = CURRENT_TIMESTAMP + (%s || ' minutes')::interval,
                last_error = %s,
                manual_requested_at = NULL
            WHERE id = %s;
        """
        async with self.pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(query, (status, interval_minutes, error, job_id))

    async def get_oauth_credential(
        self,
        household_id: uuid.UUID,
        source: str = "gmail",
    ) -> OAuthCredential | None:
        query = """
            SELECT id, user_id, household_id, source, encrypted_access_token,
                   encrypted_refresh_token, expires_at, is_valid, account_email,
                   scopes, created_at, updated_at
            FROM oauth_credentials
            WHERE household_id = %s AND source = %s AND is_valid = TRUE
            ORDER BY updated_at DESC
            LIMIT 1;
        """
        async with self.pool.connection() as conn:
            async with conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(query, (household_id, source))
                row = await cur.fetchone()
                if not row:
                    return None
                return OAuthCredential(
                    id=row["id"],
                    user_id=uuid.UUID(str(row["user_id"])),
                    household_id=uuid.UUID(str(row["household_id"])) if row.get("household_id") else None,
                    source=row["source"],
                    encrypted_access_token=row["encrypted_access_token"],
                    encrypted_refresh_token=row["encrypted_refresh_token"],
                    expires_at=row["expires_at"],
                    is_valid=row["is_valid"],
                    account_email=row.get("account_email"),
                    scopes=row.get("scopes"),
                    created_at=row.get("created_at"),
                    updated_at=row.get("updated_at"),
                )

    async def update_oauth_credential(
        self,
        credential_id: int,
        encrypted_access_token: str,
        expires_at: Any,
        encrypted_refresh_token: str | None = None,
    ) -> None:
        if encrypted_refresh_token:
            query = """
                UPDATE oauth_credentials
                SET encrypted_access_token = %s,
                    encrypted_refresh_token = %s,
                    expires_at = %s,
                    is_valid = TRUE,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s AND (expires_at IS NULL OR expires_at <= %s);
            """
            params = (encrypted_access_token, encrypted_refresh_token, expires_at, credential_id, expires_at)
        else:
            query = """
                UPDATE oauth_credentials
                SET encrypted_access_token = %s,
                    expires_at = %s,
                    is_valid = TRUE,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s AND (expires_at IS NULL OR expires_at <= %s);
            """
            params = (encrypted_access_token, expires_at, credential_id, expires_at)

        async with self.pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(query, params)

    async def mark_oauth_credential_invalid(
        self,
        credential_id: int | None = None,
        household_id: uuid.UUID | None = None,
        source: str = "gmail",
    ) -> None:
        if credential_id is not None:
            query = "UPDATE oauth_credentials SET is_valid = FALSE, updated_at = CURRENT_TIMESTAMP WHERE id = %s;"
            params = (credential_id,)
        elif household_id is not None:
            query = "UPDATE oauth_credentials SET is_valid = FALSE, updated_at = CURRENT_TIMESTAMP WHERE household_id = %s AND source = %s;"
            params = (household_id, source)
        else:
            return

        async with self.pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(query, params)

    async def update_ingress_config_status(
        self,
        household_id: uuid.UUID,
        status: str,
        error: str | None = None,
        provider: str = "gmail",
    ) -> None:
        query = """
            UPDATE ingress_configs
            SET status = %s,
                last_error = %s
            WHERE household_id = %s AND provider = %s;
        """
        async with self.pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(query, (status, error, household_id, provider))

    async def get_allowed_senders(self, household_id: uuid.UUID) -> list[dict[str, str]]:
        query = """
            SELECT LOWER(sender_address) AS sender_address, parser_key
            FROM ingress_allowed_senders
            WHERE household_id = %s
            ORDER BY created_at ASC, sender_address ASC;
        """
        async with self.pool.connection() as conn:
            async with conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(query, (household_id,))
                rows = await cur.fetchall()
                return [
                    {
                        "sender_address": str(r["sender_address"]).strip().lower(),
                        "parser_key": str(r["parser_key"]).strip(),
                    }
                    for r in rows
                ]


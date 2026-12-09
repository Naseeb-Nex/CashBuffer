"""Phase 2 rules engine: exact vendor_key lookup, no fuzzy matching, no language model.

Ingress hook (call later from apps/ingress, which cannot import app/): decide() is pure given a repository exposing
get_rule(household_id, vendor_key, is_inflow); record_auto_assignment() writes hit_count + audit event after insert.
"""
import logging
import uuid
from dataclasses import dataclass

from app.domain.models import Transaction, TransactionStatus
from app.domain.vendor_key import normalize_vendor
from app.infrastructure.persistence.categorization_repository import CategorizationRepository

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Decision:
    vendor_key: str | None
    category_id: int | None = None
    rule_id: int | None = None
    review_reason: str | None = None  # new_vendor | no_vendor | first_credit (conflict is produced by backfill)


async def decide(repo: CategorizationRepository, household_id: str, vendor_raw: str, is_inflow: bool) -> Decision:
    """Exact lookup per (household, vendor_key, direction). People and empty keys are never auto-categorized."""
    vk = normalize_vendor(vendor_raw)
    if vk.key is None:
        return Decision(None, review_reason="no_vendor")
    if vk.is_person:
        return Decision(vk.key, review_reason="new_vendor")
    rule = await repo.get_rule(household_id, vk.key, is_inflow)
    if rule and rule.get("default_category_id") is not None:
        return Decision(vk.key, rule["default_category_id"], rule["id"])
    if is_inflow and await repo.get_rule(household_id, vk.key, False):
        return Decision(vk.key, review_reason="first_credit")
    return Decision(vk.key, review_reason="new_vendor")


async def record_auto_assignment(repo: CategorizationRepository, household_id: str, user_id: str, tx_id: int,
                                 decision: Decision, prev_status: str, batch_id: uuid.UUID | None = None) -> None:
    """Audit row (kind='auto', carries prev_* for undo) + rule hit_count. Once per tx: a duplicate insert that
    returned an already-categorized row must not count a second hit."""
    if await repo.has_auto_event(household_id, tx_id):
        return
    await repo.increment_hit(household_id, decision.rule_id)
    await repo.add_event(household_id, user_id, tx_id, "auto", batch_id=batch_id, prev_category_id=None,
                         prev_status=prev_status, prev_source=None, new_category_id=decision.category_id,
                         rule_id=decision.rule_id)


async def categorize_and_audit(db, tx: Transaction, batch_id: uuid.UUID | None = None) -> Transaction:
    """Used by the API creation paths: new engine first; legacy regex rules (no vendor_key) only on a miss."""
    from app.services.categorization import categorize_transaction

    repo = CategorizationRepository(db.pool)
    household_id = tx.household_id or await db.get_primary_household_id(tx.user_id)
    tx.household_id = household_id
    prev_status = tx.status.value if hasattr(tx.status, "value") else str(tx.status)
    d = await decide(repo, household_id, tx.vendor_raw, tx.is_inflow)
    tx.vendor_key = d.vendor_key
    if d.category_id is not None:
        tx.category_id, tx.status = d.category_id, TransactionStatus.CATEGORIZED
        tx.category_source, tx.rule_id, tx.review_reason = "rule", d.rule_id, None
    else:
        await categorize_transaction(db, tx)  # legacy matcher: only rules whose vendor_regex is set
        if tx.status == TransactionStatus.CATEGORIZED:
            tx.review_reason = None
        else:
            tx.review_reason = d.review_reason
    saved = await db.insert_transaction(tx)
    if d.category_id is not None and saved.rule_id == d.rule_id and saved.id:
        try:
            await record_auto_assignment(repo, household_id, tx.user_id, saved.id, d, prev_status, batch_id)
        except Exception:  # audit must not lose the transaction
            logger.exception("failed to record auto categorization audit")
    return saved

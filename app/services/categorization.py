import logging
import re

from app.domain.models import Category, Transaction, TransactionStatus, VendorRule
from app.infrastructure.persistence.native_repository import NativeRepository

logger = logging.getLogger(__name__)

DEFAULT_CATEGORIES = [
    "Food & Dining",
    "Groceries",
    "Housing & Rent",
    "Utilities & Bills",
    "Transportation & Travel",
    "Shopping & Retail",
    "Entertainment & Leisure",
    "Healthcare & Fitness",
    "Salary & Income",
    "Investments",
    "Miscellaneous",
]

async def ensure_user_and_categories(repo: NativeRepository, user_id: str) -> list[Category]:
    """Ensures user exists and has baseline categories available."""
    user = await repo.get_user_by_idp(user_id)
    if not user:
        user = await repo.get_user_by_id(user_id)
    if not user:
        user = await repo.get_or_create_user(user_id)

    internal_user_id = user.id
    existing = await repo.get_categories(internal_user_id)
    if existing:
        return existing

    created = []
    for cat_name in DEFAULT_CATEGORIES:
        c = await repo.create_category(user_id=internal_user_id, name=cat_name)
        created.append(c)
    return created

async def ensure_default_categories(repo: NativeRepository, user_id: str) -> list[Category]:
    cats = await ensure_user_and_categories(repo, user_id)
    if cats:  # categories are owned by the internal user id
        await ensure_transfer_category(repo, str(cats[0].user_id))
    return cats


TRANSFER_CATEGORY = "Transfers & Card Payments"
_DEFAULT_KINDS = {"salary & income": "income", "investments": "invest"}


async def ensure_transfer_category(repo: NativeRepository, user_id: str) -> None:
    """Idempotent: every household gets one transfer-kind category ("Not spending"), and the default
    Salary/Investments categories get their kind. Not the (unapproved) full seed list."""
    hid = await repo.get_primary_household_id(user_id)
    async with repo.pool.connection() as conn:
        await conn.execute(
            "UPDATE categories SET kind = CASE lower(name) WHEN 'salary & income' THEN 'income' ELSE 'invest' END "
            "WHERE household_id = %s AND kind = 'spend' AND lower(name) IN ('salary & income', 'investments');", (hid,))
        await conn.execute(
            "INSERT INTO categories (user_id, household_id, name, kind) SELECT %s, %s, %s, 'transfer' "
            "WHERE NOT EXISTS (SELECT 1 FROM categories WHERE household_id = %s AND kind = 'transfer') "
            "ON CONFLICT DO NOTHING;", (user_id, hid, TRANSFER_CATEGORY, hid))

def matches_pattern(pattern: str, vendor_text: str) -> bool:
    """Checks if a vendor_text matches the pattern via regex or case-insensitive substring."""
    if not pattern or not vendor_text:
        return False
    text = vendor_text.strip().lower()
    pat = pattern.strip().lower()

    if pat in text or text in pat:
        return True

    try:
        if re.search(pattern, vendor_text, re.IGNORECASE):
            return True
    except re.error:
        pass
    return False

async def categorize_transaction(repo: NativeRepository, transaction: Transaction) -> Transaction:
    """Evaluates transaction vendor against user's vendor rules."""
    rules = await repo.get_vendor_rules(transaction.user_id)
    for rule in rules:
        if matches_pattern(rule.vendor_regex, transaction.vendor_raw):
            transaction.category_id = rule.default_category_id
            transaction.status = TransactionStatus.CATEGORIZED
            return transaction

    transaction.status = TransactionStatus.NEEDS_REVIEW
    return transaction

async def create_or_update_vendor_rule(
    repo: NativeRepository,
    user_id: str,
    vendor_pattern: str,
    category_id: int,
    re_evaluate_pending: bool = True,
) -> VendorRule:
    """Saves vendor rule and optionally re-evaluates all pending transactions."""
    user = await repo.get_user_by_idp(user_id)
    if not user:
        user = await repo.get_user_by_id(user_id)
    if not user:
        user = await repo.get_or_create_user(user_id)
    internal_user_id = user.id

    rule = await repo.upsert_vendor_rule(internal_user_id, vendor_pattern, category_id)

    if re_evaluate_pending:
        txs = await repo.list_transactions(user_id=internal_user_id, limit=500)
        for tx in txs:
            if tx.status in (TransactionStatus.PARSED, TransactionStatus.NEEDS_REVIEW):
                if matches_pattern(vendor_pattern, tx.vendor_raw):
                    await repo.update_transaction(
                        user_id=internal_user_id,
                        tx_id=tx.id,
                        category_id=category_id,
                        status=TransactionStatus.CATEGORIZED,
                    )
    return rule

async def batch_re_evaluate_transactions(repo: NativeRepository, user_id: str) -> int:
    """Pending transactions: exact vendor_key engine first (audited, one batch), then legacy regex rules."""
    import uuid

    from app.infrastructure.persistence.review_repository import ReviewRepository
    from app.services.categorization_engine import decide, record_auto_assignment

    cr = ReviewRepository(repo.pool)
    household_id = await repo.get_primary_household_id(user_id)
    batch_id = uuid.uuid4()
    txs = await repo.list_transactions(user_id=user_id, limit=500)
    pending = [t for t in txs if t.status in (TransactionStatus.PARSED, TransactionStatus.NEEDS_REVIEW)]
    updated, left = 0, []
    for tx in pending:
        d = await decide(cr, household_id, tx.vendor_raw, tx.is_inflow)
        if d.category_id is None:
            await cr.set_tx(household_id, tx.id, vendor_key=d.vendor_key, review_reason=d.review_reason)
            left.append(tx)
            continue
        await cr.set_tx(household_id, tx.id, category_id=d.category_id, status="categorized", source="rule",
                        rule_id=d.rule_id, vendor_key=d.vendor_key, review_reason=None)
        await record_auto_assignment(cr, household_id, user_id, tx.id, d, tx.status.value, batch_id)
        updated += 1

    rules = await repo.get_vendor_rules(user_id)
    for tx in left:
        for rule in rules:
            if matches_pattern(rule.vendor_regex, tx.vendor_raw):
                await repo.update_transaction(
                    user_id=user_id, tx_id=tx.id, category_id=rule.default_category_id,
                    status=TransactionStatus.CATEGORIZED,
                )
                updated += 1
                break
    return updated

"""Review workflow: resolve a pending transaction (optionally remembering the vendor), bulk-apply a rule, undo a batch."""
import uuid

from app.domain.vendor_key import normalize_vendor
from app.infrastructure.persistence.review_repository import ReviewRepository


def _row_key(row: dict) -> str | None:
    return row["vendor_key"] or normalize_vendor(row["vendor_raw"]).key


async def apply_rule_to_pending(repo: ReviewRepository, household_id, user_id, rule: dict, batch_id: uuid.UUID,
                                exclude_tx_id: int | None = None) -> int:
    """Categorize the other needs_review transactions with the same vendor_key + direction. One event per row."""
    n = 0
    for row in await repo.list_pending(household_id, rule["is_inflow"]):
        if row["id"] == exclude_tx_id or _row_key(row) != rule["vendor_key"]:
            continue
        await repo.set_tx(household_id, row["id"], category_id=rule["default_category_id"], status="categorized",
                          source="rule", rule_id=rule["id"], vendor_key=rule["vendor_key"])
        await repo.add_event(household_id, user_id, row["id"], "bulk_apply", batch_id=batch_id,
                             prev_category_id=row["category_id"], prev_status=row["status"],
                             prev_source=row["category_source"], new_category_id=rule["default_category_id"],
                             rule_id=rule["id"])
        n += 1
    return n


async def resolve_review(repo: ReviewRepository, household_id, user_id, tx_id: int, category_id: int,
                         remember: bool | None) -> dict | None:
    """Returns {tx_id, rule, updated_pending_count, batch_id}, None if the tx is not in the household,
    raises ValueError if the category is not in the household."""
    tx = await repo.get_tx(household_id, tx_id)
    if tx is None:
        return None
    if await repo.get_category(household_id, category_id) is None:
        raise ValueError("category not in household")
    vk = normalize_vendor(tx["vendor_raw"])
    key = tx["vendor_key"] or vk.key
    if remember is None:
        remember = key is not None and not vk.is_person
    remember = bool(remember and key)
    batch_id = uuid.uuid4()

    await repo.set_tx(household_id, tx_id, category_id=category_id, status="categorized", source="manual",
                      rule_id=None, vendor_key=key)
    rule, created, updated = None, False, 0
    if remember:
        created = await repo.get_rule(household_id, key, tx["is_inflow"]) is None
        rule = await repo.upsert_rule(household_id, user_id, key, tx["is_inflow"], category_id, "manual", tx_id)
    # rule_id on the manual event only when this batch created the rule: undo deletes exactly that rule
    await repo.add_event(household_id, user_id, tx_id, "manual", batch_id=batch_id,
                         prev_category_id=tx["category_id"], prev_status=tx["status"],
                         prev_source=tx["category_source"], new_category_id=category_id,
                         rule_id=rule["id"] if rule and created else None)
    if rule:
        updated = await apply_rule_to_pending(repo, household_id, user_id, rule, batch_id, exclude_tx_id=tx_id)
    return {"tx_id": tx_id, "rule": rule, "updated_pending_count": updated, "batch_id": batch_id}


async def undo_batch(repo: ReviewRepository, household_id, user_id, batch_id: uuid.UUID) -> int | None:
    """None: unknown batch (404). -1: already undone (409). Else the number of reverted transactions."""
    events = await repo.list_events_by_batch(household_id, batch_id)
    if not events:
        return None
    if any(e["kind"] == "undo" for e in events):
        return -1
    reverted, created_rules = 0, []
    for e in events:
        if e["tx_id"] is not None:
            await repo.set_tx(household_id, e["tx_id"], category_id=e["prev_category_id"], status=e["prev_status"],
                              source=e["prev_source"], rule_id=None)
            await repo.add_event(household_id, user_id, e["tx_id"], "undo", batch_id=batch_id,
                                 prev_category_id=e["new_category_id"], new_category_id=e["prev_category_id"])
            reverted += 1
        # rules created by this batch: a resolve that remembered the vendor, or a backfill rule event (no tx)
        if e["rule_id"] is not None and (e["kind"] == "manual" or (e["kind"] == "bulk_apply" and e["tx_id"] is None)):
            created_rules.append(e["rule_id"])
    for rid in created_rules:
        await repo.delete_rule(household_id, rid)
    return reverted

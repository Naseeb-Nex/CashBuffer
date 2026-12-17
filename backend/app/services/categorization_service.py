"""Auto-categorization, vendor_key rules, backfill, and review inbox service."""
from __future__ import annotations

import uuid
from collections import defaultdict
from decimal import Decimal
from typing import Any, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.category import Category
from app.models.email_ingestion import QuarantinedEmail, ReviewBatchEvent
from app.models.rule import Rule
from app.models.transaction import Transaction
from app.services.vendor_key import normalize_vendor

TOP_UNKNOWN_LIMIT = 20


def _extract_vendor_rule_key(rule: Rule) -> tuple[str, str] | None:
    """Return (vendor_key, tx_type) if `rule` is an exact vendor_key rule."""
    vkey: Optional[str] = None
    tx_type: Optional[str] = None
    for cond in rule.conditions or []:
        if not isinstance(cond, dict):
            continue
        field = cond.get("field")
        op = cond.get("op")
        val = cond.get("value")
        if field == "vendor_key" and op == "equals" and isinstance(val, str) and val.strip():
            vkey = val.strip().lower()
        elif field == "type" and op == "equals" and val in ("debit", "credit"):
            tx_type = val
    if vkey and tx_type:
        return (vkey, tx_type)
    return None


def _extract_rule_category_id(rule: Rule) -> uuid.UUID | None:
    for act in rule.actions or []:
        if isinstance(act, dict) and act.get("op") == "set_category" and act.get("value"):
            try:
                return uuid.UUID(str(act["value"]))
            except ValueError:
                return None
    return None


async def load_vendor_rules_map(
    session: AsyncSession, workspace_id: uuid.UUID
) -> dict[tuple[str, str], Rule]:
    res = await session.execute(
        select(Rule)
        .where(Rule.workspace_id == workspace_id, Rule.is_active.is_(True))
        .order_by(Rule.priority.desc(), Rule.name.asc())
    )
    mapping: dict[tuple[str, str], Rule] = {}
    for rule in res.scalars().all():
        key_pair = _extract_vendor_rule_key(rule)
        if key_pair and key_pair not in mapping:
            mapping[key_pair] = rule
    return mapping


async def upsert_vendor_rule(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    vendor_key: str,
    tx_type: str,
    category_id: uuid.UUID,
    display_name: str | None = None,
) -> tuple[Rule, bool]:
    """Create or update an exact vendor_key Rule in the workspace."""
    existing_map = await load_vendor_rules_map(session, workspace_id)
    existing = existing_map.get((vendor_key, tx_type))
    actions = [{"op": "set_category", "value": str(category_id)}]
    if existing is not None:
        existing.actions = actions
        await session.flush()
        return existing, False

    base_name = f"Vendor: {display_name or vendor_key.title()} ({tx_type})"
    name = base_name[:255]
    suffix = 2
    while True:
        clash = await session.execute(
            select(Rule.id).where(Rule.workspace_id == workspace_id, Rule.name == name)
        )
        if clash.scalar_one_or_none() is None:
            break
        name = f"{base_name[:240]} #{suffix}"
        suffix += 1

    rule = Rule(
        user_id=user_id,
        workspace_id=workspace_id,
        name=name,
        conditions_op="and",
        conditions=[
            {"field": "vendor_key", "op": "equals", "value": vendor_key},
            {"field": "type", "op": "equals", "value": tx_type},
        ],
        actions=actions,
        priority=100,
        is_active=True,
    )
    session.add(rule)
    await session.flush()
    return rule, True


async def assign_review_reason(
    session: AsyncSession, workspace_id: uuid.UUID, tx: Transaction
) -> Optional[str]:
    """Compute and set review_reason for an uncategorized transaction."""
    if tx.category_id is not None or tx.has_category_lines or tx.is_ignored:
        tx.review_reason = None
        return None
    if tx.vendor_key is None:
        vk = normalize_vendor(tx.description)
        tx.vendor_key = vk.key
    if tx.vendor_key is None:
        tx.review_reason = "no_vendor"
        return "no_vendor"
    if tx.type == "credit":
        rules_map = await load_vendor_rules_map(session, workspace_id)
        if (tx.vendor_key, "debit") in rules_map:
            tx.review_reason = "first_credit"
            return "first_credit"
    tx.review_reason = "new_vendor"
    return "new_vendor"


async def backfill_categorization(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    apply: bool = False,
) -> dict[str, Any]:
    """Learn unanimous vendor_key rules from historical tags and apply to pending rows."""
    tx_res = await session.execute(
        select(Transaction)
        .where(Transaction.workspace_id == workspace_id, Transaction.is_ignored.is_(False))
        .order_by(Transaction.date.asc(), Transaction.created_at.asc())
    )
    txs = list(tx_res.scalars().all())
    existing_rules = await load_vendor_rules_map(session, workspace_id)

    rows: list[tuple[Transaction, Optional[str], bool]] = []
    for tx in txs:
        vk = normalize_vendor(tx.description)
        key = tx.vendor_key or vk.key
        rows.append((tx, key, vk.is_person))

    # Learn only from non-rule-assigned categorized rows; never learn from person transfers.
    tagged: dict[tuple[str, str], list[uuid.UUID]] = defaultdict(list)
    for tx, key, is_person in rows:
        if (
            tx.category_id is not None
            and key
            and not is_person
            and tx.category_source != "rule"
        ):
            tagged[(key, tx.type)].append(tx.category_id)

    learned: dict[tuple[str, str], uuid.UUID] = {}
    conflicts: set[tuple[str, str]] = set()
    for pair, cat_ids in tagged.items():
        unique_cats = set(cat_ids)
        if len(unique_cats) == 1:
            if pair not in existing_rules:
                learned[pair] = next(iter(unique_cats))
        else:
            conflicts.add(pair)

    pending = [
        (tx, key, is_person)
        for tx, key, is_person in rows
        if tx.category_id is None and not tx.has_category_lines
    ]

    plan_apply: list[tuple[Transaction, str, uuid.UUID, Optional[Rule], Optional[tuple[str, str]]]] = []
    plan_conflict: list[tuple[Transaction, str]] = []
    unknown: list[tuple[Transaction, Optional[str], bool]] = []

    for tx, key, is_person in pending:
        pair = (key, tx.type) if key else None
        if key is None or is_person:
            unknown.append((tx, key, is_person))
        elif pair in existing_rules:
            cat_id = _extract_rule_category_id(existing_rules[pair])
            if cat_id is not None:
                plan_apply.append((tx, key, cat_id, existing_rules[pair], None))
            else:
                unknown.append((tx, key, is_person))
        elif pair in learned:
            plan_apply.append((tx, key, learned[pair], None, pair))
        elif pair in conflicts:
            plan_conflict.append((tx, key))
        else:
            unknown.append((tx, key, is_person))

    agg_count: dict[str, int] = defaultdict(int)
    agg_amount: dict[str, Decimal] = defaultdict(Decimal)
    for tx, key, is_person in unknown:
        if key and not is_person:
            agg_count[key] += 1
            agg_amount[key] += abs(tx.amount)
    for tx, key in plan_conflict:
        agg_count[key] += 1
        agg_amount[key] += abs(tx.amount)

    top = [
        {"vendor_key": k, "count": agg_count[k], "amount": float(round(agg_amount[k], 2))}
        for k in agg_count
    ]

    report: dict[str, Any] = {
        "dry_run": not apply,
        "total_transactions": len(rows),
        "already_categorized": len(rows) - len(pending),
        "pending": len(pending),
        "would_auto_categorize": len(plan_apply),
        "still_unknown": len(unknown),
        "person_transfers_pending": sum(1 for _, _, p in pending if p),
        "conflict_transactions": len(plan_conflict),
        "conflict_vendors": len(conflicts),
        "distinct_vendors": len({k for _, k, p in rows if k and not p}),
        "rules_existing": len(existing_rules),
        "rules_to_create": len(learned),
        "rules_created": 0,
        "auto_categorized": 0,
        "top_unknown_by_count": sorted(top, key=lambda x: (-int(x["count"]), str(x["vendor_key"])))[
            :TOP_UNKNOWN_LIMIT
        ],
        "batch_id": None,
    }
    if not apply:
        return report

    batch_id = uuid.uuid4()
    created_rule_map: dict[tuple[str, str], Rule] = {}
    for (vkey, tx_type), cat_id in sorted(learned.items()):
        rule, created = await upsert_vendor_rule(
            session, workspace_id, user_id, vkey, tx_type, cat_id
        )
        created_rule_map[(vkey, tx_type)] = rule
        if created:
            session.add(
                ReviewBatchEvent(
                    workspace_id=workspace_id,
                    user_id=user_id,
                    batch_id=batch_id,
                    kind="bulk_apply",
                    transaction_id=None,
                    rule_id=rule.id,
                    new_category_id=cat_id,
                )
            )

    changed = 0
    for tx, key, cat_id, existing_rule, learned_pair in plan_apply:
        rule = existing_rule or (created_rule_map[learned_pair] if learned_pair else None)
        prev_cat = tx.category_id
        prev_reason = tx.review_reason
        prev_source = tx.category_source
        tx.category_id = cat_id
        tx.category_source = "rule"
        tx.vendor_key = key
        tx.review_reason = None
        session.add(
            ReviewBatchEvent(
                workspace_id=workspace_id,
                user_id=user_id,
                batch_id=batch_id,
                kind="bulk_apply",
                transaction_id=tx.id,
                rule_id=rule.id if rule else None,
                prev_category_id=prev_cat,
                prev_review_reason=prev_reason,
                prev_category_source=prev_source,
                new_category_id=cat_id,
            )
        )
        changed += 1

    for tx, key in plan_conflict:
        tx.vendor_key = key
        tx.review_reason = "conflict"

    known_debit_keys = {k for (k, t) in existing_rules if t == "debit"} | {
        k for (k, t) in learned if t == "debit"
    }
    for tx, key, _ in unknown:
        tx.vendor_key = key
        if key is None:
            tx.review_reason = "no_vendor"
        elif tx.type == "credit" and key in known_debit_keys:
            tx.review_reason = "first_credit"
        else:
            tx.review_reason = tx.review_reason or "new_vendor"

    for tx, key, _ in rows:
        if tx.category_id is not None and key and not tx.vendor_key:
            tx.vendor_key = key

    await session.commit()
    report["rules_created"] = len(created_rule_map)
    report["auto_categorized"] = changed
    report["batch_id"] = str(batch_id) if (changed or created_rule_map) else None
    return report


def _review_tx_filter(workspace_id: uuid.UUID):
    return (
        Transaction.workspace_id == workspace_id,
        Transaction.category_id.is_(None),
        Transaction.has_category_lines.is_(False),
        Transaction.is_ignored.is_(False),
        or_(Transaction.review_reason.is_not(None), Transaction.source == "email"),
    )


async def get_review_inbox_counts(
    session: AsyncSession, workspace_id: uuid.UUID
) -> dict[str, int]:
    tx_count_res = await session.execute(
        select(func.count(Transaction.id)).where(*_review_tx_filter(workspace_id))
    )
    email_count_res = await session.execute(
        select(func.count(QuarantinedEmail.id)).where(
            QuarantinedEmail.workspace_id == workspace_id,
            QuarantinedEmail.resolved.is_(False),
        )
    )
    tx_count = int(tx_count_res.scalar_one() or 0)
    email_count = int(email_count_res.scalar_one() or 0)
    return {"count": tx_count + email_count, "tx_count": tx_count, "email_count": email_count}


async def get_review_inbox(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    kind: str = "all",
    reason: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    counts = await get_review_inbox_counts(session, workspace_id)
    rules_map = await load_vendor_rules_map(session, workspace_id)

    items: list[dict[str, Any]] = []
    if kind in ("all", "tx"):
        tx_stmt = (
            select(Transaction, Account.name.label("account_name"))
            .join(Account, Transaction.account_id == Account.id)
            .where(*_review_tx_filter(workspace_id))
            .order_by(Transaction.date.desc(), Transaction.created_at.desc())
        )
        if reason:
            tx_stmt = tx_stmt.where(Transaction.review_reason == reason)
        tx_res = await session.execute(tx_stmt)
        for tx, account_name in tx_res.all():
            vk = normalize_vendor(tx.description)
            vkey = tx.vendor_key or vk.key
            r_reason = tx.review_reason or ("no_vendor" if vkey is None else "new_vendor")
            suggested_cat: Optional[str] = None
            if r_reason == "first_credit" and vkey and (vkey, "debit") in rules_map:
                cid = _extract_rule_category_id(rules_map[(vkey, "debit")])
                suggested_cat = str(cid) if cid else None
            items.append(
                {
                    "kind": "tx",
                    "id": str(tx.id),
                    "date": tx.date.isoformat(),
                    "description": tx.description,
                    "vendor_key": vkey,
                    "vendor_display": vkey.title() if vkey else None,
                    "is_person": vk.is_person,
                    "amount": float(tx.amount),
                    "currency": tx.currency,
                    "type": tx.type,
                    "source": tx.source,
                    "account_id": str(tx.account_id),
                    "account_name": account_name,
                    "reason": r_reason,
                    "suggested_category_id": suggested_cat,
                    "sender": None,
                    "subject": None,
                    "email_url": None,
                }
            )

    if kind in ("all", "email"):
        em_stmt = (
            select(QuarantinedEmail)
            .where(
                QuarantinedEmail.workspace_id == workspace_id,
                QuarantinedEmail.resolved.is_(False),
            )
            .order_by(QuarantinedEmail.created_at.desc())
        )
        if reason:
            em_stmt = em_stmt.where(QuarantinedEmail.error_reason == reason)
        em_res = await session.execute(em_stmt)
        for em in em_res.scalars().all():
            dt = em.received_at or em.created_at
            items.append(
                {
                    "kind": "email",
                    "id": str(em.id),
                    "date": dt.date().isoformat() if dt else None,
                    "description": em.subject or em.sender or "Unparsed email",
                    "vendor_key": None,
                    "vendor_display": None,
                    "is_person": False,
                    "amount": None,
                    "currency": None,
                    "type": None,
                    "source": "email",
                    "account_id": None,
                    "account_name": None,
                    "reason": em.error_reason,
                    "suggested_category_id": None,
                    "sender": em.sender,
                    "subject": em.subject,
                    "email_url": em.email_url,
                }
            )

    items.sort(key=lambda x: x.get("date") or "", reverse=True)
    total = len(items)
    sliced = items[offset : offset + limit]
    return {
        "items": sliced,
        "total": total,
        "tx_count": counts["tx_count"],
        "email_count": counts["email_count"],
    }


async def resolve_review_transaction(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    tx_id: uuid.UUID,
    category_id: Optional[uuid.UUID],
    remember_vendor: Optional[bool] = None,
    not_spending: bool = False,
) -> dict[str, Any]:
    tx_res = await session.execute(
        select(Transaction).where(
            Transaction.id == tx_id, Transaction.workspace_id == workspace_id
        )
    )
    tx = tx_res.scalar_one_or_none()
    if tx is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

    batch_id = uuid.uuid4()
    prev_cat = tx.category_id
    prev_reason = tx.review_reason
    prev_source = tx.category_source

    if not_spending:
        tx.is_ignored = True
        tx.review_reason = None
        session.add(
            ReviewBatchEvent(
                workspace_id=workspace_id,
                user_id=user_id,
                batch_id=batch_id,
                kind="ignore",
                transaction_id=tx.id,
                prev_category_id=prev_cat,
                prev_review_reason=prev_reason,
                prev_category_source=prev_source,
                new_category_id=None,
            )
        )
        await session.commit()
        return {
            "transaction_id": str(tx.id),
            "rule_id": None,
            "updated_pending_count": 0,
            "batch_id": str(batch_id),
        }

    if category_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="category_id is required",
        )
    cat_res = await session.execute(
        select(Category.id).where(
            Category.id == category_id, Category.workspace_id == workspace_id
        )
    )
    if cat_res.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Category does not exist in this workspace",
        )

    vk = normalize_vendor(tx.description)
    key = tx.vendor_key or vk.key
    if remember_vendor is None:
        remember_vendor = bool(key is not None and not vk.is_person)
    should_remember = bool(remember_vendor and key)

    tx.category_id = category_id
    tx.category_source = "manual"
    tx.review_reason = None
    tx.vendor_key = key

    created_rule: Optional[Rule] = None
    created_flag = False
    if should_remember and key is not None:
        created_rule, created_flag = await upsert_vendor_rule(
            session,
            workspace_id,
            user_id,
            key,
            tx.type,
            category_id,
            display_name=vk.display,
        )

    session.add(
        ReviewBatchEvent(
            workspace_id=workspace_id,
            user_id=user_id,
            batch_id=batch_id,
            kind="manual",
            transaction_id=tx.id,
            rule_id=created_rule.id if (created_rule and created_flag) else None,
            prev_category_id=prev_cat,
            prev_review_reason=prev_reason,
            prev_category_source=prev_source,
            new_category_id=category_id,
        )
    )

    updated_pending = 0
    if created_rule is not None and key is not None:
        pending_res = await session.execute(
            select(Transaction).where(
                Transaction.workspace_id == workspace_id,
                Transaction.id != tx.id,
                Transaction.type == tx.type,
                Transaction.category_id.is_(None),
                Transaction.has_category_lines.is_(False),
                Transaction.is_ignored.is_(False),
            )
        )
        for other in pending_res.scalars().all():
            other_key = other.vendor_key or normalize_vendor(other.description).key
            if other_key != key:
                continue
            session.add(
                ReviewBatchEvent(
                    workspace_id=workspace_id,
                    user_id=user_id,
                    batch_id=batch_id,
                    kind="bulk_apply",
                    transaction_id=other.id,
                    rule_id=created_rule.id,
                    prev_category_id=other.category_id,
                    prev_review_reason=other.review_reason,
                    prev_category_source=other.category_source,
                    new_category_id=category_id,
                )
            )
            other.category_id = category_id
            other.category_source = "rule"
            other.review_reason = None
            other.vendor_key = key
            updated_pending += 1

    await session.commit()
    return {
        "transaction_id": str(tx.id),
        "rule_id": str(created_rule.id) if created_rule else None,
        "updated_pending_count": updated_pending,
        "batch_id": str(batch_id),
    }


async def undo_review_batch(
    session: AsyncSession, workspace_id: uuid.UUID, user_id: uuid.UUID, batch_id: uuid.UUID
) -> int:
    res = await session.execute(
        select(ReviewBatchEvent).where(
            ReviewBatchEvent.workspace_id == workspace_id,
            ReviewBatchEvent.batch_id == batch_id,
        )
    )
    events = list(res.scalars().all())
    if not events:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")
    if any(ev.kind == "undo" for ev in events):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Batch already undone")

    reverted = 0
    rules_to_delete: list[uuid.UUID] = []
    for ev in events:
        if ev.transaction_id is not None:
            tx_res = await session.execute(
                select(Transaction).where(
                    Transaction.id == ev.transaction_id,
                    Transaction.workspace_id == workspace_id,
                )
            )
            tx = tx_res.scalar_one_or_none()
            if tx is not None:
                if ev.kind == "ignore":
                    tx.is_ignored = False
                tx.category_id = ev.prev_category_id
                tx.review_reason = ev.prev_review_reason
                tx.category_source = ev.prev_category_source
                session.add(
                    ReviewBatchEvent(
                        workspace_id=workspace_id,
                        user_id=user_id,
                        batch_id=batch_id,
                        kind="undo",
                        transaction_id=tx.id,
                        prev_category_id=ev.new_category_id,
                        new_category_id=ev.prev_category_id,
                    )
                )
                reverted += 1
        if ev.rule_id is not None and (
            ev.kind == "manual" or (ev.kind == "bulk_apply" and ev.transaction_id is None)
        ):
            rules_to_delete.append(ev.rule_id)

    for rid in set(rules_to_delete):
        r_res = await session.execute(
            select(Rule).where(Rule.id == rid, Rule.workspace_id == workspace_id)
        )
        r = r_res.scalar_one_or_none()
        if r is not None:
            await session.delete(r)

    await session.commit()
    return reverted

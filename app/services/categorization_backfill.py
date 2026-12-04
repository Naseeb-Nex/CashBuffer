"""Backfill: vendor_key for old transactions, learned rules from unanimous vendors, apply to pending rows, report.

Dry-run by default. With apply=True everything is written under ONE batch_id (undo via POST /review/undo).
No language model, no fuzzy matching: a rule is learned only from a vendor whose already-tagged transactions all
share ONE category; conflicting vendors get no rule and review_reason 'conflict'.
"""
import uuid
from collections import defaultdict

from app.domain.vendor_key import normalize_vendor
from app.infrastructure.persistence.review_repository import ReviewRepository

TOP_N = 20


def _key(row: dict, vk) -> str | None:
    return row["vendor_key"] or vk.key


def _pct(a: int, b: int) -> float | None:
    return round(100.0 * a / b, 1) if b else None


def _holdout(tagged: dict) -> dict:
    """Rebuild rules from all but each vendor's latest tag; measure precision/coverage on those latest tags."""
    evaluated = covered = correct = 0
    for rows in tagged.values():
        rows = sorted(rows, key=lambda r: (str(r["record_date"]), r["id"]))
        latest, rest = rows[-1], rows[:-1]
        evaluated += 1
        cats = {r["category_id"] for r in rest}
        if len(cats) == 1:
            covered += 1
            correct += cats == {latest["category_id"]}
    return {"evaluated": evaluated, "covered": covered, "correct": correct,
            "precision_pct": _pct(correct, covered), "coverage_pct": _pct(covered, evaluated)}


async def backfill_categorization(repo: ReviewRepository, household_id, user_id, apply: bool = False) -> dict:
    txs = await repo.list_all_tx(household_id)
    existing = {(r["vendor_key"], r["is_inflow"]): r for r in await repo.list_rules(household_id, limit=100000)}

    rows = []
    for t in txs:
        vk = normalize_vendor(t["vendor_raw"])
        rows.append({**t, "key": _key(t, vk), "person": vk.is_person})

    # learn from manual / legacy tags only (rule-assigned rows would just echo a rule); people never become rules
    tagged = defaultdict(list)
    for r in rows:
        if r["category_id"] is not None and r["key"] and not r["person"] and r["category_source"] != "rule":
            tagged[(r["key"], r["is_inflow"])].append(r)
    learned, conflicts = {}, set()
    for k, rs in tagged.items():
        cats = {r["category_id"] for r in rs}
        if len(cats) == 1:
            if k not in existing:
                learned[k] = cats.pop()
        else:
            conflicts.add(k)

    pending = [r for r in rows if r["category_id"] is None]
    plan_apply, plan_conflict, unknown = [], [], []
    for r in pending:
        k = (r["key"], r["is_inflow"])
        if r["key"] is None or r["person"]:
            unknown.append(r)
        elif k in existing:
            plan_apply.append((r, existing[k]["default_category_id"], existing[k]["id"], None))
        elif k in learned:
            plan_apply.append((r, learned[k], None, k))
        elif k in conflicts:
            plan_conflict.append(r)
        else:
            unknown.append(r)

    # top unknown vendors: vendor_key only, never people
    agg = defaultdict(lambda: [0, 0.0])
    for r in unknown + plan_conflict:
        if r["key"] and not r["person"]:
            agg[r["key"]][0] += 1
            agg[r["key"]][1] += float(r["amount"])
    top = [{"vendor_key": k, "count": c, "amount": round(a, 2)} for k, (c, a) in agg.items()]
    report = {
        "dry_run": not apply,
        "total_transactions": len(rows),
        "already_categorized": len(rows) - len(pending),
        "pending": len(pending),
        "would_auto_categorize": len(plan_apply),
        "still_unknown": len(unknown),
        "person_transfers_pending": sum(1 for r in pending if r["person"]),
        "conflict_transactions": len(plan_conflict),
        "conflict_vendors": len(conflicts),
        "distinct_vendors": len({(r["key"]) for r in rows if r["key"] and not r["person"]}),
        "rules_existing": len(existing),
        "rules_to_create": len(learned),
        "top_unknown_by_count": sorted(top, key=lambda x: (-x["count"], x["vendor_key"]))[:TOP_N],
        "top_unknown_by_amount": sorted(top, key=lambda x: (-x["amount"], x["vendor_key"]))[:TOP_N],
        "holdout": _holdout(tagged),
        "batch_id": None,
    }
    if not apply:
        return report

    batch_id = uuid.uuid4()
    rule_ids = {}
    for (key, inflow), cat in sorted(learned.items()):
        rule = await repo.upsert_rule(household_id, user_id, key, inflow, cat, "learned")
        rule_ids[(key, inflow)] = rule["id"]
        # tx_id NULL + rule_id: lets undo remove rules this run created
        await repo.add_event(household_id, user_id, None, "bulk_apply", batch_id=batch_id, new_category_id=cat,
                             rule_id=rule["id"])
    changed = 0
    for r, cat, rule_id, lk in plan_apply:
        rid = rule_id or rule_ids[lk]
        await repo.set_tx(household_id, r["id"], category_id=cat, status="categorized", source="rule", rule_id=rid,
                          vendor_key=r["key"], review_reason=None)
        await repo.add_event(household_id, user_id, r["id"], "bulk_apply", batch_id=batch_id,
                             prev_category_id=r["category_id"], prev_status=r["status"],
                             prev_source=r["category_source"], new_category_id=cat, rule_id=rid)
        changed += 1
    for r in plan_conflict:
        if r["review_reason"] != "conflict":
            await repo.set_tx(household_id, r["id"], vendor_key=r["key"], review_reason="conflict")
    for r in unknown:  # keep the computed key (and why it is unknown) so the review inbox and later runs are fast
        reason = "no_vendor" if r["key"] is None else (r["review_reason"] or "new_vendor")
        if r["vendor_key"] != r["key"] or r["review_reason"] != reason:
            await repo.set_tx(household_id, r["id"], vendor_key=r["key"], review_reason=reason)
    for r in rows:  # vendor_key for already-tagged rows too
        if r["category_id"] is not None and r["vendor_key"] != r["key"] and r["key"]:
            await repo.set_tx(household_id, r["id"], vendor_key=r["key"])
    report["batch_id"] = str(batch_id) if (changed or learned) else None
    report["rules_created"] = len(learned)
    report["auto_categorized"] = changed
    return report


def report_markdown(rep: dict) -> str:
    h = rep["holdout"]
    lines = [f"# Categorization backfill ({'DRY RUN' if rep['dry_run'] else 'APPLIED'})", "",
             f"- Transactions: {rep['total_transactions']} (already categorized {rep['already_categorized']}, pending {rep['pending']})",
             f"- Would auto-categorize / did: {rep['would_auto_categorize']}",
             f"- Still unknown: {rep['still_unknown']} (person transfers: {rep['person_transfers_pending']})",
             f"- Conflicts: {rep['conflict_vendors']} vendors, {rep['conflict_transactions']} pending transactions",
             f"- Distinct vendors: {rep['distinct_vendors']}; rules existing {rep['rules_existing']}, to create/created {rep['rules_to_create']}",
             f"- Hold-out estimate: precision {h['precision_pct']}% on {h['covered']} covered of {h['evaluated']} vendors "
             f"(coverage {h['coverage_pct']}%)", f"- Undo batch: {rep['batch_id']}", "", "## Top unknown vendors by count"]
    lines += [f"- {t['vendor_key']}: {t['count']} tx, {t['amount']}" for t in rep["top_unknown_by_count"]]
    lines += ["", "## Top unknown vendors by amount"]
    lines += [f"- {t['vendor_key']}: {t['count']} tx, {t['amount']}" for t in rep["top_unknown_by_amount"]]
    return "\n".join(lines) + "\n"

"""P2-N3: rules engine + hook on the API creation paths (real DB, synthetic vendors, unique users per test)."""
import uuid
from datetime import date

import pytest

from app.domain.models import TransactionStatus
from app.infrastructure.persistence.categorization_repository import CategorizationRepository
from app.services.transactions import create_batch_transactions, create_transaction


async def _user(repo, label):
    u = await repo.get_or_create_user(f"{label}_{uuid.uuid4().hex[:8]}")
    hid = await repo.get_primary_household_id(u.id)
    cat = await repo.create_category(u.id, f"Cat {label} {uuid.uuid4().hex[:6]}")
    return u, hid, cat


async def _events(repo, hid):
    async with repo.pool.connection() as conn:
        cur = await conn.execute("SELECT kind, tx_id, rule_id, new_category_id, prev_status, batch_id "
                                 "FROM categorization_events WHERE household_id = %s ORDER BY id;", (hid,))
        return await cur.fetchall()


async def test_hit_miss_and_audit(native_repo):
    u, hid, cat = await _user(native_repo, "a")
    cr = CategorizationRepository(native_repo.pool)
    rule = await cr.upsert_rule(hid, u.id, "zomato", False, cat.id, "manual")

    hit = await create_transaction(native_repo, u.idp_user_id, 10, vendor_raw="UPI/P2M/412398765432/ZOMATO", record_date=date(2026, 12, 1))
    assert hit.status == TransactionStatus.CATEGORIZED and hit.category_id == cat.id
    assert (hit.category_source, hit.rule_id, hit.vendor_key, hit.review_reason) == ("rule", rule["id"], "zomato", None)
    assert (await cr.get_rule(hid, "zomato", False))["hit_count"] == 1
    ev = await _events(native_repo, hid)
    assert len(ev) == 1 and ev[0][:4] == ("auto", hit.id, rule["id"], cat.id) and ev[0][4] == "parsed"

    miss = await create_transaction(native_repo, u.idp_user_id, 11, vendor_raw="UPI/P2M/412398765432/NEWSHOP", record_date=date(2026, 12, 1))
    assert miss.status == TransactionStatus.NEEDS_REVIEW and miss.category_id is None
    assert (miss.category_source, miss.rule_id, miss.vendor_key, miss.review_reason) == (None, None, "newshop", "new_vendor")
    assert len(await _events(native_repo, hid)) == 1  # misses write no event


async def test_no_vendor_person_and_first_credit(native_repo):
    u, hid, cat = await _user(native_repo, "a")
    cr = CategorizationRepository(native_repo.pool)
    await cr.upsert_rule(hid, u.id, "zomato", False, cat.id, "manual")
    await cr.upsert_rule(hid, u.id, "ramesh kumar", False, cat.id, "manual")  # even a rule must not auto-tag a person

    nv = await create_transaction(native_repo, u.idp_user_id, 1, vendor_raw="Unknown Vendor")
    assert nv.status == TransactionStatus.NEEDS_REVIEW and nv.vendor_key is None and nv.review_reason == "no_vendor"
    p = await create_transaction(native_repo, u.idp_user_id, 2, vendor_raw="UPI/P2A/123456789012/RAMESH KUMAR/HDFC BANK")
    assert p.status == TransactionStatus.NEEDS_REVIEW and p.category_id is None and p.review_reason == "new_vendor"
    fc = await create_transaction(native_repo, u.idp_user_id, 3, is_inflow=True, vendor_raw="UPI/P2M/412398765432/ZOMATO")
    assert fc.status == TransactionStatus.NEEDS_REVIEW and fc.review_reason == "first_credit"
    assert await _events(native_repo, hid) == []


async def test_learned_never_overwrites_manual_then_hit(native_repo):
    u, hid, cat = await _user(native_repo, "a")
    other = await native_repo.create_category(u.id, f"Other {uuid.uuid4().hex[:6]}")
    cr = CategorizationRepository(native_repo.pool)
    await cr.upsert_rule(hid, u.id, "zomato", False, cat.id, "manual")
    await cr.upsert_rule(hid, u.id, "zomato", False, other.id, "learned")
    tx = await create_transaction(native_repo, u.idp_user_id, 5, vendor_raw="ZOMATO")
    assert tx.category_id == cat.id


async def test_two_household_isolation(native_repo):
    ua, ha, ca = await _user(native_repo, "a")
    ub, hb, cb = await _user(native_repo, "b")
    cr = CategorizationRepository(native_repo.pool)
    await cr.upsert_rule(ha, ua.id, "zomato", False, ca.id, "manual")
    b = await create_transaction(native_repo, ub.idp_user_id, 7, vendor_raw="ZOMATO")  # B has no rule: A's must not leak
    assert b.status == TransactionStatus.NEEDS_REVIEW and b.category_id is None
    await cr.upsert_rule(hb, ub.id, "zomato", False, cb.id, "manual")
    a = await create_transaction(native_repo, ua.idp_user_id, 8, vendor_raw="ZOMATO")
    b2 = await create_transaction(native_repo, ub.idp_user_id, 9, vendor_raw="ZOMATO")
    assert a.category_id == ca.id and b2.category_id == cb.id
    assert (await cr.get_rule(ha, "zomato", False))["hit_count"] == 1
    assert len(await _events(native_repo, hb)) == 1


async def test_auto_categorize_false_untouched(native_repo):
    u, hid, cat = await _user(native_repo, "a")
    cr = CategorizationRepository(native_repo.pool)
    await cr.upsert_rule(hid, u.id, "zomato", False, cat.id, "manual")
    tx = await create_transaction(native_repo, u.idp_user_id, 4, vendor_raw="ZOMATO", auto_categorize=False)
    assert tx.status == TransactionStatus.PARSED and tx.category_id is None
    assert (tx.vendor_key, tx.category_source, tx.rule_id, tx.review_reason) == (None, None, None, None)
    assert await _events(native_repo, hid) == [] and (await cr.get_rule(hid, "zomato", False))["hit_count"] == 0


async def test_batch_path_shared_batch_id_and_idempotent(native_repo):
    u, hid, cat = await _user(native_repo, "a")
    cr = CategorizationRepository(native_repo.pool)
    await cr.upsert_rule(hid, u.id, "zomato", False, cat.id, "manual")
    items = [{"amount": 1, "vendor_raw": "ZOMATO", "record_date": "2026-12-01"},
             {"amount": 2, "vendor_raw": "UPI/P2M/1/NEWSHOP", "record_date": "2026-12-01"},
             {"amount": 3, "vendor_raw": "ZOMATO", "record_date": "2026-12-02"}]
    res = await create_batch_transactions(native_repo, u.idp_user_id, items)
    assert [t.status for t in res] == [TransactionStatus.CATEGORIZED, TransactionStatus.NEEDS_REVIEW, TransactionStatus.CATEGORIZED]
    ev = await _events(native_repo, hid)
    assert len(ev) == 2 and ev[0][5] is not None and ev[0][5] == ev[1][5]
    again = await create_batch_transactions(native_repo, u.idp_user_id, items)  # idempotent re-run: no new rows, no new events
    assert [t.id for t in again] == [t.id for t in res]
    assert len(await _events(native_repo, hid)) == 2
    assert (await cr.get_rule(hid, "zomato", False))["hit_count"] == 2


async def test_legacy_regex_rule_only_on_engine_miss(native_repo):
    u, hid, cat = await _user(native_repo, "a")
    await native_repo.upsert_vendor_rule(u.id, "legacyco", cat.id)  # legacy rule: vendor_key NULL
    tx = await create_transaction(native_repo, u.idp_user_id, 6, vendor_raw="LEGACYCO PURCHASE")
    assert tx.status == TransactionStatus.CATEGORIZED and tx.category_id == cat.id
    assert tx.category_source is None and tx.rule_id is None and tx.review_reason is None
    rules = await native_repo.get_vendor_rules(u.id)
    assert all(r.vendor_regex for r in rules)


async def test_record_auto_assignment_is_once_per_tx(native_repo):
    from app.services.categorization_engine import Decision, record_auto_assignment
    u, hid, cat = await _user(native_repo, "a")
    cr = CategorizationRepository(native_repo.pool)
    rule = await cr.upsert_rule(hid, u.id, "zomato", False, cat.id, "manual")
    tx = await create_transaction(native_repo, u.idp_user_id, 10, vendor_raw="ZOMATO", record_date=date(2026, 12, 1))
    d = Decision("zomato", cat.id, rule["id"])
    await record_auto_assignment(cr, hid, u.id, tx.id, d, "parsed")  # simulated duplicate-insert replay
    assert (await cr.get_rule(hid, "zomato", False))["hit_count"] == 1
    assert len(await _events(native_repo, hid)) == 1

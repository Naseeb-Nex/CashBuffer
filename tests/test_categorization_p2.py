"""Phase 2 foundation: migrations 011/012 + CategorizationRepository. Each test uses its own temp DB (synthetic data)."""
import asyncio
import os
import uuid

import psycopg
import pytest
from psycopg_pool import AsyncConnectionPool

from app.core.config import settings
from app.db.native_migrations.runner import MigrationRunner
from app.infrastructure.persistence.categorization_repository import CategorizationRepository
from app.services.category_seed import DEFAULT_CATEGORIES, seed_household_categories

MIG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "migrations")


def _create_db(target_version: int | None):
    name = f"cb_test_p2_{uuid.uuid4().hex[:8]}"
    base = settings.DATABASE_URL.rsplit("/", 1)[0]
    with psycopg.connect(base + "/postgres", autocommit=True) as c:
        c.execute(f"CREATE DATABASE {name};")
    url = f"{base}/{name}"
    MigrationRunner(db_url=url).run_migrations(target_version=target_version)
    return name, url


def _drop_db(name: str):
    base = settings.DATABASE_URL.rsplit("/", 1)[0]
    with psycopg.connect(base + "/postgres", autocommit=True) as c:
        c.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE);")


@pytest.fixture
def fresh_db():
    name, url = _create_db(None)
    yield url
    _drop_db(name)


def _mk_household(cur, label: str):
    uid, hid = uuid.uuid4(), uuid.uuid4()
    cur.execute("INSERT INTO users (id, idp_user_id, email) VALUES (%s,%s,%s);", (uid, f"u_{uid}", f"{label}_{uid}@x.test"))
    cur.execute("INSERT INTO households (id, name) VALUES (%s,%s);", (hid, label))
    cur.execute("INSERT INTO household_members (household_id, user_id, role) VALUES (%s,%s,'owner');", (hid, uid))
    return uid, hid


def _mk_cat(cur, uid, hid, name, kind="spend"):
    cur.execute("INSERT INTO categories (user_id, household_id, name, kind) VALUES (%s,%s,%s,%s) RETURNING id;",
                (uid, hid, name, kind))
    return cur.fetchone()[0]


def _mk_tx(cur, uid, hid, vendor="ACME SHOP"):
    cur.execute("INSERT INTO transactions (user_id, household_id, amount, record_date, vendor_raw) "
                "VALUES (%s,%s,10,'2026-12-01',%s) RETURNING id;", (uid, hid, vendor))
    return cur.fetchone()[0]


async def _repo(url):
    pool = AsyncConnectionPool(url, open=False, min_size=1, max_size=3)
    await pool.open()
    return pool, CategorizationRepository(pool)


def test_migration_on_populated_db_and_idempotent():
    name, url = _create_db(8)  # dev state before Phase 2
    try:
        with psycopg.connect(url, autocommit=True) as c:
            cur = c.cursor()
            uid, hid = _mk_household(cur, "a")
            c1 = _mk_cat_old(cur, uid, hid, "Food")
            c2 = _mk_cat_old(cur, uid, hid, "food")  # duplicate name, different case
            c3 = _mk_cat_old(cur, uid, None, "Legacy")  # NULL household legacy
            cur.execute("INSERT INTO vendor_rules (user_id, household_id, vendor_regex, default_category_id) "
                        "VALUES (%s,%s,'acme',%s);", (uid, hid, c1))
            cur.execute("INSERT INTO vendor_rules (user_id, household_id, vendor_regex, default_category_id) "
                        "VALUES (%s,NULL,'legacy',%s);", (uid, c3))
            cur.execute("INSERT INTO transactions (user_id, household_id, amount, record_date, vendor_raw) "
                        "VALUES (%s,NULL,5,'2026-12-01','OLD ROW');", (uid,))
            tx = _mk_tx(cur, uid, hid)
        MigrationRunner(db_url=url).run_migrations()
        MigrationRunner(db_url=url).run_migrations()  # no-op re-run
        with psycopg.connect(url, autocommit=True) as c:
            cur = c.cursor()
            for f in ("011_categorization_schema.sql", "012_categorization_events.sql"):  # raw re-apply
                cur.execute(open(os.path.join(MIG_DIR, f), encoding="utf-8").read())
            cur.execute("SELECT id, name, kind FROM categories WHERE household_id = %s ORDER BY id;", (hid,))
            rows = cur.fetchall()
            assert rows[0][1] == "Food" and rows[1][1] == f"food ({c2})" and rows[0][2] == "spend"
            cur.execute("SELECT vendor_regex, vendor_key, hit_count FROM vendor_rules ORDER BY id;")
            assert cur.fetchall() == [("acme", None, 0), ("legacy", None, 0)]
            cur.execute("SELECT count(*) FROM transactions;")
            assert cur.fetchone()[0] == 2
            cur.execute("SELECT vendor_key, category_source, rule_id, review_reason FROM transactions WHERE id=%s;", (tx,))
            assert cur.fetchone() == (None, None, None, None)
            cur.execute("SELECT 1 FROM categorization_events;")
            assert cur.fetchall() == []  # no seed rows
    finally:
        _drop_db(name)


def _mk_cat_old(cur, uid, hid, name):
    cur.execute("INSERT INTO categories (user_id, household_id, name) VALUES (%s,%s,%s) RETURNING id;", (uid, hid, name))
    return cur.fetchone()[0]


async def test_two_household_isolation(fresh_db):
    with psycopg.connect(fresh_db, autocommit=True) as c:
        cur = c.cursor()
        ua, ha = _mk_household(cur, "a")
        ub, hb = _mk_household(cur, "b")
        ca = _mk_cat(cur, ua, ha, "Groceries")
        cb = _mk_cat(cur, ub, hb, "Groceries")  # same name allowed across households
        ca_inv = _mk_cat(cur, ua, ha, "Investments", "invest")
        # legacy NULL-household row must not break anything
        cur.execute("INSERT INTO categories (user_id, household_id, name) VALUES (%s,NULL,'Legacy');", (ua,))
    pool, repo = await _repo(fresh_db)
    try:
        ra = await repo.upsert_rule(ha, ua, "acme shop", False, ca, "manual")
        rb = await repo.upsert_rule(hb, ub, "acme shop", False, cb, "manual")
        assert ra["id"] != rb["id"] and ra["default_category_id"] == ca and rb["default_category_id"] == cb
        assert (await repo.get_rule(ha, "acme shop", False))["id"] == ra["id"]
        # B cannot touch A's rule
        assert await repo.update_rule_category(hb, ra["id"], cb) is None
        assert await repo.delete_rule(hb, ra["id"]) is False
        assert (await repo.get_rule(ha, "acme shop", False))["default_category_id"] == ca
        assert [r["id"] for r in await repo.list_rules(hb)] == [rb["id"]]
        # categories and kinds are scoped
        assert {c["name"] for c in await repo.list_categories(ha)} == {"Groceries", "Investments"}
        assert await repo.get_category_kind(ha, ca_inv) == "invest"
        assert await repo.get_category_kind(hb, ca_inv) is None
        # events scoped
        batch = uuid.uuid4()
        await repo.add_event(ha, ua, None, "manual", batch_id=batch, prev_status="needs_review", new_category_id=ca)
        assert len(await repo.list_events_by_batch(ha, batch)) == 1
        assert await repo.list_events_by_batch(hb, batch) == []
    finally:
        await pool.close()


async def test_rule_uniqueness_direction_and_manual_wins(fresh_db):
    with psycopg.connect(fresh_db, autocommit=True) as c:
        cur = c.cursor()
        u, h = _mk_household(cur, "a")
        c1, c2 = _mk_cat(cur, u, h, "One"), _mk_cat(cur, u, h, "Two")
    pool, repo = await _repo(fresh_db)
    try:
        debit = await repo.upsert_rule(h, u, "acme", False, c1, "learned")
        credit = await repo.upsert_rule(h, u, "acme", True, c2, "learned")
        assert debit["id"] != credit["id"]
        again = await repo.upsert_rule(h, u, "acme", False, c2, "manual")  # manual overrides learned
        assert again["id"] == debit["id"] and again["default_category_id"] == c2 and again["source"] == "manual"
        kept = await repo.upsert_rule(h, u, "acme", False, c1, "learned")  # learned never overrides manual
        assert kept["default_category_id"] == c2 and kept["source"] == "manual"
        assert len(await repo.list_rules(h)) == 2
        assert len(await repo.list_rules(h, source="learned")) == 1
        assert len(await repo.list_rules(h, q="ACM")) == 2
        await repo.increment_hit(h, debit["id"])
        assert (await repo.get_rule(h, "acme", False))["hit_count"] == 1
    finally:
        await pool.close()


async def test_delete_rule_keeps_transactions(fresh_db):
    with psycopg.connect(fresh_db, autocommit=True) as c:
        cur = c.cursor()
        u, h = _mk_household(cur, "a")
        cat = _mk_cat(cur, u, h, "One")
        tx = _mk_tx(cur, u, h)
    pool, repo = await _repo(fresh_db)
    try:
        rule = await repo.upsert_rule(h, u, "acme shop", False, cat, "manual", created_from_tx_id=tx)
        with psycopg.connect(fresh_db, autocommit=True) as c:
            c.execute("UPDATE transactions SET category_id=%s, category_source='rule', rule_id=%s WHERE id=%s;",
                      (cat, rule["id"], tx))
        assert await repo.delete_rule(h, rule["id"]) is True
        with psycopg.connect(fresh_db) as c:
            row = c.execute("SELECT category_id, rule_id FROM transactions WHERE id=%s;", (tx,)).fetchone()
        assert row == (cat, None)
    finally:
        await pool.close()


async def test_seed_idempotent_and_scoped(fresh_db):
    with psycopg.connect(fresh_db, autocommit=True) as c:
        cur = c.cursor()
        ua, ha = _mk_household(cur, "a")
        ub, hb = _mk_household(cur, "b")
        _mk_cat(cur, ua, ha, "groceries")  # pre-existing, different case: must not be duplicated
    async with await psycopg.AsyncConnection.connect(fresh_db, autocommit=True) as conn:
        first = await seed_household_categories(conn, ha, ua)
        second = await seed_household_categories(conn, ha, ua)
    assert first == len(DEFAULT_CATEGORIES) - 1 and second == 0
    pool, repo = await _repo(fresh_db)
    try:
        assert len(await repo.list_categories(ha)) == len(DEFAULT_CATEGORIES)
        assert await repo.list_categories(hb) == []
    finally:
        await pool.close()

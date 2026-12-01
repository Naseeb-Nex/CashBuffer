"""P2-N6: categorization backfill (synthetic data, own temp DB per test so counts are exact)."""
import os
import subprocess
import sys
import uuid

import psycopg
import pytest
from psycopg_pool import AsyncConnectionPool

from app.core.config import settings
from app.db.native_migrations.runner import MigrationRunner
from app.infrastructure.persistence.review_repository import ReviewRepository
from app.services.categorization_backfill import backfill_categorization
from app.services.review_service import undo_batch

ROOT = os.path.dirname(os.path.dirname(__file__))


@pytest.fixture
def db():
    name = f"cb_test_bf_{uuid.uuid4().hex[:8]}"
    base = settings.DATABASE_URL.rsplit("/", 1)[0]
    with psycopg.connect(base + "/postgres", autocommit=True) as c:
        c.execute(f"CREATE DATABASE {name};")
    url = f"{base}/{name}"
    MigrationRunner(db_url=url).run_migrations()
    yield url
    with psycopg.connect(base + "/postgres", autocommit=True) as c:
        c.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE);")


def _mk(cur, label):
    uid, hid = uuid.uuid4(), uuid.uuid4()
    cur.execute("INSERT INTO users (id, idp_user_id, email) VALUES (%s,%s,%s);", (uid, f"u_{uid}", f"{label}_{uid}@x.test"))
    cur.execute("INSERT INTO households (id, name) VALUES (%s,%s);", (hid, label))
    cur.execute("INSERT INTO household_members (household_id, user_id, role) VALUES (%s,%s,'owner');", (hid, uid))
    return uid, hid


def _cat(cur, uid, hid, name):
    cur.execute("INSERT INTO categories (user_id, household_id, name) VALUES (%s,%s,%s) RETURNING id;", (uid, hid, name))
    return cur.fetchone()[0]


def _tx(cur, uid, hid, vendor, cat=None, day=1, amount=10, inflow=False, source=None):
    cur.execute("INSERT INTO transactions (user_id, household_id, amount, record_date, vendor_raw, is_inflow, category_id, "
                "status, category_source) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id;",
                (uid, hid, amount, f"2026-11-{day:02d}", vendor, inflow, cat,
                 "categorized" if cat else "needs_review", source))
    return cur.fetchone()[0]


def _seed(url):
    with psycopg.connect(url, autocommit=True) as c:
        cur = c.cursor()
        ua, ha = _mk(cur, "a")
        ub, hb = _mk(cur, "b")
        food, shop = _cat(cur, ua, ha, "Food"), _cat(cur, ua, ha, "Shopping")
        bfood = _cat(cur, ub, hb, "Food")
        ids = {
            "z1": _tx(cur, ua, ha, "UPI/P2M/111111111111/ZOMATO", food, 1),
            "z2": _tx(cur, ua, ha, "UPI/P2M/222222222222/ZOMATO", food, 2),
            "z_pending": _tx(cur, ua, ha, "UPI/P2M/333333333333/ZOMATO", None, 3, 30),
            "m1": _tx(cur, ua, ha, "UPI/P2M/1/MIXSHOP", food, 4),
            "m2": _tx(cur, ua, ha, "UPI/P2M/2/MIXSHOP", shop, 5),
            "m_pending": _tx(cur, ua, ha, "UPI/P2M/3/MIXSHOP", None, 6, 99),
            "unk": _tx(cur, ua, ha, "UPI/P2M/4/NEWPLACE", None, 7, 55),
            "person": _tx(cur, ua, ha, "UPI/P2A/123456789012/RAMESH KUMAR/HDFC BANK", None, 8),
            "nov": _tx(cur, ua, ha, "Unknown Vendor", None, 9),
            "echo": _tx(cur, ua, ha, "UPI/P2M/5/ECHOSHOP", food, 10, source="rule"),  # rule-made tag is not learned from
            "b_pending": _tx(cur, ub, hb, "UPI/P2M/6/ZOMATO", None, 11),  # other household, untouched
            "b_tag": _tx(cur, ub, hb, "UPI/P2M/7/ZOMATO", bfood, 12),
        }
    return ua, ha, ub, hb, ids, food, shop


def _state(url, tx_id):
    with psycopg.connect(url) as c:
        return c.execute("SELECT category_id, status, category_source, vendor_key, review_reason FROM transactions "
                         "WHERE id = %s;", (tx_id,)).fetchone()


async def _run(url, hid, uid, apply):
    async with AsyncConnectionPool(url, open=False, min_size=1, max_size=2) as pool:
        return await backfill_categorization(ReviewRepository(pool), hid, uid, apply=apply)


async def test_dry_run_changes_nothing_and_reports(db):
    ua, ha, ub, hb, ids, food, shop = _seed(db)
    before = {k: _state(db, v) for k, v in ids.items()}
    rep = await _run(db, ha, ua, apply=False)
    assert {k: _state(db, v) for k, v in ids.items()} == before
    with psycopg.connect(db) as c:
        assert c.execute("SELECT count(*) FROM vendor_rules").fetchone()[0] == 0
        assert c.execute("SELECT count(*) FROM categorization_events").fetchone()[0] == 0
    assert rep["dry_run"] is True and rep["batch_id"] is None
    assert rep["total_transactions"] == 10 and rep["already_categorized"] == 5 and rep["pending"] == 5
    assert rep["would_auto_categorize"] == 1 and rep["rules_to_create"] == 1  # zomato only
    assert rep["conflict_vendors"] == 1 and rep["conflict_transactions"] == 1
    assert rep["still_unknown"] == 3 and rep["person_transfers_pending"] == 1
    tops = {t["vendor_key"] for t in rep["top_unknown_by_count"]}
    assert "newplace" in tops and "mixshop" in tops and "ramesh kumar" not in tops  # no personal names in the report
    assert rep["top_unknown_by_amount"][0]["vendor_key"] == "mixshop"
    assert rep["holdout"]["evaluated"] == 2 and rep["holdout"]["covered"] == 2 and rep["holdout"]["correct"] == 1 and rep["holdout"]["precision_pct"] == 50.0  # zomato right, mixshop flipped


async def test_apply_idempotent_conflict_isolation_and_undo(db):
    ua, ha, ub, hb, ids, food, shop = _seed(db)
    b_before = _state(db, ids["b_pending"])
    rep = await _run(db, ha, ua, apply=True)
    assert rep["batch_id"] and rep["rules_created"] == 1 and rep["auto_categorized"] == 1
    assert _state(db, ids["z_pending"]) == (food, "categorized", "rule", "zomato", None)
    assert _state(db, ids["m_pending"])[0] is None and _state(db, ids["m_pending"])[4] == "conflict"
    assert _state(db, ids["unk"])[3:] == ("newplace", "new_vendor")
    assert _state(db, ids["person"])[0] is None  # people never auto-categorized
    assert _state(db, ids["nov"])[4] == "no_vendor"
    assert _state(db, ids["b_pending"]) == b_before  # other household untouched
    with psycopg.connect(db) as c:
        assert c.execute("SELECT vendor_key, source FROM vendor_rules WHERE household_id = %s", (ha,)).fetchall() == [("zomato", "learned")]
    again = await _run(db, ha, ua, apply=True)  # idempotent re-run
    assert again["batch_id"] is None and again["auto_categorized"] == 0 and again["rules_created"] == 0
    # undo restores the pending row and removes the learned rule
    async with AsyncConnectionPool(db, open=False, min_size=1, max_size=2) as pool:
        n = await undo_batch(ReviewRepository(pool), ha, ua, uuid.UUID(rep["batch_id"]))
    assert n == 1
    assert _state(db, ids["z_pending"])[:3] == (None, "needs_review", None)
    with psycopg.connect(db) as c:
        assert c.execute("SELECT count(*) FROM vendor_rules").fetchone()[0] == 0


def test_cli_refuses_without_explicit_database_and_confirmation(db):
    script = os.path.join(ROOT, "scripts", "categorization_backfill.py")

    def run(*args):
        return subprocess.run([sys.executable, script, *args], capture_output=True, text=True,
                              env={**os.environ, "DATABASE_URL": db})

    assert run("--household-id", str(uuid.uuid4())).returncode != 0  # no --database-url: the env is NOT used
    r = run("--database-url", db.rsplit("/", 1)[0] + "/", "--household-id", str(uuid.uuid4()))
    assert r.returncode != 0 and "name the database" in r.stderr
    r = run("--database-url", db, "--household-id", str(uuid.uuid4()), "--apply")
    assert r.returncode != 0 and "--confirm-db" in r.stderr
    ua, ha, *_ = _seed(db)
    ok = run("--database-url", db, "--household-id", str(ha))
    assert ok.returncode == 0 and "DRY RUN" in ok.stdout and "Top unknown vendors" in ok.stdout

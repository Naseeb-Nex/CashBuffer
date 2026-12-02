import csv
import io
from datetime import date

import pytest

from app.api.auth import get_current_user
from app.services.explorer import safe_cell
from app.services.transactions import create_transaction
from main import app

T = "/api/v1/transactions"
HEADER = "id,record_date,vendor,amount,currency,direction,category,status"


@pytest.fixture(autouse=True)
def _clean():
    yield
    app.dependency_overrides.pop(get_current_user, None)


async def tx(db, uid, amount, d, vendor, inflow=False, cat=None):
    return await create_transaction(db, user_id=uid, amount=amount, currency="INR", is_inflow=inflow,
                                    record_date=d, vendor_raw=vendor, category_id=cat, auto_categorize=False)


@pytest.fixture
async def seeded(db_session, unique_user_alice):
    a = unique_user_alice
    first = await tx(db_session, a, 1000, date(2026, 11, 1), "Salary Acme", inflow=True)
    cat = (await db_session.create_category(first.user_id, "Food")).id
    await tx(db_session, a, 300, date(2026, 11, 2), "Swiggy 50%_off", cat=cat)
    await tx(db_session, a, 120, date(2026, 11, 3), "Swiggy Instamart", cat=cat)
    await tx(db_session, a, 50, date(2026, 11, 3), '=HYPERLINK("http://x")')
    await tx(db_session, a, 70, date(2026, 11, 3), 'Cab, "Ola"\nride')
    app.dependency_overrides[get_current_user] = lambda: a
    return a, cat


async def ids(client, qs):
    r = await client.get(f"{T}?{qs}")
    assert r.status_code == 200
    return [t["vendor_raw"] for t in r.json()], int(r.headers["X-Total-Count"])


async def test_filters_and_total(client, seeded):
    _, cat = seeded
    assert (await ids(client, "limit=100"))[1] == 5
    assert await ids(client, "q=swiggy") == (["Swiggy Instamart", "Swiggy 50%_off"], 2)
    assert (await ids(client, "q=%25_"))[1] == 1 and (await ids(client, "q=%25"))[1] == 1  # wildcards are literal
    assert (await ids(client, f"category_id={cat}"))[1] == 2
    assert (await ids(client, "uncategorized=true"))[1] == 3
    assert (await ids(client, "direction=in"))[0] == ["Salary Acme"]
    assert (await ids(client, "direction=out&min_amount=100&max_amount=300"))[1] == 2
    assert (await ids(client, "start_date=2026-11-03&end_date=2026-11-03"))[1] == 3
    assert (await ids(client, "status=parsed"))[1] == 3 and (await ids(client, "status=categorized"))[1] == 2
    assert (await client.get(f"{T}?uncategorized=true&category_id={cat}")).status_code == 422
    assert (await client.get(f"{T}?direction=sideways")).status_code == 422


async def test_pagination_total_and_stable_order(client, seeded):
    everything, total = await ids(client, "limit=100")
    assert total == 5 and len(everything) == 5
    p1, t1 = await ids(client, "limit=2&offset=0")
    p2, _ = await ids(client, "limit=2&offset=2")
    p3, t3 = await ids(client, "limit=2&offset=4")
    assert p1 + p2 + p3 == everything and t1 == t3 == 5  # total ignores paging; same-date rows keep id order


async def test_isolation_and_auth(client, seeded, unique_user_bob):
    app.dependency_overrides[get_current_user] = lambda: unique_user_bob
    assert await ids(client, "limit=100") == ([], 0)
    assert (await client.get(f"{T}/export.csv")).text.strip() == HEADER
    app.dependency_overrides.pop(get_current_user)
    assert (await client.get(T)).status_code == 401
    assert (await client.get(f"{T}/export.csv")).status_code == 401


async def test_export_csv(client, seeded):
    r = await client.get(f"{T}/export.csv?direction=out&q=swiggy")
    assert r.headers["content-type"].startswith("text/csv") and "transactions.csv" in r.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(r.text)))
    assert ",".join(rows[0]) == HEADER and len(rows) == 3
    assert rows[1][2:] == ["Swiggy Instamart", "120.00", "INR", "out", "Food", "categorized"]
    rows = list(csv.reader(io.StringIO((await client.get(f"{T}/export.csv")).text)))
    vendors = [x[2] for x in rows[1:]]
    assert len(rows) == 6
    assert "'=HYPERLINK(\"http://x\")" in vendors and 'Cab, "Ola"\nride' in vendors  # injection quoted, CSV escaping kept


def test_safe_cell():
    assert [safe_cell(x) for x in ["=1+1", "+1", "-1", "@a", "\tx", "ok", 5]] == ["'=1+1", "'+1", "'-1", "'@a", "'\tx", "ok", 5]

from datetime import date

import pytest

from app.api.auth import get_current_user
from app.services import analytics as svc
from app.services.transactions import create_transaction
from main import app

U = "/api/v1/analytics"
NOW = date(2026, 11, 12)  # a Thursday


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    monkeypatch.setattr(svc, "today", lambda: NOW)
    yield
    app.dependency_overrides.pop(get_current_user, None)


def as_user(uid):
    app.dependency_overrides[get_current_user] = lambda: uid


async def tx(db, uid, amount, d, inflow=False, vendor="V", cur="INR", cat=None):
    return await create_transaction(db, user_id=uid, amount=amount, currency=cur, is_inflow=inflow,
                                    record_date=d, vendor_raw=vendor, category_id=cat, auto_categorize=False)


@pytest.fixture
async def seeded(db_session, unique_user_alice):
    uid = unique_user_alice
    first = await tx(db_session, uid, 1000, date(2026, 11, 1), inflow=True, vendor="Salary")
    cat = await db_session.create_category(first.user_id, "Food")
    await tx(db_session, uid, 300, date(2026, 11, 1), cat=cat.id)         # first day, inclusive
    await tx(db_session, uid, 100, date(2026, 11, 10), cat=cat.id)
    await tx(db_session, uid, 50, date(2026, 11, 10))                     # uncategorized
    await tx(db_session, uid, 20, date(2026, 11, 12), inflow=True, vendor="Refund")  # refund = inflow
    await tx(db_session, uid, 400, date(2026, 10, 20))                    # previous period (Oct 4..31 for a 28d range? see test)
    await tx(db_session, uid, 999, date(2026, 12, 1))                     # outside any November range
    as_user(uid)
    return uid, cat.id


async def test_overview_totals_and_defaults(client, seeded):
    r = (await client.get(f"{U}/overview")).json()  # default = Nov 1..today
    assert r["period"] == {"from": "2026-11-01", "to": "2026-11-12", "days": 12}
    assert r["totals"]["inflow"] == 1020.0 and r["totals"]["outflow"] == 450.0
    assert r["totals"]["net"] == 570.0 and r["totals"]["tx_count"] == 5
    assert r["totals"]["savings_rate_pct"] == 55.88 and r["totals"]["avg_daily_spend"] == 37.5
    assert r["previous"] is None and r["delta"] is None
    assert r["projection"] == {"days_elapsed": 12, "days_in_month": 30, "daily_run_rate": 37.5,
                               "projected_outflow": 1125.0}
    assert r["review"]["uncategorized_count"] >= 5 and r["last_tx_date"] == "2026-12-01"
    assert r["buffer"]["all_time_net"] == 1020 - 450 - 400 - 999


async def test_overview_compare_prev(client, seeded):
    r = (await client.get(f"{U}/overview?from=2026-11-01&to=2026-11-30&compare=prev")).json()
    assert r["previous"]["from"] == "2026-10-02" and r["previous"]["to"] == "2026-10-31"
    assert r["previous"]["outflow"] == 400.0 and r["previous"]["inflow"] == 0.0
    assert r["delta"]["outflow_pct"] == 12.5 and r["delta"]["inflow_pct"] is None


async def test_day_boundaries_inclusive(client, seeded):
    r = (await client.get(f"{U}/overview?from=2026-11-10&to=2026-11-10")).json()
    assert r["totals"]["outflow"] == 150.0 and r["totals"]["tx_count"] == 2
    r = (await client.get(f"{U}/overview?from=2026-11-02&to=2026-11-09")).json()
    assert r["totals"]["tx_count"] == 0 and r["totals"]["savings_rate_pct"] is None


async def test_empty_account(client, unique_user_bob):
    as_user(unique_user_bob)
    r = (await client.get(f"{U}/overview")).json()
    assert r["currency"] == "INR" and r["currencies_seen"] == [] and r["totals"]["tx_count"] == 0
    assert r["last_tx_date"] is None and r["projection"] is None
    assert (await client.get(f"{U}/categories")).json()["items"] == []
    assert len((await client.get(f"{U}/timeseries?granularity=week")).json()["points"]) == 3  # Oct 26, Nov 2, Nov 9


async def test_isolation(client, seeded, unique_user_bob):
    as_user(unique_user_bob)
    assert (await client.get(f"{U}/overview")).json()["totals"]["tx_count"] == 0


async def test_mixed_currencies(client, db_session, unique_user_alice):
    await tx(db_session, unique_user_alice, 10, date(2026, 11, 2), cur="INR")
    await tx(db_session, unique_user_alice, 20, date(2026, 11, 3), cur="INR")
    await tx(db_session, unique_user_alice, 5, date(2026, 11, 4), cur="USD")
    as_user(unique_user_alice)
    r = (await client.get(f"{U}/overview")).json()
    assert r["mixed_currencies"] and r["currency"] == "INR" and r["totals"]["outflow"] == 30.0
    assert r["currencies_seen"] == [{"currency": "INR", "count": 2}, {"currency": "USD", "count": 1}]
    assert (await client.get(f"{U}/overview?currency=USD")).json()["totals"]["outflow"] == 5.0


async def test_categories(client, seeded):
    _, cat = seeded
    r = (await client.get(f"{U}/categories?from=2026-11-01&to=2026-11-30&compare=prev")).json()
    assert [(i["category_id"], i["total"], i["count"]) for i in r["items"]] == [(cat, 400.0, 2), (None, 50.0, 1)]
    assert r["items"][1]["name"] == "Uncategorized" and r["total"] == 450.0
    assert round(sum(i["share_pct"] for i in r["items"])) == 100
    assert r["items"][0]["previous_total"] == 0.0
    r = (await client.get(f"{U}/categories?from=2026-11-01&to=2026-11-30&direction=in")).json()
    assert r["total"] == 1020.0


async def test_timeseries_zero_filled(client, seeded):
    r = (await client.get(f"{U}/timeseries?from=2026-11-08&to=2026-11-12")).json()
    assert [p["bucket"] for p in r["points"]] == [f"2026-11-{d:02d}" for d in range(8, 13)]
    assert [p["outflow"] for p in r["points"]] == [0.0, 0.0, 150.0, 0.0, 0.0]
    assert r["points"][4]["inflow"] == 20.0 and r["points"][4]["cumulative_net"] == -130.0
    w = (await client.get(f"{U}/timeseries?from=2026-11-04&to=2026-11-12&granularity=week")).json()["points"]
    assert [p["bucket"] for p in w] == ["2026-11-02", "2026-11-09"]  # Mondays
    assert w[1]["outflow"] == 150.0 and w[1]["inflow"] == 20.0
    m = (await client.get(f"{U}/timeseries?from=2026-10-01&to=2026-12-31&granularity=month")).json()["points"]
    assert [(p["bucket"], p["outflow"], p["count"]) for p in m] == [
        ("2026-10-01", 400.0, 1), ("2026-11-01", 450.0, 5), ("2026-12-01", 999.0, 1)]


@pytest.mark.parametrize("q", [
    "overview?from=2026-11-10&to=2026-11-01", "overview?from=nope", "timeseries?granularity=year",
    "timeseries?from=2025-01-01&to=2026-11-01", "categories?direction=sideways",
    "overview?from=2010-01-01&to=2026-11-01",
])
async def test_bad_params_422(client, unique_user_alice, q):
    as_user(unique_user_alice)
    assert (await client.get(f"{U}/{q}")).status_code == 422


async def test_requires_auth(client):
    assert (await client.get(f"{U}/overview")).status_code == 401

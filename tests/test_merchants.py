from datetime import date, timedelta

import pytest

from app.api.auth import get_current_user
from app.services import analytics as an
from app.services import merchants as mer
from app.services.transactions import create_transaction
from main import app

U = "/api/v1/analytics"
NOW = date(2026, 12, 2)


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    monkeypatch.setattr(an, "today", lambda: NOW)
    yield
    app.dependency_overrides.pop(get_current_user, None)


async def tx(db, uid, amount, d, vendor, inflow=False, cur="INR"):
    return await create_transaction(db, user_id=uid, amount=amount, currency=cur, is_inflow=inflow,
                                    record_date=d, vendor_raw=vendor, auto_categorize=False)


def days(start, *offsets):
    return [start + timedelta(days=o) for o in offsets]


def test_detect_monthly_weekly_jitter_and_negatives():
    m = [date(2026, 8, 5), date(2026, 9, 5), date(2026, 10, 5), date(2026, 11, 5)]
    r = mer.detect(m, [649.0] * 4, NOW)
    assert r["cadence"] == "monthly" and r["next_expected"] == date(2026, 12, 5) and r["confidence"] == 0.97
    assert mer.detect(m, [600, 649, 690, 640], NOW)["cadence"] == "monthly"        # amount jitter inside 15 %
    assert mer.detect(m, [100, 649, 649, 649], NOW) is None                         # amount jitter outside
    w = days(date(2026, 11, 1), 0, 7, 14, 21)
    assert mer.detect(w, [50.0] * 4, NOW)["cadence"] == "weekly"
    assert mer.detect(m[:2], [649.0] * 2, NOW) is None                              # 2 occurrences
    assert mer.detect(days(date(2026, 9, 1), 0, 3, 40, 41), [10.0] * 4, NOW) is None  # irregular gaps
    assert mer.detect(days(date(2026, 1, 5), 0, 30, 61), [99.0] * 3, NOW) is None      # stale (cancelled)
    assert mer.detect([date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31)], [5.0] * 3, date(2026, 4, 5))["next_expected"] == date(2026, 4, 30)


def test_merchant_key_groups_variants_and_falls_back():
    assert mer.merchant_key("UPI/SWIGGY/4412/Food")[0] == mer.merchant_key("UPI/SWIGGY/9981/Food")[0]
    k, disp = mer.merchant_key("???")
    assert k and disp


async def test_merchants_endpoint(client, db_session, unique_user_alice, unique_user_bob):
    a = unique_user_alice
    await tx(db_session, a, 300, date(2026, 11, 3), "UPI/SWIGGY/4412/Food")
    await tx(db_session, a, 200, date(2026, 11, 9), "UPI/SWIGGY/9981/Food")
    await tx(db_session, a, 5000, date(2026, 11, 10), "UPI/AMAZON PAY/1/x")
    await tx(db_session, a, 700, date(2026, 11, 11), "UPI/ZOMATO/2/x")
    await tx(db_session, a, 900, date(2026, 10, 11), "UPI/ZOMATO/3/x")   # outside range
    await tx(db_session, a, 100, date(2026, 11, 12), "NEFT/REFUNDER/1", inflow=True)
    await tx(db_session, unique_user_bob, 99999, date(2026, 11, 5), "UPI/BOBSHOP/1/x")
    app.dependency_overrides[get_current_user] = lambda: a
    r = (await client.get(f"{U}/merchants?from=2026-11-01&to=2026-11-30")).json()
    assert [(i["key"], i["total"], i["count"], i["avg"]) for i in r["items"]] == [
        ("amazon pay", 5000.0, 1, 5000.0), ("zomato", 700.0, 1, 700.0), ("swiggy", 500.0, 2, 250.0)]
    assert r["items"][2]["last_date"] == "2026-11-09" and r["items"][2]["sample_raw"].endswith("9981/Food")
    assert len((await client.get(f"{U}/merchants?from=2026-11-01&to=2026-11-30&limit=1")).json()["items"]) == 1
    r = (await client.get(f"{U}/merchants?from=2026-11-01&to=2026-11-30&direction=in")).json()
    assert [i["total"] for i in r["items"]] == [100.0]
    assert (await client.get(f"{U}/merchants?limit=0")).status_code == 422


async def test_recurring_endpoint(client, db_session, unique_user_alice, unique_user_bob):
    a = unique_user_alice
    for d in [date(2026, 8, 5), date(2026, 9, 5), date(2026, 10, 5), date(2026, 11, 5)]:
        await tx(db_session, a, 649, d, "NETFLIX.COM")
    for d in days(date(2026, 11, 1), 0, 7, 14, 21):
        await tx(db_session, a, 120, d, "UPI/MILKMAN/1/x")
    for d in days(date(2026, 9, 1), 0, 3, 40):
        await tx(db_session, a, 500, d, "UPI/RANDOM CAFE/1/x")           # only 3, irregular
    await tx(db_session, unique_user_bob, 1, date(2026, 11, 5), "NETFLIX.COM")
    app.dependency_overrides[get_current_user] = lambda: a
    r = (await client.get(f"{U}/recurring")).json()
    assert [(i["key"], i["cadence"], i["avg_amount"], i["occurrences"]) for i in r["items"]] == [
        ("netflix.com", "monthly", 649.0, 4), ("milkman", "weekly", 120.0, 4)]
    assert r["items"][0]["next_expected"] == "2026-12-05" and r["items"][0]["last_date"] == "2026-11-05"
    assert r["total_monthly"] == round(649 + 120 * 52 / 12, 2)
    app.dependency_overrides[get_current_user] = lambda: unique_user_bob
    assert (await client.get(f"{U}/recurring")).json()["items"] == []

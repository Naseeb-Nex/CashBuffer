"""Analytics aggregates (Phase 3). Contract: docs/analytics-contract.md. Read-only SQL, no migration."""

import calendar
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from psycopg.rows import dict_row

from app.infrastructure.persistence.native_repository import NativeRepository

TZ = ZoneInfo("Asia/Kolkata")
SCOPE = "(user_id = %s OR household_id = %s)"  # the caller's own rows and their household's


def today() -> date:
    return datetime.now(TZ).date()


def r2(x: Any) -> float:
    return round(float(x or 0), 2)


def pct(num: float, base: float) -> float | None:
    return None if not base else round(num / base * 100, 2)


async def scope_of(repo: NativeRepository, idp: str) -> tuple[str, str] | None:
    user = await repo.get_user_by_idp(idp) or await repo.get_user_by_id(idp)
    if not user:
        return None
    return str(user.id), await repo.get_primary_household_id(str(user.id))


async def _q(repo: NativeRepository, sql: str, params: tuple) -> list[dict]:
    async with repo.pool.connection() as conn:
        async with conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(sql, params)
            return await cur.fetchall()


async def _currencies(repo, sc, d1: date, d2: date) -> list[dict]:
    return await _q(
        repo,
        f"SELECT currency, COUNT(*) AS count FROM transactions WHERE {SCOPE} "
        "AND record_date BETWEEN %s AND %s GROUP BY currency ORDER BY count DESC, currency",
        (*sc, d1, d2),
    )


async def resolve_currency(repo, sc, d1: date, d2: date, currency: str | None):
    seen = await _currencies(repo, sc, d1, d2) if sc else []
    chosen = currency or (seen[0]["currency"] if seen else "INR")
    return chosen, [{"currency": s["currency"], "count": s["count"]} for s in seen]


async def _totals(repo, sc, d1: date, d2: date, cur: str) -> dict:
    row = (
        await _q(
            repo,
            "SELECT COALESCE(SUM(amount) FILTER (WHERE is_inflow), 0) AS i, "
            "COALESCE(SUM(amount) FILTER (WHERE NOT is_inflow), 0) AS o, COUNT(*) AS n "
            f"FROM transactions WHERE {SCOPE} AND currency = %s AND record_date BETWEEN %s AND %s",
            (*sc, cur, d1, d2),
        )
    )[0]
    i, o = r2(row["i"]), r2(row["o"])
    return {"inflow": i, "outflow": o, "net": r2(i - o), "savings_rate_pct": pct(i - o, i), "tx_count": row["n"]}


async def overview(repo, idp: str, d1: date, d2: date, currency: str | None, compare: bool) -> dict:
    sc = await scope_of(repo, idp)
    cur, seen = await resolve_currency(repo, sc, d1, d2, currency)
    days = (d2 - d1).days + 1
    out: dict[str, Any] = {
        "period": {"from": d1.isoformat(), "to": d2.isoformat(), "days": days},
        "currency": cur,
        "currencies_seen": seen,
        "mixed_currencies": len(seen) > 1,
    }
    if not sc:
        t = {"inflow": 0.0, "outflow": 0.0, "net": 0.0, "savings_rate_pct": None, "tx_count": 0}
        out.update(totals={**t, "avg_daily_spend": 0.0}, previous=None, delta=None,
                   buffer={"all_time_net": 0.0}, projection=None,
                   review={"uncategorized_count": 0, "needs_review_count": 0}, last_tx_date=None)
        return out
    t = await _totals(repo, sc, d1, d2, cur)
    out["totals"] = {**t, "avg_daily_spend": r2(t["outflow"] / days)}
    out["previous"] = out["delta"] = None
    if compare:
        p2 = d1 - timedelta(days=1)
        p1 = p2 - timedelta(days=days - 1)
        p = await _totals(repo, sc, p1, p2, cur)
        out["previous"] = {"from": p1.isoformat(), "to": p2.isoformat(), **p}
        out["delta"] = {
            "inflow_pct": pct(t["inflow"] - p["inflow"], p["inflow"]),
            "outflow_pct": pct(t["outflow"] - p["outflow"], p["outflow"]),
            "net_pct": pct(t["net"] - p["net"], abs(p["net"])),
        }
    allt = (
        await _q(
            repo,
            "SELECT COALESCE(SUM(CASE WHEN is_inflow THEN amount ELSE -amount END), 0) AS net "
            f"FROM transactions WHERE {SCOPE} AND currency = %s",
            (*sc, cur),
        )
    )[0]
    out["buffer"] = {"all_time_net": r2(allt["net"])}
    now = today()
    m = await _totals(repo, sc, now.replace(day=1), now, cur)
    dim = calendar.monthrange(now.year, now.month)[1]
    rate = m["outflow"] / now.day
    out["projection"] = (
        {"days_elapsed": now.day, "days_in_month": dim, "daily_run_rate": r2(rate),
         "projected_outflow": r2(rate * dim)} if m["outflow"] else None
    )
    rv = (
        await _q(
            repo,
            "SELECT COUNT(*) FILTER (WHERE category_id IS NULL) AS u, "
            "COUNT(*) FILTER (WHERE status = 'needs_review') AS n, MAX(record_date) AS last "
            f"FROM transactions WHERE {SCOPE}",
            sc,
        )
    )[0]
    out["review"] = {"uncategorized_count": rv["u"], "needs_review_count": rv["n"]}
    out["last_tx_date"] = rv["last"].isoformat() if rv["last"] else None
    return out


def _bucket_start(d: date, g: str) -> date:
    return {"day": d, "week": d - timedelta(days=d.weekday()), "month": d.replace(day=1)}[g]


def _next(d: date, g: str) -> date:
    if g == "month":
        return (d.replace(day=28) + timedelta(days=4)).replace(day=1)
    return d + timedelta(days=1 if g == "day" else 7)


async def timeseries(repo, idp: str, d1: date, d2: date, currency: str | None, g: str) -> dict:
    sc = await scope_of(repo, idp)
    cur, _ = await resolve_currency(repo, sc, d1, d2, currency)
    rows = {}
    if sc:
        for r in await _q(
            repo,
            "SELECT date_trunc(%s, record_date)::date AS b, "
            "COALESCE(SUM(amount) FILTER (WHERE is_inflow), 0) AS i, "
            "COALESCE(SUM(amount) FILTER (WHERE NOT is_inflow), 0) AS o, COUNT(*) AS n "
            f"FROM transactions WHERE {SCOPE} AND currency = %s AND record_date BETWEEN %s AND %s GROUP BY b",
            (g, *sc, cur, d1, d2),
        ):
            rows[r["b"]] = r
    points, b, cum, last = [], _bucket_start(d1, g), 0.0, _bucket_start(d2, g)
    while b <= last:
        r = rows.get(b)
        i, o = (r2(r["i"]), r2(r["o"])) if r else (0.0, 0.0)
        cum = r2(cum + i - o)
        points.append({"bucket": b.isoformat(), "inflow": i, "outflow": o, "net": r2(i - o),
                       "cumulative_net": cum, "count": r["n"] if r else 0})
        b = _next(b, g)
    return {"granularity": g, "currency": cur, "period": {"from": d1.isoformat(), "to": d2.isoformat()},
            "points": points}


async def _by_category(repo, sc, d1, d2, cur, inflow: bool) -> dict:
    rows = await _q(
        repo,
        "SELECT t.category_id AS id, MAX(c.name) AS name, SUM(t.amount) AS total, COUNT(*) AS n "
        "FROM transactions t LEFT JOIN categories c ON c.id = t.category_id "
        "WHERE (t.user_id = %s OR t.household_id = %s) AND t.currency = %s AND t.is_inflow = %s "
        "AND t.record_date BETWEEN %s AND %s GROUP BY t.category_id",
        (*sc, cur, inflow, d1, d2),
    )
    return {r["id"]: r for r in rows}


async def categories(repo, idp: str, d1: date, d2: date, currency: str | None, compare: bool,
                     direction: str) -> dict:
    sc = await scope_of(repo, idp)
    cur, _ = await resolve_currency(repo, sc, d1, d2, currency)
    inflow = direction == "in"
    now_rows = await _by_category(repo, sc, d1, d2, cur, inflow) if sc else {}
    prev = {}
    if sc and compare:
        days = (d2 - d1).days + 1
        p2 = d1 - timedelta(days=1)
        prev = await _by_category(repo, sc, p2 - timedelta(days=days - 1), p2, cur, inflow)
    total = r2(sum(r["total"] for r in now_rows.values()))
    items = [
        {"category_id": k, "name": (r["name"] or "Uncategorized") if k is not None else "Uncategorized",
         "total": r2(r["total"]), "share_pct": pct(float(r["total"]), total), "count": r["n"],
         "previous_total": (r2(prev[k]["total"]) if k in prev else 0.0) if compare else None}
        for k, r in now_rows.items()
    ]
    items.sort(key=lambda x: (-x["total"], x["name"], x["category_id"] is None, x["category_id"] or 0))
    return {"direction": direction, "currency": cur, "period": {"from": d1.isoformat(), "to": d2.isoformat()},
            "total": total, "items": items}

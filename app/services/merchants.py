"""Top merchants and recurring-payment detection (Phase 3). Contract: docs/analytics-contract.md."""

from datetime import date, timedelta
from statistics import median

from app.domain.vendor_key import normalize_vendor
from app.services import analytics as an


def merchant_key(raw: str | None) -> tuple[str, str]:
    """(key, display) for one raw vendor string. The only grouping rule: swap this to change merchants + recurring."""
    vk = normalize_vendor(raw)
    if vk.key:
        return vk.key, vk.display or vk.key
    fallback = " ".join((raw or "").upper().split()) or "UNKNOWN"
    return fallback.casefold(), fallback  # normalizer gave up: group by raw text so no spend is dropped


async def _rows(repo, sc, d1: date, d2: date, cur: str, inflow: bool) -> list[dict]:
    return await an._q(
        repo,
        f"SELECT record_date, amount, vendor_raw FROM transactions WHERE {an.SCOPE} AND currency = %s "
        "AND is_inflow = %s AND record_date BETWEEN %s AND %s ORDER BY record_date, id",
        (*sc, cur, inflow, d1, d2),
    )


async def merchants(repo, idp: str, d1: date, d2: date, currency: str | None, direction: str, limit: int) -> dict:
    sc = await an.scope_of(repo, idp)
    cur, _ = await an.resolve_currency(repo, sc, d1, d2, currency)
    groups: dict[str, dict] = {}
    for r in await _rows(repo, sc, d1, d2, cur, direction == "in") if sc else []:
        key, display = merchant_key(r["vendor_raw"])
        g = groups.setdefault(key, {"merchant": display, "key": key, "total": 0.0, "count": 0})
        g["total"] += float(r["amount"])
        g["count"] += 1
        g["last_date"], g["sample_raw"] = r["record_date"], r["vendor_raw"]  # rows are ordered: last write = newest
    items = sorted(groups.values(), key=lambda g: (-round(g["total"], 2), g["merchant"], g["key"]))[:limit]
    return {
        "direction": direction, "currency": cur,
        "period": {"from": d1.isoformat(), "to": d2.isoformat()},
        "items": [
            {"merchant": g["merchant"], "key": g["key"], "sample_raw": g["sample_raw"], "total": an.r2(g["total"]),
             "count": g["count"], "avg": an.r2(g["total"] / g["count"]), "last_date": g["last_date"].isoformat()}
            for g in items
        ],
    }


CADENCES = {"weekly": 7, "monthly": 30, "yearly": 365}
TOL_GAP, TOL_AMOUNT = 0.20, 0.15


def _add_month(d: date) -> date:
    y, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
    for day in (d.day, 30, 29, 28):  # clamp 31st etc.
        try:
            return date(y, m, day)
        except ValueError:
            continue
    return d


def detect(dates: list[date], amounts: list[float], now: date) -> dict | None:
    """Pure detector for one merchant's outflows (dates ascending). Returns cadence info or None."""
    if len(dates) < 3:
        return None
    gaps = [(b - a).days for a, b in zip(dates, dates[1:])]
    med = median(gaps)
    cadence = next((c for c, n in CADENCES.items() if abs(med - n) <= n * TOL_GAP), None)
    if not cadence or med == 0:
        return None
    gap_dev = max(abs(g - med) for g in gaps) / med
    avg = sum(amounts) / len(amounts)
    amt_dev = max(abs(a - avg) for a in amounts) / avg
    if gap_dev > TOL_GAP or amt_dev > TOL_AMOUNT or (now - dates[-1]).days > 2 * med:
        return None
    last = dates[-1]
    nxt = {"weekly": last + timedelta(days=7), "monthly": _add_month(last),
           "yearly": last.replace(year=last.year + 1, day=min(last.day, 28))}[cadence]
    return {"cadence": cadence, "avg_amount": avg, "next_expected": nxt,
            "confidence": max(0.0, round(1 - (gap_dev + amt_dev), 2))}


async def recurring(repo, idp: str, currency: str | None) -> dict:
    sc = await an.scope_of(repo, idp)
    now = an.today()
    d1 = now - timedelta(days=365)
    cur, _ = await an.resolve_currency(repo, sc, d1, now, currency)
    groups: dict[str, dict] = {}
    for r in await _rows(repo, sc, d1, now, cur, False) if sc else []:
        key, display = merchant_key(r["vendor_raw"])
        g = groups.setdefault(key, {"merchant": display, "key": key, "dates": [], "amounts": []})
        g["dates"].append(r["record_date"])
        g["amounts"].append(float(r["amount"]))
    items = []
    for g in groups.values():
        d = detect(g["dates"], g["amounts"], now)
        if d:
            monthly = d["avg_amount"] * {"weekly": 52 / 12, "monthly": 1, "yearly": 1 / 12}[d["cadence"]]
            items.append((monthly, {
                "merchant": g["merchant"], "key": g["key"], "cadence": d["cadence"],
                "avg_amount": an.r2(d["avg_amount"]), "occurrences": len(g["dates"]),
                "last_date": g["dates"][-1].isoformat(), "next_expected": d["next_expected"].isoformat(),
                "confidence": d["confidence"]}))
    items.sort(key=lambda t: (-round(t[0], 2), t[1]["merchant"], t[1]["key"]))
    return {"currency": cur, "total_monthly": an.r2(sum(m for m, _ in items)), "items": [i for _, i in items]}

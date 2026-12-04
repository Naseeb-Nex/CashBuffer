# Analytics API contract (Phase 3)

Status: v1 contract for P3-N1 (overview, timeseries, categories) and P3-N5a (merchants, recurring).
UI code can build against the fixtures below. Base path: `/api/v1`. All endpoints are GET, need the same
Bearer token as the rest of the API, and are read-only (no migration).

## Conventions

- Scope: the caller's own data (their user and their household). Never another household's.
- Dates are ISO `YYYY-MM-DD`. `record_date` is a plain calendar date (no time zone). "Today" is the
  current date in `Asia/Kolkata`. Weeks start on Monday.
- Money is a JSON number with at most 2 decimals, always positive. Direction comes from the field name
  (`inflow` / `outflow`), never from a sign. A refund is stored as an inflow, so it counts as inflow.
- Percent fields end in `_pct` and are plain percentages (`12.5` means 12.5 %). They are `null` when the
  base is 0 (cannot divide), never `Infinity` or `NaN`.
- Every list is deterministic: sorted as stated, ties broken by name then id.
- Errors: `422` for a bad parameter (bad date, `from` after `to`, range over 5 years, unknown granularity),
  `401` without a token.

### Common query parameters

| name | default | meaning |
|---|---|---|
| `from` | first day of the current month | start date, inclusive |
| `to` | today | end date, inclusive |
| `currency` | most used currency in the range | 3 letter code. Only that currency is summed |
| `compare` | none | `prev` adds the previous period: same length, ending the day before `from` |

If more than one currency exists in the range, `overview.mixed_currencies` is `true` and the UI shows a
notice. Day 1 UI treats everything as INR; totals only ever contain one currency.
Transfers and credit-card bill payments are counted like any other transaction (known double counting,
shown as a footnote in the UI).

---

## GET /analytics/overview

Params: `from`, `to`, `currency`, `compare`.

```json
{
  "period": { "from": "2026-11-01", "to": "2026-11-30", "days": 30 },
  "currency": "INR",
  "currencies_seen": [{ "currency": "INR", "count": 142 }],
  "mixed_currencies": false,
  "totals": {
    "inflow": 85000.0,
    "outflow": 61250.5,
    "net": 23749.5,
    "savings_rate_pct": 27.94,
    "tx_count": 142,
    "avg_daily_spend": 2041.68
  },
  "previous": {
    "from": "2026-10-02", "to": "2026-10-31",
    "inflow": 85000.0, "outflow": 70100.0, "net": 14900.0,
    "savings_rate_pct": 17.53, "tx_count": 130
  },
  "delta": { "inflow_pct": 0.0, "outflow_pct": -12.62, "net_pct": 59.38 },
  "buffer": { "all_time_net": 182340.25 },
  "projection": {
    "days_elapsed": 12, "days_in_month": 31,
    "daily_run_rate": 2041.68, "projected_outflow": 63292.08
  },
  "review": { "uncategorized_count": 18, "needs_review_count": 6 },
  "last_tx_date": "2026-11-30"
}
```

- `previous` and `delta` are `null` unless `compare=prev`.
- `avg_daily_spend` = outflow / `period.days`. `savings_rate_pct` = net / inflow * 100 (`null` if inflow is 0).
- `delta.*_pct` = (current - previous) / previous * 100 (`null` if previous is 0).
- `buffer.all_time_net` = all-time inflow minus outflow in `currency` (ignores the range).
- `projection` is about today's calendar month, whatever the range: outflow so far / `days_elapsed`
  (today's day number) * `days_in_month`. It is `null` when this month has no outflow yet.
- `review` counts are all-time, in any currency: `uncategorized_count` = rows with no category,
  `needs_review_count` = rows with status `needs_review`.
- `last_tx_date` is the newest `record_date` of the caller, or `null` for an empty account.

Empty account: all totals `0`, `savings_rate_pct: null`, `currencies_seen: []`, `currency` = `"INR"`.

---

## GET /analytics/timeseries

Params: `from`, `to`, `currency`, `granularity=day|week|month` (default `day`).

```json
{
  "granularity": "month",
  "currency": "INR",
  "period": { "from": "2026-09-01", "to": "2026-11-30" },
  "points": [
    { "bucket": "2026-09-01", "inflow": 85000.0, "outflow": 64000.0, "net": 21000.0, "cumulative_net": 21000.0, "count": 51 },
    { "bucket": "2026-10-01", "inflow": 85000.0, "outflow": 0.0, "net": 85000.0, "cumulative_net": 106000.0, "count": 1 },
    { "bucket": "2026-11-01", "inflow": 0.0, "outflow": 0.0, "net": 0.0, "cumulative_net": 106000.0, "count": 0 }
  ]
}
```

- `bucket` is the first day of the bucket: the day itself, the Monday of the week, or the 1st of the month.
  The first and last bucket may start outside the range; only rows inside `from..to` are counted in them.
- Zero filled: every bucket between `from` and `to` is present, ordered by `bucket` ascending.
- `cumulative_net` is the running sum of `net` from the first bucket of the range (not all-time).
- `granularity=day` returns one point per day (feeds the heatmap). Limit: `day` needs a range of at most 366 days (422 otherwise).

---

## GET /analytics/categories

Params: `from`, `to`, `currency`, `compare`, `direction=out|in` (default `out`).

```json
{
  "direction": "out",
  "currency": "INR",
  "period": { "from": "2026-11-01", "to": "2026-11-30" },
  "total": 61250.5,
  "items": [
    { "category_id": 3, "name": "Housing & Rent", "total": 25000.0, "share_pct": 40.81, "count": 1, "previous_total": 25000.0 },
    { "category_id": 1, "name": "Food & Dining", "total": 9400.5, "share_pct": 15.35, "count": 22, "previous_total": 11200.0 },
    { "category_id": null, "name": "Uncategorized", "total": 3100.0, "share_pct": 5.06, "count": 9, "previous_total": null }
  ]
}
```

- Sorted by `total` descending, then `name`, then `category_id` (null last). Only categories with activity in
  the range appear. `category_id: null` is the single "Uncategorized" row (always named `Uncategorized`).
- `share_pct` = total / `total` * 100; the items add up to `total`.
- `previous_total` is `null` unless `compare=prev`; with `compare=prev` it is `0.0` for a category with no
  previous activity.
- Category trend per bucket is not in v1.

---

## GET /analytics/merchants  (P3-N5a, later PR)

Params: `from`, `to`, `currency`, `direction=out|in` (default `out`), `limit` (1-50, default 10).

```json
{
  "direction": "out",
  "currency": "INR",
  "items": [
    { "merchant": "SWIGGY", "sample_raw": "UPI/SWIGGY/4412/Food", "total": 5400.0, "count": 18, "avg": 300.0, "last_date": "2026-11-28" }
  ]
}
```

Sorted by `total` desc, then `merchant`. `merchant` is the normalized vendor name (one swappable function).

## GET /analytics/recurring  (P3-N5a, later PR)

Params: `currency`. Looks back 12 months from today. No `from`/`to`.

```json
{
  "currency": "INR",
  "total_monthly": 1198.0,
  "items": [
    { "merchant": "NETFLIX", "cadence": "monthly", "avg_amount": 649.0, "occurrences": 6, "last_date": "2026-11-05", "next_expected": "2026-12-05", "confidence": 0.92 }
  ]
}
```

Rule: at least 3 occurrences, gaps within +-20 % of the cadence (`weekly` 7, `monthly` ~30, `yearly` ~365 days),
amounts within +-15 % of their average. `total_monthly` converts weekly (x52/12) and yearly (/12) amounts.
Sorted by monthly equivalent desc, then `merchant`.

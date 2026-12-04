#!/usr/bin/env python3
"""Seed realistic multi-month INR demo transactions for screenshots and demos.

SCRATCH DATABASES ONLY: refuses any database whose name is not a scratch name
(starts with cb_, scratch_, demo_ or test_, or contains 'scratch'/'demo') and always refuses 'cashbuffer'.
Idempotent: it deletes the demo user's transactions first, then re-inserts the same deterministic set.

  DATABASE_URL=postgresql://postgres:postgres@localhost:5543/cb_demo python scripts/seed_demo_transactions.py \
      [--user demo_user] [--months 6] [--end 2026-12-02] [--dry-run]
"""

import argparse
import asyncio
import os
import random
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def db_name(url: str) -> str:
    return urlparse(url).path.lstrip("/")


def is_scratch(name: str) -> bool:
    return name != "cashbuffer" and bool(re.match(r"^(cb_|scratch_|demo_|test_)", name) or "scratch" in name or "demo" in name)


def month_start(d: date, back: int) -> date:
    y, m = d.year, d.month - back
    while m < 1:
        y, m = y - 1, m + 12
    return date(y, m, 1)


def build(end: date, months: int, seed: int = 7) -> list[tuple]:
    """Returns (date, amount, is_inflow, vendor_raw, category_name|None). Pure and deterministic."""
    rnd = random.Random(seed)
    rows: list[tuple] = []
    for back in range(months - 1, -1, -1):
        ms = month_start(end, back)
        day = lambda n: ms + timedelta(days=n - 1)  # noqa: E731
        rows += [
            (day(1), 85000, True, "NEFT/ACME TECH PVT LTD/SALARY", "Salary & Income"),
            (day(3), 25000, False, "UPI/LANDLORD RAMESH/RENT", "Housing & Rent"),
            (day(5), 649, False, "NETFLIX.COM MUMBAI", "Entertainment & Leisure"),
            (day(8), 119, False, "SPOTIFY INDIA", "Entertainment & Leisure"),
            (day(10), 1500, False, "POS CULT FIT GYM", "Healthcare & Fitness"),
            (day(12), round(rnd.uniform(1400, 2600), 2), False, "BESCOM ELECTRICITY BILL", "Utilities & Bills"),
            (day(15), 799, False, "AIRTEL POSTPAID 98XXXX", "Utilities & Bills"),
        ]
        if back % 3 == 0:
            rows.append((day(20), round(rnd.uniform(8000, 15000), 2), True, "UPI/FREELANCE CLIENT/INV", "Salary & Income"))
        for _ in range(8):
            rows.append((day(rnd.randint(1, 28)), round(rnd.uniform(300, 2200), 2), False,
                         f"UPI/{rnd.choice(['BIGBASKET', 'DMART', 'ZEPTO', 'BLINKIT'])}/{rnd.randint(1000, 9999)}", "Groceries"))
        for _ in range(12):
            rows.append((day(rnd.randint(1, 28)), round(rnd.uniform(150, 900), 2), False,
                         f"UPI/{rnd.choice(['SWIGGY', 'ZOMATO', 'STARBUCKS'])}/{rnd.randint(1000, 9999)}", "Food & Dining"))
        for _ in range(6):
            rows.append((day(rnd.randint(1, 28)), round(rnd.uniform(90, 650), 2), False,
                         f"UPI/{rnd.choice(['UBER', 'OLA', 'RAPIDO'])}/{rnd.randint(1000, 9999)}", "Transportation & Travel"))
        for _ in range(3):
            rows.append((day(rnd.randint(1, 28)), round(rnd.uniform(500, 6000), 2), False,
                         f"{rnd.choice(['AMAZON PAY', 'FLIPKART', 'MYNTRA'])} {rnd.randint(100, 999)}", "Shopping & Retail"))
        for _ in range(3):  # unknown vendors: left uncategorized on purpose
            rows.append((day(rnd.randint(1, 28)), round(rnd.uniform(100, 3000), 2), False,
                         f"UPI/{rnd.choice(['SURESH K', 'MEENA D', 'ANIL P', 'RAJ T'])}/{rnd.randint(1000, 9999)}", None))
        if back == 1:
            rows.append((day(18), 649, True, "NETFLIX.COM REFUND", None))
    return sorted((r for r in rows if r[0] <= end), key=lambda r: (r[0], r[3]))


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", default="demo_user")
    ap.add_argument("--months", type=int, default=6)
    ap.add_argument("--end", type=date.fromisoformat, default=date.today())
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    url = os.environ.get("DATABASE_URL", "")
    name = db_name(url)
    if not is_scratch(name):
        sys.exit(f"refusing: database '{name}' is not a scratch DB (name must start with cb_/scratch_/demo_/test_)")
    rows = build(a.end, a.months)
    print(f"database={name} user={a.user} rows={len(rows)} range={rows[0][0]}..{rows[-1][0]}")
    if a.dry_run:
        return
    from app.db.native_migrations.runner import MigrationRunner
    from app.infrastructure.persistence.db_pool import close_db_pool, get_db_pool
    from app.infrastructure.persistence.native_repository import NativeRepository
    from app.services.categorization import ensure_default_categories

    migrations = Path(__file__).resolve().parent.parent / "migrations"
    await asyncio.to_thread(MigrationRunner(db_url=url, migrations_dir=str(migrations)).run_migrations)
    repo = NativeRepository(await get_db_pool())
    user = await repo.get_or_create_user(a.user)
    await ensure_default_categories(repo, user.id)
    cats = {c.name: c.id for c in await repo.get_categories(user.id)}
    household = await repo.get_primary_household_id(user.id)
    async with repo.pool.connection() as conn:
        async with conn.transaction():
            await conn.execute("DELETE FROM transactions WHERE user_id = %s", (user.id,))
            for d, amount, inflow, vendor, cat in rows:
                cid = cats.get(cat) if cat else None
                await conn.execute(
                    "INSERT INTO transactions (user_id, household_id, amount, currency, is_inflow, record_date, "
                    "vendor_raw, category_id, status, raw_source) VALUES (%s,%s,%s,'INR',%s,%s,%s,%s,%s,'demo_seed')",
                    (user.id, household, amount, inflow, d, vendor, cid, "categorized" if cid else "parsed"),
                )
    await close_db_pool()
    print(f"seeded {len(rows)} transactions ({sum(1 for r in rows if r[4] is None)} uncategorized)")


if __name__ == "__main__":
    asyncio.run(main())

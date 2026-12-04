#!/usr/bin/env python3
"""Categorization backfill CLI. Dry-run unless --apply. The database must be named explicitly (no env fallback).

  python scripts/categorization_backfill.py --database-url postgresql://u:p@host/dbname --household-id <uuid>
  python scripts/categorization_backfill.py ... --apply --confirm-db dbname
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from psycopg_pool import AsyncConnectionPool  # noqa: E402

from app.infrastructure.persistence.review_repository import ReviewRepository  # noqa: E402
from app.services.categorization_backfill import backfill_categorization, report_markdown  # noqa: E402


def db_name(url: str) -> str:
    return urlparse(url).path.lstrip("/").split("?")[0]


async def run(url: str, household_id: str, apply: bool, user_id: str | None):
    async with AsyncConnectionPool(url, open=False, min_size=1, max_size=2) as pool:
        repo = ReviewRepository(pool)
        if user_id is None:  # household owner is used as the author of created rules / events
            row = await repo._fetch("SELECT user_id FROM household_members WHERE household_id = %s "
                                    "ORDER BY (role = 'owner') DESC LIMIT 1;", (household_id,), one=True)
            if not row:
                raise SystemExit("household has no members")
            user_id = row["user_id"]
        return await backfill_categorization(repo, household_id, user_id, apply=apply)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--database-url", required=True, help="explicit target; the database name must be in the URL")
    ap.add_argument("--household-id", required=True)
    ap.add_argument("--user-id", help="author for created rules/events (default: household owner)")
    ap.add_argument("--apply", action="store_true", help="write changes (default is a dry run)")
    ap.add_argument("--confirm-db", help="required with --apply: must equal the database name in the URL")
    ap.add_argument("--json", action="store_true", help="print JSON instead of markdown")
    a = ap.parse_args(argv)
    name = db_name(a.database_url)
    if not name:
        ap.error("--database-url must name the database explicitly")
    if a.apply and a.confirm_db != name:
        ap.error(f"--apply requires --confirm-db {name}")

    report = asyncio.run(run(a.database_url, a.household_id, a.apply, a.user_id))
    print(json.dumps(report, indent=2, default=str) if a.json else report_markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())

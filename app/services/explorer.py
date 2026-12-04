"""Explorer helpers: total count for GET /transactions and the streaming CSV export (Phase 3)."""

import csv
import io
from collections.abc import AsyncIterator
from typing import Any

from app.infrastructure.persistence.native_repository import NativeRepository

PAGE = 1000
MAX_ROWS = 100_000  # shortcut: hard cap, switch to keyset paging if anyone needs more
HEADER = ["id", "record_date", "vendor", "amount", "currency", "direction", "category", "status"]


async def _user(repo: NativeRepository, idp: str):
    return await repo.get_user_by_idp(idp) or await repo.get_user_by_id(idp)


async def count_user_transactions(repo: NativeRepository, idp: str, status, category_id, start_date, end_date,
                                  search, min_amount, max_amount, uncategorized, direction) -> int:
    user = await _user(repo, idp)
    if not user:
        return 0
    return await repo.count_transactions(user.id, status, category_id, start_date, end_date, search, min_amount,
                                         max_amount, uncategorized, direction)


def safe_cell(v: Any) -> Any:
    """CSV formula injection: a text cell that a spreadsheet could run as a formula gets a leading quote."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


def _line(cells: list[Any]) -> str:
    buf = io.StringIO()
    csv.writer(buf).writerow([safe_cell(c) for c in cells])
    return buf.getvalue()


async def stream_csv(repo: NativeRepository, idp: str, **filters) -> AsyncIterator[str]:
    """Header + rows, newest first, in pages. Never includes email text or links."""
    yield _line(HEADER)
    user = await _user(repo, idp)
    if not user:
        return
    names = {c.id: c.name for c in await repo.get_categories(user.id)}
    offset = 0
    while offset < MAX_ROWS:
        rows = await repo.list_transactions(user_id=user.id, limit=PAGE, offset=offset, **filters)
        for t in rows:
            yield _line([t.id, t.record_date.isoformat(), t.vendor_raw, f"{t.amount:.2f}", t.currency,
                         "in" if t.is_inflow else "out", names.get(t.category_id, ""),
                         t.status.value if hasattr(t.status, "value") else t.status])
        if len(rows) < PAGE:
            return
        offset += PAGE

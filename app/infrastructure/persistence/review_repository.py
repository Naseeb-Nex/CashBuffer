"""Household-scoped queries for the categorization API (categories CRUD, review inbox, tx updates)."""
from uuid import UUID

from app.infrastructure.persistence.categorization_repository import CategorizationRepository

_UNSET = object()
_CAT_COLS = "c.id, c.user_id, c.household_id, c.name, c.kind, c.parent_id, c.sort_order, c.is_archived"
_TX_COLS = ("id, user_id, household_id, amount, currency, is_inflow, record_date, vendor_raw, category_id, status, "
            "vendor_key, category_source, rule_id, review_reason, email_url, raw_source")


class CategoryInUse(Exception):
    pass


class ReviewRepository(CategorizationRepository):
    # ---- categories -------------------------------------------------------
    async def claim_legacy_categories(self, household_id: UUID, user_id: UUID) -> None:
        """Legacy rows without household become the user's household's (skipping name clashes)."""
        async with self.pool.connection() as conn:
            await conn.execute(
                "UPDATE categories c SET household_id = %s WHERE c.user_id = %s AND c.household_id IS NULL "
                "AND NOT EXISTS (SELECT 1 FROM categories d WHERE d.household_id = %s AND lower(d.name) = lower(c.name)) "
                "AND c.id = (SELECT min(e.id) FROM categories e WHERE e.user_id = c.user_id AND e.household_id IS NULL "
                "AND lower(e.name) = lower(c.name));",
                (household_id, user_id, household_id))

    async def list_categories_full(self, household_id: UUID, include_archived: bool = False) -> list[dict]:
        return await self._fetch(
            f"SELECT {_CAT_COLS}, (SELECT count(*) FROM transactions t WHERE t.category_id = c.id "
            f"AND t.household_id = c.household_id)::int AS tx_count FROM categories c "
            f"WHERE c.household_id = %s AND (%s OR NOT c.is_archived) ORDER BY c.sort_order NULLS LAST, c.id;",
            (household_id, include_archived))

    async def get_category(self, household_id: UUID, category_id: int) -> dict | None:
        rows = await self._fetch(
            f"SELECT {_CAT_COLS}, 0 AS tx_count FROM categories c WHERE c.household_id = %s AND c.id = %s;",
            (household_id, category_id))
        return rows[0] if rows else None

    async def name_exists(self, household_id: UUID, name: str, parent_id: int | None = None,
                          exclude_id: int | None = None) -> bool:
        row = await self._fetch(
            "SELECT 1 AS x FROM categories WHERE household_id = %s AND parent_id IS NOT DISTINCT FROM %s "
            "AND lower(name) = lower(%s) AND id IS DISTINCT FROM %s LIMIT 1;",
            (household_id, parent_id, name, exclude_id), one=True)
        return row is not None

    async def has_children(self, household_id: UUID, category_id: int) -> bool:
        row = await self._fetch(
            "SELECT 1 AS x FROM categories WHERE household_id = %s AND parent_id = %s LIMIT 1;",
            (household_id, category_id), one=True)
        return row is not None

    async def create_category(self, household_id: UUID, user_id: UUID, name: str, kind: str = "spend",
                              parent_id: int | None = None) -> dict:
        row = await self._fetch(
            "INSERT INTO categories (user_id, household_id, name, kind, parent_id, sort_order) VALUES "
            "(%s,%s,%s,%s,%s,(SELECT coalesce(max(sort_order), 0) + 1 FROM categories "
            "WHERE household_id = %s AND parent_id IS NOT DISTINCT FROM %s)) "
            "RETURNING id;", (user_id, household_id, name, kind, parent_id, household_id, parent_id), one=True)
        return await self.get_category(household_id, row["id"])

    async def update_category(self, household_id: UUID, category_id: int, name=_UNSET, kind=_UNSET,
                              is_archived=_UNSET, parent_id=_UNSET) -> dict | None:
        sets, params = [], []
        for col, val in (("name", name), ("kind", kind), ("is_archived", is_archived), ("parent_id", parent_id)):
            if val is not _UNSET:
                sets.append(f"{col} = %s")
                params.append(val)
        if sets:
            async with self.pool.connection() as conn:
                async with conn.transaction():
                    await conn.execute(
                        f"UPDATE categories SET {', '.join(sets)} WHERE household_id = %s AND id = %s;",
                        (*params, household_id, category_id))
                    if is_archived is True:
                        await conn.execute(
                            "UPDATE categories SET is_archived = TRUE WHERE household_id = %s AND parent_id = %s;",
                            (household_id, category_id))
        return await self.get_category(household_id, category_id)

    async def delete_category(self, household_id: UUID, category_id: int, reassign_to: int | None) -> int | None:
        """Returns number of transactions reassigned, or None if the category is not in the household."""
        async with self.pool.connection() as conn:
            async with conn.transaction():
                cur = await conn.execute("SELECT 1 FROM categories WHERE household_id = %s AND id = %s FOR UPDATE;",
                                         (household_id, category_id))
                if not await cur.fetchone():
                    return None
                cur = await conn.execute("SELECT count(*) FROM categories WHERE household_id = %s AND parent_id = %s;",
                                         (household_id, category_id))
                (n_children,) = await cur.fetchone()
                if n_children:
                    raise ValueError("Category has subcategories; delete or reassign them first")
                cur = await conn.execute("SELECT (SELECT count(*) FROM transactions WHERE household_id = %s AND "
                                         "category_id = %s), (SELECT count(*) FROM vendor_rules WHERE household_id = %s "
                                         "AND default_category_id = %s);", (household_id, category_id, household_id, category_id))
                n_tx, n_rules = await cur.fetchone()
                moved = 0
                if n_tx or n_rules:
                    if reassign_to is None or reassign_to == category_id:
                        raise CategoryInUse()
                    cur = await conn.execute("SELECT 1 FROM categories WHERE household_id = %s AND id = %s;",
                                             (household_id, reassign_to))
                    if not await cur.fetchone():
                        raise ValueError("reassign_to is not a category of this household")
                    cur = await conn.execute("UPDATE transactions SET category_id = %s WHERE household_id = %s "
                                             "AND category_id = %s;", (reassign_to, household_id, category_id))
                    moved = cur.rowcount
                    await conn.execute("UPDATE vendor_rules SET default_category_id = %s WHERE household_id = %s "
                                       "AND default_category_id = %s;", (reassign_to, household_id, category_id))
                await conn.execute("DELETE FROM categories WHERE household_id = %s AND id = %s;",
                                   (household_id, category_id))
                return moved

    # ---- transactions -----------------------------------------------------
    async def get_tx(self, household_id: UUID, tx_id: int) -> dict | None:
        rows = await self._fetch(f"SELECT {_TX_COLS} FROM transactions WHERE household_id = %s AND id = %s;",
                                 (household_id, tx_id))
        return rows[0] if rows else None

    async def list_pending(self, household_id: UUID, is_inflow: bool) -> list[dict]:
        return await self._fetch(f"SELECT {_TX_COLS} FROM transactions WHERE household_id = %s AND status = 'needs_review' "
                                 f"AND is_inflow = %s ORDER BY id;", (household_id, is_inflow))

    async def set_tx(self, household_id: UUID, tx_id: int, category_id=_UNSET, status=_UNSET, source=_UNSET,
                     rule_id=_UNSET, vendor_key=_UNSET, review_reason=_UNSET) -> None:
        sets, params = [], []
        for col, val in (("category_id", category_id), ("status", status), ("category_source", source),
                         ("rule_id", rule_id), ("vendor_key", vendor_key), ("review_reason", review_reason)):
            if val is not _UNSET:
                sets.append(f"{col} = %s")
                params.append(val)
        if sets:
            async with self.pool.connection() as conn:
                await conn.execute(f"UPDATE transactions SET {', '.join(sets)} WHERE household_id = %s AND id = %s;",
                                   (*params, household_id, tx_id))

    async def list_all_tx(self, household_id: UUID) -> list[dict]:
        return await self._fetch(f"SELECT {_TX_COLS} FROM transactions WHERE household_id = %s ORDER BY id;", (household_id,))

    async def list_auto_recent(self, household_id: UUID, limit: int) -> list[dict]:
        return await self._fetch(
            f"SELECT {_TX_COLS}, (SELECT name FROM categories WHERE id = transactions.category_id) AS category_name "
            f"FROM transactions WHERE household_id = %s AND category_source = 'rule' "
            f"ORDER BY created_at DESC, id DESC LIMIT %s;", (household_id, limit))

    # ---- review inbox -----------------------------------------------------
    async def review_inbox(self, household_id: UUID, user_id: UUID, kind: str | None, reason: str | None,
                           limit: int, offset: int) -> tuple[list[dict], int]:
        rows = await self._fetch(
            """
            WITH items AS (
              SELECT 'tx'::text AS kind, t.id, t.record_date::timestamptz AS ts, t.record_date::text AS d,
                     t.vendor_raw, t.vendor_key, t.amount::float8 AS amount, t.currency::text AS currency,
                     t.is_inflow, COALESCE(t.review_reason, CASE WHEN lower(trim(t.vendor_raw)) IN ('', 'unknown',
                     'unknown vendor') THEN 'no_vendor' ELSE 'new_vendor' END) AS reason, t.email_url,
                     t.raw_source::text AS source
              FROM transactions t WHERE t.household_id = %s AND t.status = 'needs_review'
              UNION ALL
              SELECT 'email', q.id, q.created_at,
                     to_char(q.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
                     NULL::text, NULL::text, NULL::float8, NULL::text, NULL::boolean, 'unparsed_email',
                     q.email_url, NULL::text
              FROM quarantined_emails q
              WHERE (q.household_id = %s OR (q.household_id IS NULL AND q.user_id = %s)) AND NOT q.resolved
            )
            SELECT *, count(*) OVER ()::int AS total FROM items
            WHERE (%s::text IS NULL OR kind = %s) AND (%s::text IS NULL OR reason = %s)
            ORDER BY ts DESC, id DESC LIMIT %s OFFSET %s;
            """, (household_id, household_id, user_id, kind, kind, reason, reason, limit, offset))
        if rows:
            return rows, rows[0]["total"]
        if offset > 0:  # page past the end: still report the real total
            _, total = await self.review_inbox(household_id, user_id, kind, reason, 1, 0)
            return [], total
        return [], 0

    async def resolve_email(self, household_id: UUID, user_id: UUID, email_id: int) -> bool:
        async with self.pool.connection() as conn:
            cur = await conn.execute(
                "UPDATE quarantined_emails SET resolved = TRUE, resolved_at = CURRENT_TIMESTAMP WHERE id = %s "
                "AND (household_id = %s OR (household_id IS NULL AND user_id = %s));", (email_id, household_id, user_id))
            return cur.rowcount > 0

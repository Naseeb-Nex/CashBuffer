"""Household-scoped repository for Phase 2 categorization (rules, category kinds, audit events)."""
from typing import Any
from uuid import UUID

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

_RULE_COLS = ("id, user_id, household_id, vendor_key, is_inflow, default_category_id, source, hit_count, "
              "last_hit_at, created_from_tx_id, created_at")
_EVENT_COLS = ("id, household_id, user_id, tx_id, prev_category_id, prev_status, prev_source, new_category_id, "
               "rule_id, kind, batch_id, created_at")


class CategorizationRepository:
    def __init__(self, pool: AsyncConnectionPool):
        self.pool = pool

    async def _fetch(self, sql: str, params: tuple, one: bool = False) -> Any:
        async with self.pool.connection() as conn:
            async with conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(sql, params)
                if one:
                    return await cur.fetchone()
                return await cur.fetchall()

    async def list_categories(self, household_id: UUID, include_archived: bool = False) -> list[dict]:
        return await self._fetch(
            "SELECT id, household_id, name, kind, sort_order, is_archived FROM categories "
            "WHERE household_id = %s AND (%s OR NOT is_archived) ORDER BY sort_order NULLS LAST, id;",
            (household_id, include_archived),
        )

    async def get_category_kind(self, household_id: UUID, category_id: int) -> str | None:
        row = await self._fetch("SELECT kind FROM categories WHERE household_id = %s AND id = %s;",
                                (household_id, category_id), one=True)
        return row["kind"] if row else None

    async def get_rule(self, household_id: UUID, vendor_key: str, is_inflow: bool) -> dict | None:
        return await self._fetch(
            f"SELECT {_RULE_COLS} FROM vendor_rules WHERE household_id = %s AND vendor_key = %s AND is_inflow = %s;",
            (household_id, vendor_key, is_inflow), one=True)

    async def upsert_rule(self, household_id: UUID, user_id: UUID, vendor_key: str, is_inflow: bool,
                          category_id: int, source: str, created_from_tx_id: int | None = None) -> dict:
        """Manual always wins; a learned/seed rule never overwrites an existing manual rule."""
        row = await self._fetch(
            f"INSERT INTO vendor_rules (user_id, household_id, vendor_key, is_inflow, default_category_id, source, "
            f"created_from_tx_id) VALUES (%s, %s, %s, %s, %s, %s, %s) "
            f"ON CONFLICT (household_id, vendor_key, is_inflow) WHERE vendor_key IS NOT NULL DO UPDATE SET "
            f"default_category_id = EXCLUDED.default_category_id, source = EXCLUDED.source, "
            f"created_from_tx_id = EXCLUDED.created_from_tx_id "
            f"WHERE vendor_rules.source IS DISTINCT FROM 'manual' OR EXCLUDED.source = 'manual' "
            f"RETURNING {_RULE_COLS};",
            (user_id, household_id, vendor_key, is_inflow, category_id, source, created_from_tx_id), one=True)
        return row or await self.get_rule(household_id, vendor_key, is_inflow)

    async def list_rules(self, household_id: UUID, source: str | None = None, q: str | None = None,
                         limit: int = 100, offset: int = 0) -> list[dict]:
        return await self._fetch(
            f"SELECT {_RULE_COLS} FROM vendor_rules WHERE household_id = %s AND vendor_key IS NOT NULL "
            f"AND (%s::text IS NULL OR source = %s) AND (%s::text IS NULL OR vendor_key ILIKE '%%' || %s || '%%') "
            f"ORDER BY id LIMIT %s OFFSET %s;",
            (household_id, source, source, q, q, limit, offset))

    async def update_rule_category(self, household_id: UUID, rule_id: int, category_id: int) -> dict | None:
        return await self._fetch(
            f"UPDATE vendor_rules SET default_category_id = %s, source = 'manual' "
            f"WHERE household_id = %s AND id = %s RETURNING {_RULE_COLS};",
            (category_id, household_id, rule_id), one=True)

    async def delete_rule(self, household_id: UUID, rule_id: int) -> bool:
        async with self.pool.connection() as conn:
            cur = await conn.execute("DELETE FROM vendor_rules WHERE household_id = %s AND id = %s;",
                                     (household_id, rule_id))
            return cur.rowcount > 0

    async def increment_hit(self, household_id: UUID, rule_id: int) -> None:
        async with self.pool.connection() as conn:
            await conn.execute(
                "UPDATE vendor_rules SET hit_count = hit_count + 1, last_hit_at = CURRENT_TIMESTAMP "
                "WHERE household_id = %s AND id = %s;", (household_id, rule_id))

    async def add_event(self, household_id: UUID, user_id: UUID | None, tx_id: int | None, kind: str,
                        batch_id: UUID | None = None, prev_category_id: int | None = None,
                        prev_status: str | None = None, prev_source: str | None = None,
                        new_category_id: int | None = None, rule_id: int | None = None) -> int:
        row = await self._fetch(
            "INSERT INTO categorization_events (household_id, user_id, tx_id, prev_category_id, prev_status, "
            "prev_source, new_category_id, rule_id, kind, batch_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
            "RETURNING id;",
            (household_id, user_id, tx_id, prev_category_id, prev_status, prev_source, new_category_id, rule_id,
             kind, batch_id), one=True)
        return row["id"]

    async def has_auto_event(self, household_id: UUID, tx_id: int) -> bool:
        row = await self._fetch("SELECT 1 AS x FROM categorization_events WHERE household_id = %s AND tx_id = %s "
                                "AND kind = 'auto' LIMIT 1;", (household_id, tx_id), one=True)
        return row is not None

    async def list_events_by_batch(self, household_id: UUID, batch_id: UUID) -> list[dict]:
        return await self._fetch(
            f"SELECT {_EVENT_COLS} FROM categorization_events WHERE household_id = %s AND batch_id = %s ORDER BY id;",
            (household_id, batch_id))

-- Migration: 011_categorization_schema
-- Description: Phase 2 auto-categorization schema (category kind, exact vendor_key rules, transaction provenance). Additive and idempotent.

-- categories: kind + ordering + archive flag
ALTER TABLE categories ADD COLUMN IF NOT EXISTS kind TEXT NOT NULL DEFAULT 'spend'
    CHECK (kind IN ('spend', 'income', 'transfer', 'invest'));
ALTER TABLE categories ADD COLUMN IF NOT EXISTS sort_order INTEGER;
ALTER TABLE categories ADD COLUMN IF NOT EXISTS is_archived BOOLEAN NOT NULL DEFAULT FALSE;

-- Existing duplicate names inside one household would block the unique index: rename later duplicates deterministically.
UPDATE categories c
SET name = left(c.name, 230) || ' (' || c.id || ')'
WHERE c.household_id IS NOT NULL
  AND c.id <> (
      SELECT min(d.id) FROM categories d
      WHERE d.household_id = c.household_id AND lower(d.name) = lower(c.name)
  );

CREATE UNIQUE INDEX IF NOT EXISTS uq_categories_household_lower_name
    ON categories (household_id, lower(name))
    WHERE household_id IS NOT NULL;

-- vendor_rules: reuse the table; legacy regex rows stay (ignored by the new exact matcher)
ALTER TABLE vendor_rules ALTER COLUMN vendor_regex DROP NOT NULL;
ALTER TABLE vendor_rules ADD COLUMN IF NOT EXISTS vendor_key TEXT;
ALTER TABLE vendor_rules ADD COLUMN IF NOT EXISTS is_inflow BOOLEAN;
ALTER TABLE vendor_rules ADD COLUMN IF NOT EXISTS source TEXT
    CHECK (source IN ('manual', 'learned', 'seed'));
ALTER TABLE vendor_rules ADD COLUMN IF NOT EXISTS hit_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE vendor_rules ADD COLUMN IF NOT EXISTS last_hit_at TIMESTAMPTZ;
ALTER TABLE vendor_rules ADD COLUMN IF NOT EXISTS created_from_tx_id INTEGER
    REFERENCES transactions (id) ON DELETE SET NULL;

CREATE UNIQUE INDEX IF NOT EXISTS uq_vendor_rules_household_key_direction
    ON vendor_rules (household_id, vendor_key, is_inflow)
    WHERE vendor_key IS NOT NULL;

-- transactions: provenance of the category
ALTER TABLE transactions ADD COLUMN IF NOT EXISTS vendor_key TEXT;
ALTER TABLE transactions ADD COLUMN IF NOT EXISTS category_source TEXT
    CHECK (category_source IN ('rule', 'manual'));
ALTER TABLE transactions ADD COLUMN IF NOT EXISTS rule_id INTEGER
    REFERENCES vendor_rules (id) ON DELETE SET NULL;
ALTER TABLE transactions ADD COLUMN IF NOT EXISTS review_reason TEXT;

CREATE INDEX IF NOT EXISTS idx_transactions_household_vendor_key
    ON transactions (household_id, vendor_key) WHERE household_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_transactions_household_status
    ON transactions (household_id, status) WHERE household_id IS NOT NULL;

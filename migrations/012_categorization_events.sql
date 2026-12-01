-- Migration: 012_categorization_events
-- Description: Audit + undo log for categorization changes. No seed rows (the category list is not yet owner-approved).

CREATE TABLE IF NOT EXISTS categorization_events (
    id BIGSERIAL PRIMARY KEY,
    household_id UUID NOT NULL REFERENCES households (id) ON DELETE CASCADE,
    user_id UUID REFERENCES users (id) ON DELETE SET NULL,
    tx_id INTEGER REFERENCES transactions (id) ON DELETE SET NULL,
    prev_category_id INTEGER REFERENCES categories (id) ON DELETE SET NULL,
    prev_status VARCHAR(50),
    prev_source TEXT,
    new_category_id INTEGER REFERENCES categories (id) ON DELETE SET NULL,
    rule_id INTEGER REFERENCES vendor_rules (id) ON DELETE SET NULL,
    kind TEXT NOT NULL CHECK (kind IN ('auto', 'manual', 'bulk_apply', 'undo')),
    batch_id UUID,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_categorization_events_household_batch
    ON categorization_events (household_id, batch_id);
CREATE INDEX IF NOT EXISTS idx_categorization_events_household_tx
    ON categorization_events (household_id, tx_id);

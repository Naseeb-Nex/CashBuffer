-- Migration: 017_ingress_allowed_senders
-- Description: Per-household Gmail sender allowlist with attached parser key.

CREATE TABLE IF NOT EXISTS ingress_allowed_senders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE,
    sender_address TEXT NOT NULL CHECK (sender_address = LOWER(sender_address)),
    parser_key TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_ingress_allowed_senders_household_sender UNIQUE (household_id, sender_address)
);

CREATE INDEX IF NOT EXISTS idx_ingress_allowed_senders_household ON ingress_allowed_senders(household_id);

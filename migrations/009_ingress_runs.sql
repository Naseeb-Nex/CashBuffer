-- Migration: 009_ingress_runs
-- Description: Run history and logs for Gmail email checks.

CREATE TABLE IF NOT EXISTS ingress_runs (
    id UUID PRIMARY KEY,
    household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE,
    trigger TEXT NOT NULL CHECK (trigger IN ('scheduled', 'manual')),
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    status TEXT NOT NULL CHECK (status IN ('success', 'partial', 'failed')),
    emails_checked INT NOT NULL DEFAULT 0,
    transactions_added INT NOT NULL DEFAULT 0,
    unparsed_count INT NOT NULL DEFAULT 0,
    error_kind TEXT,
    error_message VARCHAR(200)
);

CREATE INDEX IF NOT EXISTS idx_ingress_runs_household_started ON ingress_runs(household_id, started_at DESC);

ALTER TABLE ingress_configs ADD COLUMN IF NOT EXISTS manual_requested_at TIMESTAMPTZ NULL;


ALTER TABLE ingress_configs ADD COLUMN IF NOT EXISTS manual_requested_at TIMESTAMPTZ NULL;

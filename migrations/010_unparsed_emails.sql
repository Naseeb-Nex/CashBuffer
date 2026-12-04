-- Migration: 010_unparsed_emails
-- Description: Add sender and received_at to quarantined_emails.

ALTER TABLE quarantined_emails ADD COLUMN IF NOT EXISTS sender TEXT;
ALTER TABLE quarantined_emails ADD COLUMN IF NOT EXISTS received_at TIMESTAMPTZ;

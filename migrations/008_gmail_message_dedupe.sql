-- Migration: 008_gmail_message_dedupe
-- Description: Add unique indexes on transactions and quarantined_emails, backfill_window_days on ingress_configs, and make body columns nullable.

-- 1. Deduplicate existing transactions with raw_email_id safely
DELETE FROM transactions a USING transactions b
WHERE a.ctid < b.ctid
  AND a.household_id = b.household_id
  AND a.raw_email_id IS NOT NULL
  AND a.raw_email_id = b.raw_email_id;

-- 2. Unique index on transactions for household and raw_email_id
CREATE UNIQUE INDEX IF NOT EXISTS uq_transactions_household_raw_email_id
    ON transactions (household_id, raw_email_id)
    WHERE raw_email_id IS NOT NULL;

-- 3. Deduplicate existing quarantined_emails with raw_email_id safely
DELETE FROM quarantined_emails a USING quarantined_emails b
WHERE a.ctid < b.ctid
  AND a.household_id = b.household_id
  AND a.raw_email_id IS NOT NULL
  AND a.raw_email_id = b.raw_email_id;

-- 4. Unique index on quarantined_emails for household and raw_email_id
CREATE UNIQUE INDEX IF NOT EXISTS uq_quarantined_emails_household_raw_email_id
    ON quarantined_emails (household_id, raw_email_id)
    WHERE raw_email_id IS NOT NULL;

-- 5. Add backfill_window_days configuration to ingress_configs
ALTER TABLE ingress_configs
    ADD COLUMN IF NOT EXISTS backfill_window_days INT DEFAULT 30 NOT NULL;

-- 6. Make email body and raw payload columns nullable to prevent body storage
ALTER TABLE ingress_payloads
    ALTER COLUMN raw_payload DROP NOT NULL;

ALTER TABLE quarantined_emails
    ALTER COLUMN email_text DROP NOT NULL;

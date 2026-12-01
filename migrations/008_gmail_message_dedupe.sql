-- Migration: 008_gmail_message_dedupe
-- Description: Add unique indexes on transactions and quarantined_emails, backfill_window_days on ingress_configs, and make body columns nullable.

DO $$
DECLARE
    conflicting_count INT;
BEGIN
    -- 1. Check for conflicting duplicate transactions on (household_id, raw_email_id)
    -- Conflicting means duplicates that do not have matching amount, vendor_raw, record_date, and is_inflow
    SELECT COUNT(*) INTO conflicting_count
    FROM (
        SELECT t1.household_id, t1.raw_email_id
        FROM transactions t1
        JOIN transactions t2 ON t1.household_id = t2.household_id AND t1.raw_email_id = t2.raw_email_id AND t1.id <> t2.id
        WHERE t1.raw_email_id IS NOT NULL
          AND (
               t1.amount <> t2.amount
            OR t1.vendor_raw IS DISTINCT FROM t2.vendor_raw
            OR t1.record_date <> t2.record_date
            OR t1.is_inflow <> t2.is_inflow
          )
        GROUP BY t1.household_id, t1.raw_email_id
    ) sub;

    IF conflicting_count > 0 THEN
        RAISE EXCEPTION 'Migration 008 aborted: found % conflicting transaction duplicate group(s) with differing financial attributes.', conflicting_count;
    END IF;

    -- Safely delete duplicate transactions keeping the earliest by created_at, tie-break by id
    DELETE FROM transactions a USING transactions b
    WHERE a.household_id = b.household_id
      AND a.raw_email_id IS NOT NULL
      AND a.raw_email_id = b.raw_email_id
      AND (
           a.created_at > b.created_at
        OR (a.created_at = b.created_at AND a.id > b.id)
      );
END $$;

-- 2. Unique index on transactions for household and raw_email_id
CREATE UNIQUE INDEX IF NOT EXISTS uq_transactions_household_raw_email_id
    ON transactions (household_id, raw_email_id)
    WHERE raw_email_id IS NOT NULL;

-- 3. Safely delete duplicate quarantined_emails keeping the earliest by created_at, tie-break by id
DELETE FROM quarantined_emails a USING quarantined_emails b
WHERE a.household_id = b.household_id
  AND a.raw_email_id IS NOT NULL
  AND a.raw_email_id = b.raw_email_id
  AND (
       a.created_at > b.created_at
    OR (a.created_at = b.created_at AND a.id > b.id)
  );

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

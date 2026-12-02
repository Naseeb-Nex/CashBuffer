-- Migration: 015_local_auth_users
-- Description: Add local authentication columns and case-insensitive email uniqueness for local users.

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS password_hash TEXT NULL,
    ADD COLUMN IF NOT EXISTS auth_provider TEXT NOT NULL DEFAULT 'kinde',
    ADD COLUMN IF NOT EXISTS failed_login_count INT NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS locked_until TIMESTAMPTZ NULL,
    ADD COLUMN IF NOT EXISTS display_name TEXT NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_users_auth_provider'
    ) THEN
        ALTER TABLE users
            ADD CONSTRAINT chk_users_auth_provider CHECK (auth_provider IN ('kinde', 'local'));
    END IF;
END $$;

CREATE UNIQUE INDEX IF NOT EXISTS uq_users_local_lower_email
    ON users (lower(email))
    WHERE auth_provider = 'local' AND email IS NOT NULL;

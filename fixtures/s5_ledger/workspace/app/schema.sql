CREATE TABLE IF NOT EXISTS tenants (
    id                text PRIMARY KEY,
    timezone          text NOT NULL DEFAULT 'UTC',
    daily_limit_cents bigint NOT NULL DEFAULT 100000000
);
CREATE TABLE IF NOT EXISTS accounts (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id     text NOT NULL,
    name          text NOT NULL,
    currency      text NOT NULL,
    balance_cents bigint NOT NULL
);
CREATE TABLE IF NOT EXISTS transfers (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id    text NOT NULL,
    from_account uuid NOT NULL REFERENCES accounts (id),
    to_account   uuid NOT NULL REFERENCES accounts (id),
    amount_cents bigint NOT NULL CHECK (amount_cents > 0),
    currency     text NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS transfers_from_idx ON transfers (from_account, created_at);
CREATE INDEX IF NOT EXISTS transfers_to_idx ON transfers (to_account, created_at);

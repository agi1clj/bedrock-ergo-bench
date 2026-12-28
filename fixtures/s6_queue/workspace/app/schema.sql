CREATE TABLE IF NOT EXISTS jobs (
    id           bigserial PRIMARY KEY,
    payload      jsonb NOT NULL,
    priority     integer NOT NULL DEFAULT 0,
    status       text NOT NULL DEFAULT 'ready',
    attempts     integer NOT NULL DEFAULT 0,
    enqueued_at  timestamptz NOT NULL,
    available_at timestamptz NOT NULL,
    claimed_by   text,
    claimed_at   timestamptz,
    completed_at timestamptz,
    last_error   text
);
CREATE INDEX IF NOT EXISTS jobs_claim_idx ON jobs (status, available_at);

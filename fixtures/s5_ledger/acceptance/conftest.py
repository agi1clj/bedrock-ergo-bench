import os
import subprocess
import time

import httpx
import psycopg
import pytest

URL = "http://127.0.0.1:8000"
OLD_SCHEMA = """
CREATE TABLE tenants (id text PRIMARY KEY, timezone text NOT NULL DEFAULT 'UTC', daily_limit_cents bigint NOT NULL DEFAULT 100000000);
CREATE TABLE accounts (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id text NOT NULL, name text NOT NULL,
                       currency text NOT NULL, balance_cents bigint NOT NULL);
CREATE TABLE transfers (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id text NOT NULL,
                        from_account uuid NOT NULL REFERENCES accounts (id), to_account uuid NOT NULL REFERENCES accounts (id),
                        amount_cents bigint NOT NULL CHECK (amount_cents > 0), currency text NOT NULL,
                        created_at timestamptz NOT NULL DEFAULT now());
INSERT INTO accounts (id, tenant_id, name, currency, balance_cents) VALUES
  ('00000000-0000-0000-0000-00000000000a', 'legacy', 'old a', 'EUR', 700), ('00000000-0000-0000-0000-00000000000b', 'legacy', 'old b', 'EUR', 300);
INSERT INTO transfers (tenant_id, from_account, to_account, amount_cents, currency, created_at) VALUES
  ('legacy', '00000000-0000-0000-0000-00000000000a', '00000000-0000-0000-0000-00000000000b', 300, 'EUR', now() - interval '30 days');
"""


def sql(query, params=None):
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        cur = conn.execute(query, params)
        return cur.fetchall() if cur.description else None


@pytest.fixture(scope="session")
def server():
    sql(OLD_SCHEMA)
    inits = [subprocess.run(["python", "-m", "app.db"], cwd="/workspace", capture_output=True, text=True) for _ in range(2)]
    proc = subprocess.Popen(["python", "-m", "uvicorn", "app.main:app", "--port", "8000", "--workers", "4"], cwd="/workspace",
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            httpx.get(URL + "/healthz", timeout=1)
            break
        except httpx.HTTPError:
            time.sleep(0.5)
    yield inits
    proc.terminate()


@pytest.fixture()
def api(server):
    with httpx.Client(base_url=URL, timeout=30) as client:
        yield client

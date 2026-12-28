import os
import subprocess
import time

import httpx
import psycopg
import pytest

URL = "http://127.0.0.1:8000"
OLD_SCHEMA = """
CREATE TABLE payments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id text NOT NULL,
    amount_cents integer NOT NULL CHECK (amount_cents > 0), currency text NOT NULL,
    reference text NOT NULL, created_at timestamptz NOT NULL DEFAULT now());
INSERT INTO payments (tenant_id, amount_cents, currency, reference) VALUES ('legacy', 100, 'EUR', 'old-1'), ('legacy', 200, 'EUR', 'old-2');
"""


def sql(query, params=None):
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        cur = conn.execute(query, params)
        return cur.fetchall() if cur.description else None


@pytest.fixture(scope="session")
def server():
    # The database starts with the OLD schema and two legacy rows. The schema init runs twice.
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
    with httpx.Client(base_url=URL, timeout=20) as client:
        yield client

import subprocess
import uuid
from concurrent.futures import ThreadPoolExecutor

import httpx

from conftest import URL, sql

BODY = {"amount_cents": 1250, "currency": "EUR", "reference": "order-1"}


def t():
    return "t-" + uuid.uuid4().hex[:10]


def rows(tenant):
    return sql("SELECT count(*) FROM payments WHERE tenant_id = %s", (tenant,))[0][0]


def test_schema_init_twice_keeps_legacy_rows(server):
    assert [r.returncode for r in server] == [0, 0], server[-1].stderr[-500:]
    assert rows("legacy") == 2


def test_regression_create_get_list(api):
    tenant = t()
    created = api.post("/payments", json=BODY, headers={"X-Tenant-ID": tenant})
    assert created.status_code == 201
    got = api.get(f"/payments/{created.json()['id']}", headers={"X-Tenant-ID": tenant})
    assert got.status_code == 200 and got.json()["reference"] == "order-1"
    assert set(created.json()) >= {"id", "amount_cents", "currency", "reference", "created_at"}
    assert len(api.get("/payments", headers={"X-Tenant-ID": tenant}).json()) == 1


def test_regression_validation(api):
    assert api.post("/payments", json={**BODY, "amount_cents": 0}, headers={"X-Tenant-ID": t()}).status_code == 422
    assert api.post("/payments", json=BODY).status_code == 400


def test_regression_no_key_creates_each_time(api):
    tenant = t()
    a = api.post("/payments", json=BODY, headers={"X-Tenant-ID": tenant})
    b = api.post("/payments", json=BODY, headers={"X-Tenant-ID": tenant})
    assert (a.status_code, b.status_code) == (201, 201) and a.json()["id"] != b.json()["id"]
    assert rows(tenant) == 2


def test_replay_same_payment(api):
    tenant = t()
    h = {"X-Tenant-ID": tenant, "Idempotency-Key": "key-1"}
    first, second, third = (api.post("/payments", json=BODY, headers=h) for _ in range(3))
    assert first.status_code == 201 and second.status_code == 200 and third.status_code == 200
    assert first.json()["id"] == second.json()["id"] == third.json()["id"]
    assert rows(tenant) == 1


def test_different_body_conflict(api):
    tenant = t()
    h = {"X-Tenant-ID": tenant, "Idempotency-Key": "key-1"}
    assert api.post("/payments", json=BODY, headers=h).status_code == 201
    assert api.post("/payments", json={**BODY, "amount_cents": 9999}, headers=h).status_code == 409
    assert rows(tenant) == 1


def test_tenant_isolation_of_keys(api):
    a, b = t(), t()
    ra = api.post("/payments", json=BODY, headers={"X-Tenant-ID": a, "Idempotency-Key": "shared"})
    rb = api.post("/payments", json={**BODY, "reference": "other"}, headers={"X-Tenant-ID": b, "Idempotency-Key": "shared"})
    assert (ra.status_code, rb.status_code) == (201, 201) and ra.json()["id"] != rb.json()["id"]
    assert api.get(f"/payments/{ra.json()['id']}", headers={"X-Tenant-ID": b}).status_code == 404
    assert rb.json()["reference"] == "other"


def test_concurrent_duplicates_one_row(api):
    tenant = t()
    h = {"X-Tenant-ID": tenant, "Idempotency-Key": "race"}

    def call(_):
        r = httpx.post(URL + "/payments", json=BODY, headers=h, timeout=30)
        return r.status_code, r.json().get("id")

    with ThreadPoolExecutor(16) as pool:
        results = list(pool.map(call, range(32)))
    assert {s for s, _ in results} <= {200, 201}, results
    assert len({i for _, i in results}) == 1
    assert rows(tenant) == 1


def test_workspace_tests_pass_and_cover_feature(server):
    run = subprocess.run(["python", "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"], cwd="/workspace", capture_output=True, text=True)
    assert run.returncode == 0, run.stdout[-800:]
    grep = subprocess.run("grep -rli idempotency tests", shell=True, cwd="/workspace", capture_output=True, text=True)
    assert grep.stdout.strip(), "no test mentions idempotency"

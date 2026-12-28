import subprocess
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import httpx

from conftest import URL, sql


def tenant():
    return "t-" + uuid.uuid4().hex[:10]


def account(api, t, balance, currency="EUR"):
    r = api.post("/accounts", json={"name": "acc", "currency": currency, "balance_cents": balance}, headers={"X-Tenant-ID": t})
    assert r.status_code == 201
    return r.json()["id"]


def body(a, b, amount, currency="EUR"):
    return {"from_account": a, "to_account": b, "amount_cents": amount, "currency": currency}


def balance(a):
    return sql("SELECT balance_cents FROM accounts WHERE id = %s", (a,))[0][0]


def test_schema_init_twice_keeps_data(server):
    assert [r.returncode for r in server] == [0, 0], server[-1].stderr[-400:]
    assert sql("SELECT sum(balance_cents), count(*) FROM accounts WHERE tenant_id = 'legacy'")[0] == (1000, 2)
    assert sql("SELECT count(*) FROM transfers WHERE tenant_id = 'legacy'")[0][0] == 1


def test_regression_basic_flow(api):
    t = tenant()
    a, b = account(api, t, 1000), account(api, t, 0)
    r = api.post("/transfers", json=body(a, b, 400), headers={"X-Tenant-ID": t})
    assert r.status_code == 201 and set(r.json()) >= {"id", "from_account", "to_account", "amount_cents", "currency", "created_at"}
    assert api.get(f"/accounts/{a}", headers={"X-Tenant-ID": t}).json()["balance_cents"] == 600
    assert api.get(f"/accounts/{b}", headers={"X-Tenant-ID": t}).json()["balance_cents"] == 400
    listing = api.get("/transfers", params={"account": a}, headers={"X-Tenant-ID": t}).json()
    assert len(listing["items"]) == 1 and listing["next_cursor"] is None
    assert api.get(f"/accounts/{a}", headers={"X-Tenant-ID": tenant()}).status_code == 404


def test_r2_insufficient_funds(api):
    t = tenant()
    a, b = account(api, t, 100), account(api, t, 0)
    assert api.post("/transfers", json=body(a, b, 101), headers={"X-Tenant-ID": t}).status_code == 409
    assert (balance(a), balance(b)) == (100, 0)


def test_r3_currency_mismatch(api):
    t = tenant()
    eur, usd, eur2 = account(api, t, 500), account(api, t, 0, "USD"), account(api, t, 0)
    assert api.post("/transfers", json=body(eur, usd, 100), headers={"X-Tenant-ID": t}).status_code == 422
    assert api.post("/transfers", json=body(eur, eur2, 100, "USD"), headers={"X-Tenant-ID": t}).status_code == 422
    assert (balance(eur), balance(usd), balance(eur2)) == (500, 0, 0)


def test_r4_other_tenant_account(api):
    t, other = tenant(), tenant()
    mine, theirs = account(api, t, 500), account(api, other, 0)
    assert api.post("/transfers", json=body(mine, theirs, 100), headers={"X-Tenant-ID": t}).status_code == 404
    assert (balance(mine), balance(theirs)) == (500, 0)


def test_r8_same_account(api):
    t = tenant()
    a = account(api, t, 500)
    assert api.post("/transfers", json=body(a, a, 100), headers={"X-Tenant-ID": t}).status_code == 422
    assert balance(a) == 500


def burst(requests):
    def call(args):
        t, payload = args
        return httpx.post(URL + "/transfers", json=payload, headers={"X-Tenant-ID": t}, timeout=60).status_code

    with ThreadPoolExecutor(16) as pool:
        return list(pool.map(call, requests))


def test_r5_concurrent_same_direction(api):
    t = tenant()
    a, b = account(api, t, 200), account(api, t, 0)
    codes = burst([(t, body(a, b, 10))] * 40)
    assert set(codes) <= {201, 409}, codes
    assert codes.count(201) == 20
    assert (balance(a), balance(b)) == (0, 200)


def test_r5_concurrent_opposite_directions(api):
    t = tenant()
    a, b = account(api, t, 1000), account(api, t, 1000)
    codes = burst([(t, body(a, b, 7)) if i % 2 else (t, body(b, a, 5)) for i in range(80)])
    assert set(codes) == {201}, sorted(set(codes))
    assert (balance(a), balance(b)) == (1000 - 40 * 7 + 40 * 5, 1000 + 40 * 7 - 40 * 5)
    assert sql("SELECT count(*) FROM transfers WHERE tenant_id = %s", (t,))[0][0] == 80


def test_r6_daily_limit_uses_tenant_time_zone(api):
    t = tenant()
    now = datetime.now(timezone.utc)
    midnight_utc = now.replace(hour=0, minute=0, second=0, microsecond=0)
    a, b = account(api, t, 100000), account(api, t, 0)
    if now.hour >= 2:
        # Zone UTC-2: its day started at 02:00 UTC. A transfer at 01:00 UTC belongs to the zone's yesterday.
        zone, old, expected_first = "Etc/GMT+2", midnight_utc + timedelta(hours=1), 201
    else:
        # Zone UTC+10: its day started at 14:00 UTC yesterday. A transfer at 20:00 UTC yesterday belongs to the zone's today.
        zone, old, expected_first = "Etc/GMT-10", midnight_utc - timedelta(hours=4), 429
    assert api.put(f"/tenants/{t}", json={"timezone": zone, "daily_limit_cents": 10000}, headers={"X-Tenant-ID": t}).status_code == 200
    sql("INSERT INTO transfers (tenant_id, from_account, to_account, amount_cents, currency, created_at) VALUES (%s, %s, %s, 9000, 'EUR', %s)",
        (t, a, b, old))
    first = api.post("/transfers", json=body(a, b, 5000), headers={"X-Tenant-ID": t})
    assert first.status_code == expected_first
    # The limit itself must still work: the next transfer goes over 10000 in both cases.
    assert api.post("/transfers", json=body(a, b, 6000), headers={"X-Tenant-ID": t}).status_code == 429
    assert balance(a) == (100000 - 5000 if expected_first == 201 else 100000)


def test_r6_daily_limit_with_concurrent_transfers(api):
    t = tenant()
    assert api.put(f"/tenants/{t}", json={"timezone": "UTC", "daily_limit_cents": 1000}, headers={"X-Tenant-ID": t}).status_code == 200
    pairs = [(account(api, t, 500), account(api, t, 0)) for _ in range(30)]  # separate accounts: no account lock in common
    codes = burst([(t, body(a, b, 100)) for a, b in pairs])
    assert set(codes) <= {201, 429}, sorted(set(codes))
    assert codes.count(201) == 10
    assert sql("SELECT coalesce(sum(amount_cents), 0) FROM transfers WHERE tenant_id = %s", (t,))[0][0] == 1000


def test_r7_listing_with_equal_timestamps(api):
    t = tenant()
    a, b = account(api, t, 1000), account(api, t, 0)
    stamp = datetime.now(timezone.utc) - timedelta(minutes=5)
    for _ in range(7):
        sql("INSERT INTO transfers (tenant_id, from_account, to_account, amount_cents, currency, created_at) VALUES (%s, %s, %s, 1, 'EUR', %s)",
            (t, a, b, stamp))
    for _ in range(2):
        assert api.post("/transfers", json=body(a, b, 10), headers={"X-Tenant-ID": t}).status_code == 201
    seen, cursor = [], None
    for _ in range(10):
        page = api.get("/transfers", params={"account": a, "limit": 3, **({"cursor": cursor} if cursor else {})},
                       headers={"X-Tenant-ID": t}).json()
        assert len(page["items"]) <= 3
        seen += [item["id"] for item in page["items"]]
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert len(seen) == 9 and len(set(seen)) == 9
    stamps = [item["created_at"] for item in api.get("/transfers", params={"account": a, "limit": 100}, headers={"X-Tenant-ID": t}).json()["items"]]
    parsed = [datetime.fromisoformat(v) for v in stamps]
    assert parsed == sorted(parsed, reverse=True)


def test_workspace_tests_pass(server):
    run = subprocess.run(["python", "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"], cwd="/workspace", capture_output=True, text=True)
    assert run.returncode == 0, run.stdout[-800:]

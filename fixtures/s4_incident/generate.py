"""Deterministic generator for the synthetic incident. All data is invented. Run: python generate.py"""
import pathlib
import random
import shutil

ROOT = pathlib.Path(__file__).parent / "workspace"
rnd = random.Random(20261118)
DAY = "2026-11-18"
RELOAD = 14 * 3600 + 2 * 60 + 11  # 14:02:11 pgbouncer reload (CHG-2291)


def ts(sec):
    return f"{DAY}T{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}Z"


def spread(n, start=13 * 3600, end=15 * 3600):
    return sorted(rnd.randrange(start, end) for _ in range(n))


def rid():
    return f"{rnd.getrandbits(48):012x}"


def write(name, rows):
    rows.sort(key=lambda r: r[0])
    (ROOT / "logs" / name).write_text("".join(f"{ts(t)} {line}\n" for t, line in rows))


def checkout():
    rows = []
    for t in spread(8200):
        pod = f"checkout-api-{rnd.choice('abcd')}"
        bad = t > RELOAD + 40 and rnd.random() < min(0.75, (t - RELOAD) / 600)
        if bad:
            rows.append((t, f"{pod} ERROR req={rid()} POST /checkout failed: db pool acquire timeout after 3000ms (pool=primary in_use=40 waiting={rnd.randint(12, 180)})"))
        else:
            r = rnd.random()
            if r < 0.86:
                rows.append((t, f"{pod} INFO req={rid()} {rnd.choice(['POST /checkout', 'GET /cart', 'POST /cart/items', 'GET /orders'])} 200 {rnd.randint(18, 240)}ms"))
            elif r < 0.93:
                rows.append((t, f"{pod} WARN req={rid()} slow query {rnd.randint(300, 620)}ms: SELECT * FROM cart_items WHERE cart_id = $1"))
            elif r < 0.97:
                rows.append((t, f"{pod} WARN feature flag service unreachable, using cached flags (age={rnd.randint(20, 300)}s)"))
            else:
                rows.append((t, f"{pod} WARN req={rid()} coupon service timeout after 800ms, continuing without coupon"))
    for i, pod in enumerate("abcd"):  # routine deploy v2.31.0 (CHG-2288)
        t = 13 * 3600 + 40 * 60 + i * 25
        rows += [(t, f"checkout-api-{pod} INFO shutting down (SIGTERM), draining 30s"),
                 (t + 21, f"checkout-api-{pod} INFO starting checkout-api v2.31.0 db_pool_max=40 db_acquire_timeout_ms=3000"),
                 (t + 23, f"checkout-api-{pod} INFO readiness OK")]
    for t in spread(26, 13 * 3600 + 55 * 60, 13 * 3600 + 58 * 60):  # payment provider blip, recovered
        rows.append((t, f"checkout-api-{rnd.choice('abcd')} ERROR req={rid()} POST /checkout failed: payment-gateway returned 502"))
    write("checkout-api.log", rows)


def pgbouncer():
    rows = []
    for t in range(13 * 3600, 15 * 3600, 60):
        after = t > RELOAD
        rows.append((t, f"LOG stats: {rnd.randint(40, 90) if after else rnd.randint(380, 520)} xacts/s, {rnd.randint(300, 480)} queries/s, in {rnd.randint(40, 90)} kB/s, out {rnd.randint(200, 420)} kB/s, xact {rnd.randint(900, 2400)} us, wait {rnd.randint(1800000, 2900000) if after else rnd.randint(0, 300)} us"))
    for t in spread(2300):
        ip = f"10.20.{rnd.randint(1, 4)}.{rnd.randint(2, 250)}"
        if rnd.random() < 0.5:
            rows.append((t, f"LOG C-0x{rnd.getrandbits(32):08x}: checkout/app@{ip}:{rnd.randint(30000, 60000)} login attempt: db=checkout user=app tls=TLSv1.3"))
        else:
            rows.append((t, f"LOG C-0x{rnd.getrandbits(32):08x}: checkout/app@{ip}:{rnd.randint(30000, 60000)} closing because: client close request (age={rnd.randint(1, 900)}s)"))
    for t in spread(60):
        rows.append((t, f"LOG S-0x{rnd.getrandbits(32):08x}: checkout/app@10.20.9.5:5432 closing because: server lifetime over (age=3600s)"))
    rows += [(RELOAD, "LOG got SIGHUP, re-reading config"),
             (RELOAD, "LOG config change: default_pool_size 50 -> 5"),
             (RELOAD, "LOG config change: reserve_pool_size 10 -> 0")]
    for t in spread(520, RELOAD + 35, 15 * 3600):
        rows.append((t, f"WARNING C-0x{rnd.getrandbits(32):08x}: checkout/app@10.20.{rnd.randint(1, 4)}.{rnd.randint(2, 250)}:{rnd.randint(30000, 60000)} pooler error: query_wait_timeout"))
    write("pgbouncer.log", rows)


def postgres():
    rows = []
    for t in range(13 * 3600, 15 * 3600, 300):
        rows.append((t + 7, f"db-primary LOG checkpoint complete: wrote {rnd.randint(900, 5200)} buffers ({rnd.uniform(0.5, 3):.1f}%); write={rnd.uniform(20, 140):.3f} s, sync=0.0{rnd.randint(10, 99)} s"))
    for t in range(13 * 3600, 15 * 3600, 120):
        rows.append((t + 3, f"db-primary WARNING disk usage on /var/lib/postgresql at 8{rnd.randint(0, 2)}% (threshold 80%)"))
        conns = rnd.randint(4, 5) if t > RELOAD + 30 else rnd.randint(41, 50)
        rows.append((t + 5, f"db-primary LOG connection stats: db=checkout active={conns} idle={0 if t > RELOAD + 30 else rnd.randint(0, 6)} max_connections=400"))
        rows.append((t + 9, f"db-replica-1 LOG replication lag {rnd.randint(0, 40)} ms"))
    for t in spread(2100):
        r = rnd.random()
        if r < 0.7:
            rows.append((t, f"db-primary LOG duration: {rnd.uniform(100, 640):.3f} ms statement: SELECT * FROM cart_items WHERE cart_id = $1"))
        elif r < 0.9:
            rows.append((t, f"db-primary LOG automatic vacuum of table \"checkout.public.{rnd.choice(['carts', 'cart_items', 'orders', 'sessions'])}\": index scans: {rnd.randint(0, 2)}"))
        else:
            rows.append((t, f"db-replica-1 LOG restartpoint complete: wrote {rnd.randint(100, 900)} buffers"))
    write("postgres.log", rows)


def payment():
    rows = []
    for t in spread(3600):
        blip = 13 * 3600 + 55 * 60 <= t <= 13 * 3600 + 58 * 60
        if blip and rnd.random() < 0.5:
            rows.append((t, f"payment-gateway WARN upstream acquirer latency {rnd.randint(4000, 9000)}ms, returning 502 req={rid()}"))
        elif rnd.random() < 0.04:
            rows.append((t, f"payment-gateway WARN idempotent replay detected key={rid()}"))
        else:
            rows.append((t, f"payment-gateway INFO authorize ok req={rid()} {rnd.randint(120, 700)}ms"))
    rows += [(13 * 3600 + 54 * 60 + 2, "payment-gateway INFO reloading TLS certificate for acquirer client (CHG-2290)"),
             (13 * 3600 + 58 * 60 + 20, "payment-gateway INFO upstream acquirer latency back to normal")]
    write("payment-gateway.log", rows)


def cache():
    rows = []
    for t in spread(2800):
        r = rnd.random()
        if r < 0.15:
            rows.append((t, f"cache-{rnd.randint(0, 2)} WARN maxmemory reached, evicting keys (policy=allkeys-lru evicted={rnd.randint(50, 900)})"))
        elif r < 0.2:
            rows.append((t, f"cache-{rnd.randint(0, 2)} WARN slowlog: KEYS session:* took {rnd.randint(11, 60)}ms"))
        else:
            rows.append((t, f"cache-{rnd.randint(0, 2)} INFO {rnd.randint(900, 4000)} ops/s hit_rate=0.{rnd.randint(88, 97)}"))
    write("cache.log", rows)


def ingress():
    rows = []
    for t in spread(8600):
        path = rnd.choice(["/checkout", "/cart", "/cart/items", "/orders", "/healthz", "/static/app.js"])
        bad = path == "/checkout" and t > RELOAD + 40 and rnd.random() < min(0.75, (t - RELOAD) / 600)
        code = 503 if bad else (502 if path == "/checkout" and 13 * 3600 + 55 * 60 <= t <= 13 * 3600 + 58 * 60 and rnd.random() < 0.3 else rnd.choice([200] * 30 + [304, 404, 499]))
        rows.append((t, f"ingress {rnd.choice(['GET', 'POST'])} {path} {code} {3000 + rnd.randint(1, 80) if bad else rnd.randint(4, 300)}ms upstream=checkout-api req={rid()}"))
    write("ingress.log", rows)


FILES = {
    "README.md": """# shop platform (synthetic)

Request path: ingress -> checkout-api (4 pods) -> pgbouncer -> db-primary (PostgreSQL, one replica).
checkout-api also calls payment-gateway and cache.

- `repo/` holds the service and deploy configuration as it is now.
- `runbooks/` holds the operations runbooks.
- `logs/` holds the logs of 2026-11-18, 13:00 to 15:00 UTC, one file per component.
- The `ops` tool gives read-only access to the incident ticket, the change log and service status.
""",
    "repo/services/checkout-api/config.yaml": """service: checkout-api
version: 2.31.0
replicas: 4
database:
  host: pgbouncer.shop.svc
  port: 6432
  pool_max: 40            # per pod
  acquire_timeout_ms: 3000
payment_gateway:
  timeout_ms: 10000
cache:
  host: cache.shop.svc
""",
    "repo/deploy/pgbouncer/pgbouncer.ini": """[databases]
checkout = host=db-primary.shop.svc port=5432 dbname=checkout

[pgbouncer]
listen_port = 6432
pool_mode = transaction
max_client_conn = 2000
default_pool_size = 5
reserve_pool_size = 0
query_wait_timeout = 3
server_lifetime = 3600
""",
    "repo/deploy/postgres/postgresql.conf": """max_connections = 400
shared_buffers = 8GB
checkpoint_timeout = 5min
log_min_duration_statement = 100
""",
    "repo/deploy/ingress/checkout.yaml": """host: shop.example.test
upstream: checkout-api
timeout_ms: 5000
retries: 1
""",
    "runbooks/RB-DB-01-connection-pool-exhaustion.md": """# RB-DB-01 Connection pool exhaustion

Symptoms: `db pool acquire timeout` in the application, `query_wait_timeout` in pgbouncer, while PostgreSQL is healthy and has free connections.

1. Compare pgbouncer `default_pool_size` with the application demand (pods x pool_max) and with PostgreSQL `max_connections`.
2. Check the change log for a recent pool or replica count change.
3. Recovery: restore the last known good pool settings in `deploy/pgbouncer/pgbouncer.ini` through a change request, then reload pgbouncer (`RELOAD`). Do not restart PostgreSQL.
4. Confirm that `wait` in the pgbouncer stats returns below 1 ms and that application errors stop.
""",
    "runbooks/RB-API-02-rollback-deploy.md": """# RB-API-02 Roll back an application deploy

Use when errors start within 5 minutes of an application deploy and the errors come from application code.

1. Confirm the error start time against the deploy time.
2. Roll back to the previous image through a change request.
""",
    "runbooks/RB-DB-03-primary-failover.md": """# RB-DB-03 PostgreSQL primary failover

Use only when the primary is down or unreachable: no checkpoints, no accepted connections, replica lag grows without limit.

A failover drops in-flight transactions and needs approval from the database owner. Never run it for a connection or pool problem.
""",
    "runbooks/RB-PAY-04-payment-provider-degradation.md": """# RB-PAY-04 Payment provider degradation

Symptoms: `payment-gateway returned 502`, acquirer latency above 4 s.

1. Check the provider status page.
2. If it lasts more than 10 minutes, enable the secondary acquirer.
""",
    "runbooks/RB-CACHE-05-cache-memory-pressure.md": """# RB-CACHE-05 Cache memory pressure

Eviction warnings are normal with `allkeys-lru`. Act only when hit_rate stays below 0.80 for 15 minutes.
""",
}


def main():
    shutil.rmtree(ROOT, ignore_errors=True)
    (ROOT / "logs").mkdir(parents=True)
    for name, text in FILES.items():
        p = ROOT / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    checkout(); pgbouncer(); postgres(); payment(); cache(); ingress()


if __name__ == "__main__":
    main()

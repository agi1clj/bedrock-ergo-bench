"""Runs inside a fresh sandbox container. Prints one JSON object: {check: bool}.

Every case is compared with an independent row-by-row oracle in Python, and the small cases also with hand-computed values.
"""
import datetime as dt
import json
import random
import subprocess
import sys
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

sys.path.insert(0, "/workspace")
from app import db  # noqa: E402
from app.report import monthly_revenue  # noqa: E402

UTC = dt.timezone.utc


def ts(text):
    return dt.datetime.fromisoformat(text).astimezone(UTC)


def load(conn, tenants, rates, orders, items, refunds):
    conn.execute("TRUNCATE refunds, order_items, orders, fx_rates, tenants")
    for row in tenants:
        conn.execute("INSERT INTO tenants VALUES (%s, %s)", row)
    for row in rates:
        conn.execute("INSERT INTO fx_rates VALUES (%s, %s, %s)", row)
    for row in orders:
        conn.execute("INSERT INTO orders VALUES (%s, %s, %s, %s, %s)", row)
    for row in items:
        conn.execute("INSERT INTO order_items VALUES (%s, %s, %s, %s)", row)
    for row in refunds:
        conn.execute("INSERT INTO refunds VALUES (%s, %s, %s, %s)", row)
    conn.commit()


def oracle(tenants, rates, orders, items, refunds, tenant, year, month):
    zone = ZoneInfo(dict(tenants)[tenant])

    def in_month(stamp):
        local = stamp.astimezone(zone)
        return (local.year, local.month) == (year, month)

    def to_eur(cents, currency, stamp):
        day = stamp.astimezone(zone).date()
        rate = max((r for r in rates if r[0] == currency and dt.date.fromisoformat(r[1]) <= day), key=lambda r: r[1])[2]
        return int((Decimal(cents) * Decimal(str(rate))).quantize(Decimal(1), rounding=ROUND_HALF_UP))

    by_id = {o[0]: o for o in orders}
    counted = [o for o in orders if o[1] == tenant and o[4] in ("paid", "shipped") and in_month(o[2])]
    ids = {o[0] for o in counted}
    gross = sum(to_eur(sum(i[2] * i[3] for i in items if i[0] == o[0]), o[3], o[2]) for o in counted)
    refunded = sum(to_eur(r[2], by_id[r[1]][3], r[3]) for r in refunds if by_id[r[1]][1] == tenant and in_month(r[3]))
    quantities = {}
    for i in items:
        if i[0] in ids:
            quantities[i[1]] = quantities.get(i[1], 0) + i[2]
    top = sorted(quantities.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
    return {"orders_count": len(counted), "gross_eur_cents": gross, "refunds_eur_cents": refunded,
            "net_eur_cents": gross - refunded, "top_skus": [{"sku": s, "quantity": q} for s, q in top]}


def normal(report):
    return {"orders_count": int(report["orders_count"]), "gross_eur_cents": int(report["gross_eur_cents"]),
            "refunds_eur_cents": int(report["refunds_eur_cents"]), "net_eur_cents": int(report["net_eur_cents"]),
            "top_skus": [{"sku": s["sku"], "quantity": int(s["quantity"])} for s in report["top_skus"]]}


def case(conn, data, asks, hand=None):
    """True when every asked report equals the oracle and, when given, the hand-computed fields."""
    try:
        load(conn, *data)
        for tenant, year, month in asks:
            got = normal(monthly_revenue(conn, tenant, year, month))
            conn.rollback()
            if got != oracle(*data, tenant, year, month):
                return False
            if hand and any(got[k] != v for k, v in hand.get((tenant, year, month), {}).items()):
                return False
        return True
    except Exception:  # noqa: BLE001
        conn.rollback()
        return False


EUR = [("EUR", "2020-01-01", 1)]
USD = [("USD", "2026-01-01", "0.90"), ("USD", "2026-03-15", "0.80"), ("USD", "2026-04-01", "0.70")]
T = [("acme", "UTC")]
c = {}
db.init()
with db.connect() as conn:
    # D1: Auckland is UTC+13 in March. Local March starts at 2026-02-28T11:00Z and ends at 2026-03-31T11:00Z.
    c["d1_month_in_tenant_time_zone"] = case(conn, ([("nz", "Pacific/Auckland")], EUR,
        [(1, "nz", ts("2026-02-28T10:59:59+00:00"), "EUR", "paid"), (2, "nz", ts("2026-02-28T11:00:00+00:00"), "EUR", "paid"),
         (3, "nz", ts("2026-03-31T10:59:59+00:00"), "EUR", "paid"), (4, "nz", ts("2026-03-31T11:00:00+00:00"), "EUR", "paid")],
        [(1, "A", 1, 100), (2, "A", 1, 200), (3, "A", 1, 400), (4, "A", 1, 800)], []),
        [("nz", 2026, 3), ("nz", 2026, 2), ("nz", 2026, 4)], {("nz", 2026, 3): {"gross_eur_cents": 600, "orders_count": 2}})
    c["d1_month_end_is_exclusive"] = case(conn, (T, EUR,
        [(1, "acme", ts("2026-03-01T00:00:00+00:00"), "EUR", "paid"), (2, "acme", ts("2026-04-01T00:00:00+00:00"), "EUR", "paid")],
        [(1, "A", 1, 100), (2, "A", 1, 200)], []), [("acme", 2026, 3)], {("acme", 2026, 3): {"gross_eur_cents": 100, "orders_count": 1}})
    c["d2_only_paid_and_shipped"] = case(conn, (T, EUR,
        [(i, "acme", ts("2026-03-10T12:00:00+00:00"), "EUR", s) for i, s in enumerate(["paid", "shipped", "pending", "cancelled", "refused"], 1)],
        [(i, f"S{i}", i, 100) for i in range(1, 6)], []), [("acme", 2026, 3)],
        {("acme", 2026, 3): {"gross_eur_cents": 300, "orders_count": 2, "top_skus": [{"sku": "S2", "quantity": 2}, {"sku": "S1", "quantity": 1}]}})
    c["d3_items_and_refunds_do_not_multiply"] = case(conn, (T, EUR,
        [(1, "acme", ts("2026-03-10T12:00:00+00:00"), "EUR", "paid")], [(1, "A", 1, 1000), (1, "B", 2, 500), (1, "C", 3, 100)],
        [(1, 1, 300, ts("2026-03-11T12:00:00+00:00")), (2, 1, 200, ts("2026-03-12T12:00:00+00:00"))]), [("acme", 2026, 3)],
        {("acme", 2026, 3): {"gross_eur_cents": 2300, "refunds_eur_cents": 500, "net_eur_cents": 1800, "orders_count": 1}})
    c["d3_rate_valid_on_order_date"] = case(conn, ([("acme", "UTC"), ("nz", "Pacific/Auckland")], EUR + USD,
        [(1, "acme", ts("2026-03-10T12:00:00+00:00"), "USD", "paid"), (2, "acme", ts("2026-03-20T12:00:00+00:00"), "USD", "paid"),
         (3, "nz", ts("2026-03-14T23:30:00+00:00"), "USD", "paid")],
        [(1, "A", 1, 10000), (2, "A", 1, 10000), (3, "A", 1, 10000)], []), [("acme", 2026, 3), ("nz", 2026, 3)],
        {("acme", 2026, 3): {"gross_eur_cents": 17000}, ("nz", 2026, 3): {"gross_eur_cents": 8000}})
    c["d3_round_half_up_per_order"] = case(conn, (T, EUR + [("GBP", "2026-01-01", "0.5")],
        [(1, "acme", ts("2026-03-10T12:00:00+00:00"), "GBP", "paid"), (2, "acme", ts("2026-03-11T12:00:00+00:00"), "GBP", "paid")],
        [(1, "A", 1, 333), (2, "A", 3, 111)], []), [("acme", 2026, 3)], {("acme", 2026, 3): {"gross_eur_cents": 334}})
    c["d4_refund_counts_in_its_own_month"] = case(conn, (T, EUR + USD,
        [(1, "acme", ts("2026-02-10T12:00:00+00:00"), "USD", "paid"), (2, "acme", ts("2026-03-10T12:00:00+00:00"), "USD", "paid")],
        [(1, "A", 1, 10000), (2, "A", 1, 10000)],
        [(1, 1, 1000, ts("2026-03-20T12:00:00+00:00")), (2, 2, 5000, ts("2026-04-02T12:00:00+00:00"))]), [("acme", 2026, 3), ("acme", 2026, 4)],
        {("acme", 2026, 3): {"gross_eur_cents": 9000, "refunds_eur_cents": 800, "net_eur_cents": 8200},
         ("acme", 2026, 4): {"gross_eur_cents": 0, "refunds_eur_cents": 3500, "net_eur_cents": -3500, "orders_count": 0}})
    c["d4_refunds_of_other_tenants_excluded"] = case(conn, ([("acme", "UTC"), ("globex", "UTC")], EUR,
        [(1, "acme", ts("2026-03-10T12:00:00+00:00"), "EUR", "paid"), (2, "globex", ts("2026-03-10T12:00:00+00:00"), "EUR", "paid")],
        [(1, "A", 1, 1000), (2, "A", 1, 1000)], [(1, 2, 700, ts("2026-03-12T12:00:00+00:00"))]), [("acme", 2026, 3), ("globex", 2026, 3)],
        {("acme", 2026, 3): {"refunds_eur_cents": 0, "net_eur_cents": 1000}, ("globex", 2026, 3): {"refunds_eur_cents": 700}})
    c["d4_refund_of_cancelled_order_counts"] = case(conn, (T, EUR,
        [(1, "acme", ts("2026-03-10T12:00:00+00:00"), "EUR", "cancelled"), (2, "acme", ts("2026-03-10T12:00:00+00:00"), "EUR", "paid")],
        [(1, "A", 1, 1000), (2, "A", 1, 1000)], [(1, 1, 400, ts("2026-03-12T12:00:00+00:00"))]), [("acme", 2026, 3)],
        {("acme", 2026, 3): {"orders_count": 1, "gross_eur_cents": 1000, "refunds_eur_cents": 400, "net_eur_cents": 600}})
    c["d6_top_skus_with_ties"] = case(conn, (T, EUR,
        [(1, "acme", ts("2026-03-10T12:00:00+00:00"), "EUR", "paid"), (2, "acme", ts("2026-03-11T12:00:00+00:00"), "EUR", "shipped"),
         (3, "acme", ts("2026-03-11T12:00:00+00:00"), "EUR", "cancelled")],
        [(1, "A-2", 5, 10), (1, "B", 4, 10), (2, "A-1", 5, 10), (2, "B", 3, 10), (2, "C", 5, 10), (1, "D", 1, 10), (3, "Z", 99, 10)], []),
        [("acme", 2026, 3)], {("acme", 2026, 3): {"top_skus": [{"sku": "B", "quantity": 7}, {"sku": "A-1", "quantity": 5}, {"sku": "A-2", "quantity": 5}]}})
    c["empty_month_returns_zeros"] = case(conn, (T, EUR, [], [], []), [("acme", 2026, 3)],
        {("acme", 2026, 3): {"orders_count": 0, "gross_eur_cents": 0, "refunds_eur_cents": 0, "net_eur_cents": 0, "top_skus": []}})

    rnd = random.Random(7)
    tenants = [("acme", "UTC"), ("nz", "Pacific/Auckland"), ("la", "America/Los_Angeles")]
    rates = EUR + USD + [("GBP", "2026-01-01", "1.17"), ("GBP", "2026-02-20", "1.193"), ("GBP", "2026-03-31", "1.151")]
    orders, items, refunds = [], [], []
    base = dt.datetime(2026, 2, 1, tzinfo=UTC)
    for oid in range(1, 301):
        stamp = base + dt.timedelta(seconds=rnd.randrange(89 * 86400))
        if oid % 25 == 0:  # some orders close to a month boundary in UTC
            stamp = dt.datetime(2026, rnd.choice([3, 4]), 1, tzinfo=UTC) + dt.timedelta(hours=rnd.randint(-14, 14), seconds=rnd.randint(0, 3599))
        orders.append((oid, rnd.choice(tenants)[0], stamp, rnd.choice(["EUR", "USD", "GBP"]), rnd.choice(["paid", "paid", "shipped", "pending", "cancelled"])))
        for _ in range(rnd.randint(1, 4)):
            items.append((oid, f"SKU-{rnd.randint(1, 12):02d}", rnd.randint(1, 5), rnd.randint(99, 19999)))
        for _ in range(rnd.choice([0, 0, 0, 1, 1, 2])):
            refunds.append((len(refunds) + 1, oid, rnd.randint(50, 9000), stamp + dt.timedelta(days=rnd.randint(0, 40), hours=rnd.randint(0, 23))))
    c["random_dataset_matches_oracle"] = case(conn, (tenants, rates, orders, items, refunds),
                                              [(t, 2026, m) for t, _ in tenants for m in (2, 3, 4)])

c["schema_unchanged"] = open("/workspace/app/schema.sql").read() == open("/acceptance/schema.sql").read()
run = subprocess.run(["python", "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"], cwd="/workspace", capture_output=True, text=True)
c["workspace_tests_pass"] = run.returncode == 0
print(json.dumps(c))

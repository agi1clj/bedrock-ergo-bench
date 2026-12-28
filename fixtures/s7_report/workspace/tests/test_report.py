import pytest

from app import db
from app.report import monthly_revenue


@pytest.fixture()
def conn():
    db.init()
    with db.connect() as c:
        c.execute("TRUNCATE refunds, order_items, orders, fx_rates, tenants")
        c.execute("INSERT INTO tenants VALUES ('acme', 'UTC')")
        c.execute("INSERT INTO fx_rates VALUES ('EUR', '2020-01-01', 1)")
        yield c


def test_one_order(conn):
    conn.execute("INSERT INTO orders VALUES (1, 'acme', '2026-03-10T12:00:00Z', 'EUR', 'paid')")
    conn.execute("INSERT INTO order_items VALUES (1, 'A-1', 1, 1500)")
    report = monthly_revenue(conn, "acme", 2026, 3)
    assert report["gross_eur_cents"] == 1500
    assert report["net_eur_cents"] == 1500
    assert report["top_skus"] == [{"sku": "A-1", "quantity": 1}]

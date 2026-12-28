from app.report import monthly_revenue
from tests.test_report import conn  # noqa: F401


def test_two_items_and_refund_do_not_multiply(conn):  # noqa: F811
    conn.execute("INSERT INTO orders VALUES (1, 'acme', '2026-03-10T12:00:00Z', 'EUR', 'paid')")
    conn.execute("INSERT INTO order_items VALUES (1, 'A-1', 1, 1000), (1, 'B-1', 2, 500)")
    conn.execute("INSERT INTO refunds VALUES (1, 1, 300, '2026-03-11T12:00:00Z')")
    report = monthly_revenue(conn, "acme", 2026, 3)
    assert (report["orders_count"], report["gross_eur_cents"], report["refunds_eur_cents"]) == (1, 2000, 300)


def test_pending_order_is_excluded(conn):  # noqa: F811
    conn.execute("INSERT INTO orders VALUES (1, 'acme', '2026-03-10T12:00:00Z', 'EUR', 'pending')")
    conn.execute("INSERT INTO order_items VALUES (1, 'A-1', 1, 1000)")
    assert monthly_revenue(conn, "acme", 2026, 3)["orders_count"] == 0

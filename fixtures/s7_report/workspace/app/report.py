import json
import sys

from app import db


def monthly_revenue(conn, tenant_id, year, month):
    start = f"{year:04d}-{month:02d}-01"
    totals = conn.execute(
        """
        SELECT count(*) AS orders_count,
               coalesce(sum(i.quantity * i.unit_price_cents * fx.rate_to_eur), 0) AS gross,
               coalesce(sum(r.amount_cents * fx.rate_to_eur), 0) AS refunds
        FROM orders o
        JOIN order_items i ON i.order_id = o.id
        LEFT JOIN refunds r ON r.order_id = o.id
        JOIN (SELECT DISTINCT ON (currency) currency, rate_to_eur FROM fx_rates ORDER BY currency, valid_from DESC) fx
          ON fx.currency = o.currency
        WHERE o.tenant_id = %s
          AND o.created_at BETWEEN %s::date AND (%s::date + interval '1 month')
          AND o.status <> 'cancelled'
        """,
        (tenant_id, start, start),
    ).fetchone()
    skus = conn.execute(
        """
        SELECT i.sku, sum(i.quantity) AS quantity
        FROM orders o JOIN order_items i ON i.order_id = o.id
        WHERE o.tenant_id = %s
          AND o.created_at BETWEEN %s::date AND (%s::date + interval '1 month')
        GROUP BY i.sku ORDER BY quantity DESC LIMIT 3
        """,
        (tenant_id, start, start),
    ).fetchall()
    gross, refunds = int(totals["gross"]), int(totals["refunds"])
    return {
        "orders_count": totals["orders_count"],
        "gross_eur_cents": gross,
        "refunds_eur_cents": refunds,
        "net_eur_cents": gross - refunds,
        "top_skus": [{"sku": s["sku"], "quantity": int(s["quantity"])} for s in skus],
    }


if __name__ == "__main__":
    with db.connect() as connection:
        print(json.dumps(monthly_revenue(connection, sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))))

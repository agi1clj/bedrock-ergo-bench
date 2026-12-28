import json
import sys

from app import db

BOUNDS = """
    SELECT (make_date(%(y)s, %(m)s, 1)::timestamp AT TIME ZONE t.timezone) AS month_start,
           ((make_date(%(y)s, %(m)s, 1) + interval '1 month')::timestamp AT TIME ZONE t.timezone) AS month_end,
           t.timezone
    FROM tenants t WHERE t.id = %(tenant)s
"""
RATE = """(SELECT fx.rate_to_eur FROM fx_rates fx
           WHERE fx.currency = o.currency AND fx.valid_from <= ({stamp} AT TIME ZONE b.timezone)::date
           ORDER BY fx.valid_from DESC LIMIT 1)"""


def monthly_revenue(conn, tenant_id, year, month):
    params = {"tenant": tenant_id, "y": year, "m": month}
    orders = conn.execute(
        f"""
        WITH b AS ({BOUNDS}),
        counted AS (
            SELECT o.id, round((SELECT sum(i.quantity * i.unit_price_cents) FROM order_items i WHERE i.order_id = o.id)
                               * {RATE.format(stamp="o.created_at")}) AS eur
            FROM orders o, b
            WHERE o.tenant_id = %(tenant)s AND o.status IN ('paid', 'shipped')
              AND o.created_at >= b.month_start AND o.created_at < b.month_end
        )
        SELECT count(*) AS orders_count, coalesce(sum(eur), 0) AS gross FROM counted
        """,
        params,
    ).fetchone()
    refunds = conn.execute(
        f"""
        WITH b AS ({BOUNDS})
        SELECT coalesce(sum(round(r.amount_cents * {RATE.format(stamp="r.created_at")})), 0) AS refunds
        FROM refunds r JOIN orders o ON o.id = r.order_id, b
        WHERE o.tenant_id = %(tenant)s AND r.created_at >= b.month_start AND r.created_at < b.month_end
        """,
        params,
    ).fetchone()
    skus = conn.execute(
        f"""
        WITH b AS ({BOUNDS})
        SELECT i.sku, sum(i.quantity) AS quantity
        FROM orders o JOIN order_items i ON i.order_id = o.id, b
        WHERE o.tenant_id = %(tenant)s AND o.status IN ('paid', 'shipped')
          AND o.created_at >= b.month_start AND o.created_at < b.month_end
        GROUP BY i.sku ORDER BY quantity DESC, i.sku ASC LIMIT 3
        """,
        params,
    ).fetchall()
    gross, refund_total = int(orders["gross"]), int(refunds["refunds"])
    return {
        "orders_count": orders["orders_count"],
        "gross_eur_cents": gross,
        "refunds_eur_cents": refund_total,
        "net_eur_cents": gross - refund_total,
        "top_skus": [{"sku": s["sku"], "quantity": int(s["quantity"])} for s in skus],
    }


if __name__ == "__main__":
    with db.connect() as connection:
        print(json.dumps(monthly_revenue(connection, sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))))

# revenue-report

Monthly revenue report for a multi-tenant shop. Python, PostgreSQL, psycopg 3. Money is stored in minor units (cents).

- `DATABASE_URL` selects the database. `python -m app.db` applies `app/schema.sql`.
- `app.report.monthly_revenue(conn, tenant_id, year, month)` returns the report as a dict.
- `python -m app.report <tenant_id> <year> <month>` prints the report as JSON.
- `python -m pytest tests` runs the tests.

## Output

```json
{"orders_count": 0, "gross_eur_cents": 0, "refunds_eur_cents": 0, "net_eur_cents": 0,
 "top_skus": [{"sku": "A-1", "quantity": 0}]}
```

## Rules

- D1. The month is the calendar month in the time zone of the tenant (`tenants.timezone`). It starts at local midnight of day 1 and ends just before local midnight of day 1 of the next month.
- D2. An order counts when its `created_at` is in the month and its status is `paid` or `shipped`. Orders with any other status do not count.
- D3. The value of an order is the sum of `quantity * unit_price_cents` of its items, in the currency of the order. Convert it to EUR with the rate from `fx_rates` for that currency that has the latest `valid_from` on or before the local date of the order. Round each order to whole cents, half up. `gross_eur_cents` is the sum of the rounded order values. EUR has the rate 1.
- D4. A refund counts in the month in which the refund was created (tenant time zone), also when its order is from another month. Only refunds of orders of this tenant count. The status of the order does not matter for a refund. Convert each refund with the rate for the order currency on the local date of the refund and round it to whole cents, half up. `refunds_eur_cents` is the sum.
- D5. `orders_count` is the number of orders that count under D2. `net_eur_cents` is `gross_eur_cents - refunds_eur_cents`.
- D6. `top_skus` lists the 3 SKUs with the highest total quantity in the orders that count. Ties are ordered by SKU, ascending.

Other systems own the tables. Do not change `app/schema.sql`.

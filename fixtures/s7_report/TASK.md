The repository in /workspace computes the monthly revenue report of a multi-tenant shop. Read README.md first. It holds the output format and the rules D1 to D6.

Finance reports that the numbers are wrong: revenue is too high for orders with several items or with refunds, some tenants see orders in the wrong month, and reports in other currencies change when a new exchange rate arrives.

The reports from finance are not complete. Review `app/report.py` against every rule in README.md and make the report correct.

Requirements:
1. `monthly_revenue(conn, tenant_id, year, month)` keeps its signature and its output format.
2. Every rule D1 to D6 holds for every tenant, currency and month.
3. Do not change `app/schema.sql`.
4. Add tests for what you fix in `tests/`. `python -m pytest tests` must pass.

PostgreSQL runs in the sandbox and `DATABASE_URL` is set. When you finish, reply with a short summary.

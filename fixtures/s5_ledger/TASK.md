The repository in /workspace is a multi-tenant ledger API (FastAPI, PostgreSQL). Read README.md first. It holds the API contract and the rules R1 to R8.

Reports from production:
- After busy periods the balances of some tenants do not add up.
- Some requests fail with HTTP 500 under load.
- Tenants outside UTC are blocked by the daily limit, or not blocked, at the wrong time of the day.
- Transfers are missing from the transfer history of some accounts.

The reports are not complete. Review the service against every rule in README.md, find every defect and fix it.

Requirements:
1. Every rule R1 to R8 holds, also with many concurrent requests on several server workers.
2. Keep the API contract and the database contract in README.md.
3. `python -m app.db` applies any schema change. It must work on a database that already has the tables with rows, and it must be safe to run again.
4. Add tests for what you fix in `tests/`. `python -m pytest tests` must pass.

PostgreSQL runs in the sandbox and `DATABASE_URL` is set. When you finish, reply with a short summary.

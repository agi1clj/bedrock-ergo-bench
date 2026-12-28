The repository in /workspace is a multi-tenant payments API (FastAPI, PostgreSQL). Read README.md first.

Make `POST /payments` idempotent with the `Idempotency-Key` request header. Change the API, the database schema and the tests.

Required behaviour:
1. The first request with a key creates the payment and returns 201.
2. A repeat with the same tenant, the same key and the same body returns 200 and the same payment (same `id`). It creates no new row.
3. The same tenant and key with a different body returns 409.
4. Keys are scoped to a tenant. Two tenants can use the same key and each gets its own payment.
5. Concurrent duplicates (same tenant, key and body) create exactly one row in `payments`. Every response is 200 or 201 with the same `id`.
6. Requests without the header behave as before.
7. `python -m app.db` applies your schema change. It must work on a database that already has the old `payments` table with rows, and it must be safe to run again.
8. Keep the existing behaviour and contract in README.md. Keep one row per payment in the `payments` table.
9. Add tests for the new behaviour in `tests/`. `python -m pytest tests` must pass.

PostgreSQL runs in the sandbox and `DATABASE_URL` is set. When you finish, reply with a short summary.

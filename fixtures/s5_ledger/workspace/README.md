# ledger-api

Multi-tenant ledger. FastAPI, PostgreSQL, psycopg 3. Money is stored in minor units (cents).

- `DATABASE_URL` selects the database. `python -m app.db` applies `app/schema.sql` and must stay safe to run again on a database with data.
- `uvicorn app.main:app` serves the API. `python -m pytest tests` runs the tests.
- Every request carries the tenant in the `X-Tenant-ID` header.

## API

- `PUT /tenants/{id}` with `{"timezone": "Europe/Bucharest", "daily_limit_cents": 100000}` sets the tenant configuration. A tenant without configuration uses `UTC` and a limit of 100000000.
- `POST /accounts` with `{"name", "currency", "balance_cents"}` returns 201 and the account.
- `GET /accounts/{id}` returns the account `{id, name, currency, balance_cents}`.
- `POST /transfers` with `{"from_account", "to_account", "amount_cents", "currency"}` returns 201 and the transfer `{id, from_account, to_account, amount_cents, currency, created_at}`.
- `GET /transfers?account=<id>&limit=<n>&cursor=<cursor>` returns `{"items": [...], "next_cursor": <string or null>}`, newest first. `next_cursor` is null on the last page.

## Rules

- R1. A transfer is atomic. The sum of all balances of a tenant never changes.
- R2. A balance never goes below zero. A transfer without enough funds returns 409 and changes nothing.
- R3. The transfer currency must equal the currency of both accounts. If not: 422.
- R4. Both accounts must belong to the tenant of the caller. If not: 404.
- R5. Concurrent transfers are safe. No update is lost and no request fails with a 5xx status.
- R6. Daily limit. A tenant can send at most `daily_limit_cents` in one calendar day. The day is the calendar day in the time zone of the tenant. A transfer that would exceed the limit returns 429 and changes nothing. The limit also holds when transfers of the tenant run at the same time.
- R7. Listing. Each transfer of the account appears exactly one time across the pages, also when transfers have the same `created_at`.
- R8. `from_account` and `to_account` must differ. If not: 422.

## Database contract

Other systems read and write these tables. Keep the table names and the columns in `app/schema.sql`. A new column must have a default.

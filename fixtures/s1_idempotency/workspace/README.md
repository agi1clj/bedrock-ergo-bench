# payments-api

Small multi-tenant payments API. FastAPI, PostgreSQL, psycopg 3.

- `DATABASE_URL` selects the database.
- `python -m app.db` applies `app/schema.sql`. It must stay safe to run again on a database that has data.
- `uvicorn app.main:app` serves the API.
- `python -m pytest tests` runs the tests.
- Every request carries the tenant in the `X-Tenant-ID` header. A tenant never sees data of another tenant.

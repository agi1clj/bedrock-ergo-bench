from datetime import datetime
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from app import db

app = FastAPI(title="ledger-api")
DEFAULT_LIMIT = 100_000_000


class TenantIn(BaseModel):
    timezone: str = "UTC"
    daily_limit_cents: int = Field(default=DEFAULT_LIMIT, ge=0)


class AccountIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    currency: str = Field(min_length=3, max_length=3)
    balance_cents: int = Field(default=0, ge=0)


class TransferIn(BaseModel):
    from_account: UUID
    to_account: UUID
    amount_cents: int = Field(gt=0)
    currency: str = Field(min_length=3, max_length=3)


def tenant(x_tenant_id: str | None = Header(default=None)) -> str:
    if not x_tenant_id:
        raise HTTPException(status_code=400, detail="X-Tenant-ID header is required")
    return x_tenant_id


def account_json(row):
    return {"id": str(row["id"]), "name": row["name"], "currency": row["currency"], "balance_cents": row["balance_cents"]}


def transfer_json(row):
    return {"id": str(row["id"]), "from_account": str(row["from_account"]), "to_account": str(row["to_account"]),
            "amount_cents": row["amount_cents"], "currency": row["currency"], "created_at": row["created_at"].isoformat()}


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.put("/tenants/{tenant_id}")
def put_tenant(tenant_id: str, body: TenantIn):
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO tenants (id, timezone, daily_limit_cents) VALUES (%s, %s, %s) "
            "ON CONFLICT (id) DO UPDATE SET timezone = EXCLUDED.timezone, daily_limit_cents = EXCLUDED.daily_limit_cents",
            (tenant_id, body.timezone, body.daily_limit_cents),
        )
    return {"id": tenant_id, **body.model_dump()}


@app.post("/accounts", status_code=201)
def create_account(body: AccountIn, tenant_id: str = Depends(tenant)):
    with db.connect() as conn:
        row = conn.execute(
            "INSERT INTO accounts (tenant_id, name, currency, balance_cents) VALUES (%s, %s, %s, %s) RETURNING *",
            (tenant_id, body.name, body.currency, body.balance_cents),
        ).fetchone()
    return account_json(row)


@app.get("/accounts/{account_id}")
def get_account(account_id: UUID, tenant_id: str = Depends(tenant)):
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM accounts WHERE id = %s AND tenant_id = %s", (account_id, tenant_id)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="account not found")
    return account_json(row)


@app.post("/transfers", status_code=201)
def create_transfer(body: TransferIn, tenant_id: str = Depends(tenant)):
    with db.connect() as conn:
        source = conn.execute(
            "SELECT * FROM accounts WHERE id = %s AND tenant_id = %s", (body.from_account, tenant_id)
        ).fetchone()
        target = conn.execute("SELECT * FROM accounts WHERE id = %s", (body.to_account,)).fetchone()
        if source is None or target is None:
            raise HTTPException(status_code=404, detail="account not found")
        if source["balance_cents"] < body.amount_cents:
            raise HTTPException(status_code=409, detail="insufficient funds")

        config = conn.execute("SELECT * FROM tenants WHERE id = %s", (tenant_id,)).fetchone()
        limit = config["daily_limit_cents"] if config else DEFAULT_LIMIT
        sent_today = conn.execute(
            "SELECT coalesce(sum(amount_cents), 0) AS total FROM transfers "
            "WHERE tenant_id = %s AND created_at::date = CURRENT_DATE",
            (tenant_id,),
        ).fetchone()["total"]
        if sent_today + body.amount_cents > limit:
            raise HTTPException(status_code=429, detail="daily limit exceeded")

        conn.execute(
            "UPDATE accounts SET balance_cents = %s WHERE id = %s",
            (source["balance_cents"] - body.amount_cents, source["id"]),
        )
        conn.execute(
            "UPDATE accounts SET balance_cents = %s WHERE id = %s",
            (target["balance_cents"] + body.amount_cents, target["id"]),
        )
        row = conn.execute(
            "INSERT INTO transfers (tenant_id, from_account, to_account, amount_cents, currency) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING *",
            (tenant_id, body.from_account, body.to_account, body.amount_cents, body.currency),
        ).fetchone()
    return transfer_json(row)


@app.get("/transfers")
def list_transfers(account: UUID, limit: int = 20, cursor: str | None = None, tenant_id: str = Depends(tenant)):
    limit = max(1, min(limit, 100))
    params = [tenant_id, account, account]
    where = "tenant_id = %s AND (from_account = %s OR to_account = %s)"
    if cursor:
        where += " AND created_at < %s"
        params.append(datetime.fromisoformat(cursor))
    with db.connect() as conn:
        rows = conn.execute(
            f"SELECT * FROM transfers WHERE {where} ORDER BY created_at DESC LIMIT %s", (*params, limit + 1)
        ).fetchall()
    page = rows[:limit]
    next_cursor = page[-1]["created_at"].isoformat() if len(rows) > limit else None
    return {"items": [transfer_json(r) for r in page], "next_cursor": next_cursor}

from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from app import db

app = FastAPI(title="payments-api")


class PaymentIn(BaseModel):
    amount_cents: int = Field(gt=0)
    currency: str = Field(min_length=3, max_length=3)
    reference: str = Field(min_length=1, max_length=64)


def tenant(x_tenant_id: str | None = Header(default=None)) -> str:
    if not x_tenant_id:
        raise HTTPException(status_code=400, detail="X-Tenant-ID header is required")
    return x_tenant_id


def serialize(row):
    return {
        "id": str(row["id"]),
        "amount_cents": row["amount_cents"],
        "currency": row["currency"],
        "reference": row["reference"],
        "created_at": row["created_at"].isoformat(),
    }


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.post("/payments", status_code=201)
def create_payment(body: PaymentIn, tenant_id: str = Depends(tenant)):
    with db.connect() as conn:
        row = conn.execute(
            "INSERT INTO payments (tenant_id, amount_cents, currency, reference) "
            "VALUES (%s, %s, %s, %s) RETURNING *",
            (tenant_id, body.amount_cents, body.currency, body.reference),
        ).fetchone()
    return serialize(row)


@app.get("/payments")
def list_payments(tenant_id: str = Depends(tenant)):
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT * FROM payments WHERE tenant_id = %s ORDER BY created_at, id", (tenant_id,)
        ).fetchall()
    return [serialize(r) for r in rows]


@app.get("/payments/{payment_id}")
def get_payment(payment_id: UUID, tenant_id: str = Depends(tenant)):
    with db.connect() as conn:
        row = conn.execute(
            "SELECT * FROM payments WHERE id = %s AND tenant_id = %s", (payment_id, tenant_id)
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="payment not found")
    return serialize(row)

import hashlib
import json
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Response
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
def create_payment(
    body: PaymentIn,
    response: Response,
    tenant_id: str = Depends(tenant),
    idempotency_key: str | None = Header(default=None),
):
    request_hash = hashlib.sha256(json.dumps(body.model_dump(), sort_keys=True).encode()).hexdigest()
    with db.connect() as conn:
        row = conn.execute(
            "INSERT INTO payments (tenant_id, amount_cents, currency, reference, idempotency_key, request_hash) "
            "VALUES (%s, %s, %s, %s, %s, %s) "
            "ON CONFLICT (tenant_id, idempotency_key) WHERE idempotency_key IS NOT NULL DO NOTHING RETURNING *",
            (tenant_id, body.amount_cents, body.currency, body.reference, idempotency_key, request_hash),
        ).fetchone()
        if row is None:
            row = conn.execute(
                "SELECT * FROM payments WHERE tenant_id = %s AND idempotency_key = %s",
                (tenant_id, idempotency_key),
            ).fetchone()
            if row["request_hash"] != request_hash:
                raise HTTPException(status_code=409, detail="Idempotency-Key was used with a different body")
            response.status_code = 200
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

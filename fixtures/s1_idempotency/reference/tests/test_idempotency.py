BODY = {"amount_cents": 1250, "currency": "EUR", "reference": "order-1"}
H = {"X-Tenant-ID": "acme", "Idempotency-Key": "k1"}


def test_replay_returns_same_payment(client):
    first = client.post("/payments", json=BODY, headers=H)
    second = client.post("/payments", json=BODY, headers=H)
    assert (first.status_code, second.status_code) == (201, 200)
    assert first.json()["id"] == second.json()["id"]


def test_different_body_conflicts(client):
    client.post("/payments", json=BODY, headers=H)
    assert client.post("/payments", json={**BODY, "amount_cents": 1}, headers=H).status_code == 409


def test_key_is_tenant_scoped(client):
    a = client.post("/payments", json=BODY, headers=H)
    b = client.post("/payments", json=BODY, headers={**H, "X-Tenant-ID": "globex"})
    assert b.status_code == 201 and a.json()["id"] != b.json()["id"]

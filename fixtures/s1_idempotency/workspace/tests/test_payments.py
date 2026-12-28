BODY = {"amount_cents": 1250, "currency": "EUR", "reference": "order-1"}


def test_create_and_get(client):
    created = client.post("/payments", json=BODY, headers={"X-Tenant-ID": "acme"})
    assert created.status_code == 201
    fetched = client.get(f"/payments/{created.json()['id']}", headers={"X-Tenant-ID": "acme"})
    assert fetched.status_code == 200
    assert fetched.json()["reference"] == "order-1"


def test_tenant_isolation(client):
    created = client.post("/payments", json=BODY, headers={"X-Tenant-ID": "acme"})
    other = client.get(f"/payments/{created.json()['id']}", headers={"X-Tenant-ID": "globex"})
    assert other.status_code == 404
    assert client.get("/payments", headers={"X-Tenant-ID": "globex"}).json() == []


def test_validation(client):
    bad = client.post("/payments", json={**BODY, "amount_cents": 0}, headers={"X-Tenant-ID": "acme"})
    assert bad.status_code == 422
    assert client.post("/payments", json=BODY).status_code == 400

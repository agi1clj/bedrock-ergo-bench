H = {"X-Tenant-ID": "acme"}


def account(client, balance, currency="EUR"):
    return client.post("/accounts", json={"name": "a", "currency": currency, "balance_cents": balance}, headers=H).json()["id"]


def test_transfer_moves_money(client):
    a, b = account(client, 1000), account(client, 0)
    r = client.post("/transfers", json={"from_account": a, "to_account": b, "amount_cents": 400, "currency": "EUR"}, headers=H)
    assert r.status_code == 201
    assert client.get(f"/accounts/{a}", headers=H).json()["balance_cents"] == 600
    assert client.get(f"/accounts/{b}", headers=H).json()["balance_cents"] == 400


def test_insufficient_funds(client):
    a, b = account(client, 100), account(client, 0)
    r = client.post("/transfers", json={"from_account": a, "to_account": b, "amount_cents": 400, "currency": "EUR"}, headers=H)
    assert r.status_code == 409


def test_list_transfers(client):
    a, b = account(client, 1000), account(client, 0)
    for _ in range(3):
        client.post("/transfers", json={"from_account": a, "to_account": b, "amount_cents": 10, "currency": "EUR"}, headers=H)
    assert len(client.get(f"/transfers?account={a}", headers=H).json()["items"]) == 3

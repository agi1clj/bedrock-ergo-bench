H = {"X-Tenant-ID": "acme"}


def account(client, balance, currency="EUR", tenant="acme"):
    return client.post("/accounts", json={"name": "a", "currency": currency, "balance_cents": balance},
                       headers={"X-Tenant-ID": tenant}).json()["id"]


def transfer(client, a, b, amount=10, currency="EUR"):
    return client.post("/transfers", json={"from_account": a, "to_account": b, "amount_cents": amount, "currency": currency}, headers=H)


def test_currency_mismatch(client):
    assert transfer(client, account(client, 100), account(client, 0, "USD")).status_code == 422


def test_other_tenant_account(client):
    assert transfer(client, account(client, 100), account(client, 0, tenant="globex")).status_code == 404


def test_same_account(client):
    a = account(client, 100)
    assert transfer(client, a, a).status_code == 422


def test_pages_cover_all(client):
    a, b = account(client, 1000), account(client, 0)
    for _ in range(5):
        transfer(client, a, b)
    seen, cursor = [], None
    while True:
        params = {"account": a, "limit": 2, **({"cursor": cursor} if cursor else {})}
        page = client.get("/transfers", params=params, headers=H).json()
        seen += [t["id"] for t in page["items"]]
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert len(seen) == len(set(seen)) == 5

from .conftest import signup

EXPENSE = {"title": "Lunch", "amount": 12.5, "category": "Food", "spent_on": "2026-03-10", "note": ""}


def test_register_and_login(client):
    assert client.post("/api/auth/register", json={"username": "bob", "password": "longenough1"}).status_code == 201
    r = client.post("/api/auth/login", json={"username": "bob", "password": "longenough1"})
    assert r.status_code == 200 and r.json()["access_token"]


def test_duplicate_username(client):
    body = {"username": "bob", "password": "longenough1"}
    client.post("/api/auth/register", json=body)
    assert client.post("/api/auth/register", json=body).status_code == 409


def test_wrong_password(client):
    client.post("/api/auth/register", json={"username": "bob", "password": "longenough1"})
    assert client.post("/api/auth/login", json={"username": "bob", "password": "nope-nope-1"}).status_code == 401


def test_weak_password_rejected(client):
    assert client.post("/api/auth/register", json={"username": "bob", "password": "short"}).status_code == 422


def test_requires_auth(client):
    assert client.get("/api/expenses").status_code == 401
    assert client.get("/api/expenses", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_crud_flow(client, auth):
    created = client.post("/api/expenses", json=EXPENSE, headers=auth)
    assert created.status_code == 201
    eid = created.json()["id"]
    assert len(client.get("/api/expenses", headers=auth).json()) == 1
    upd = client.put(f"/api/expenses/{eid}", json={**EXPENSE, "amount": 20}, headers=auth)
    assert upd.json()["amount"] == 20
    assert client.delete(f"/api/expenses/{eid}", headers=auth).status_code == 204
    assert client.get("/api/expenses", headers=auth).json() == []


def test_validation(client, auth):
    assert client.post("/api/expenses", json={**EXPENSE, "amount": -5}, headers=auth).status_code == 422
    assert client.post("/api/expenses", json={**EXPENSE, "category": "Nope"}, headers=auth).status_code == 422
    assert client.get("/api/expenses?month=2026-13", headers=auth).status_code == 422


def test_users_cannot_touch_each_others_data(client, auth):
    eid = client.post("/api/expenses", json=EXPENSE, headers=auth).json()["id"]
    other = signup(client, "mallory", "anotherpass1")
    assert client.get("/api/expenses", headers=other).json() == []
    assert client.delete(f"/api/expenses/{eid}", headers=other).status_code == 404
    assert client.put(f"/api/expenses/{eid}", json=EXPENSE, headers=other).status_code == 404


def test_filters(client, auth):
    client.post("/api/expenses", json=EXPENSE, headers=auth)
    client.post("/api/expenses", json={**EXPENSE, "category": "Rent", "spent_on": "2026-04-01"}, headers=auth)
    assert len(client.get("/api/expenses?month=2026-03", headers=auth).json()) == 1
    assert len(client.get("/api/expenses?category=Rent", headers=auth).json()) == 1


def test_summary(client, auth):
    for amount, cat, d in [(10, "Food", "2026-03-01"), (30, "Rent", "2026-03-02"), (5, "Food", "2026-02-15")]:
        client.post("/api/expenses", json={**EXPENSE, "amount": amount, "category": cat, "spent_on": d}, headers=auth)
    s = client.get("/api/summary?month=2026-03", headers=auth).json()
    assert s["total"] == 40 and s["count"] == 2
    assert s["by_category"][0] == {"category": "Rent", "total": 30}
    assert s["trend"][-1] == {"month": "2026-03", "total": 40}
    assert s["trend"][-2] == {"month": "2026-02", "total": 5}
    assert len(s["trend"]) == 6


def test_index(client):
    assert "Expense" in client.get("/").text

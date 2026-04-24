def test_register_returns_token(client):
    resp = client.post("/auth/register", json={
        "name": "Alice", "email": "alice@example.com", "password": "secret123"
    })
    assert resp.status_code == 201
    data = resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_register_duplicate_email_returns_400(client):
    payload = {"name": "A", "email": "dup@example.com", "password": "pw"}
    client.post("/auth/register", json=payload)
    resp = client.post("/auth/register", json=payload)
    assert resp.status_code == 400


def test_login_returns_token(client):
    client.post("/auth/register", json={"name": "Bob", "email": "bob@example.com", "password": "pw123"})
    resp = client.post("/auth/login", json={"email": "bob@example.com", "password": "pw123"})
    assert resp.status_code == 200
    assert "access_token" in resp.json()


def test_login_wrong_password_returns_401(client):
    client.post("/auth/register", json={"name": "C", "email": "c@example.com", "password": "correct"})
    resp = client.post("/auth/login", json={"email": "c@example.com", "password": "wrong"})
    assert resp.status_code == 401


def test_login_unknown_email_returns_401(client):
    resp = client.post("/auth/login", json={"email": "ghost@example.com", "password": "pw"})
    assert resp.status_code == 401


def test_protected_route_without_token_returns_401(client):
    resp = client.get("/api/evidence")
    assert resp.status_code == 401

import pytest
from fastapi.testclient import TestClient

from app.api.config import settings
from app.api import db


@pytest.fixture()
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(settings, "SECRET_KEY", "test-secret-key-for-tests-only")
    db.init_db()


@pytest.fixture()
def client(tmp_db):
    from app.api.main import app
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def auth_client(client):
    client.post("/auth/register", json={"name": "Test User", "email": "test@example.com", "password": "testpass123"})
    resp = client.post("/auth/login", json={"email": "test@example.com", "password": "testpass123"})
    token = resp.json()["access_token"]
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client

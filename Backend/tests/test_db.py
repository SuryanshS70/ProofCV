import pytest
from app.api import db
from app.api.config import settings


@pytest.fixture(autouse=True)
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()


def test_create_and_fetch_user():
    user = db.create_user("Alice", "alice@example.com", "hashed_pw_placeholder")
    assert user["email"] == "alice@example.com"
    assert user["name"] == "Alice"
    assert "id" in user


def test_get_user_by_email_returns_none_for_unknown():
    assert db.get_user_by_email("nobody@example.com") is None


def test_get_user_by_email_finds_existing():
    db.create_user("Bob", "bob@example.com", "hashed")
    user = db.get_user_by_email("bob@example.com")
    assert user is not None
    assert user["name"] == "Bob"


def test_get_user_by_id():
    created = db.create_user("Carol", "carol@example.com", "hashed")
    fetched = db.get_user_by_id(created["id"])
    assert fetched["email"] == "carol@example.com"


def test_duplicate_email_raises():
    db.create_user("Dave", "dave@example.com", "hashed")
    with pytest.raises(Exception):
        db.create_user("Dave2", "dave@example.com", "hashed")


def test_save_and_list_evidence():
    user = db.create_user("Eve", "eve@example.com", "hashed")
    blob = '{"id": "ev-1", "title": "Test"}'
    saved = db.save_evidence(user["id"], "ev-1", blob)
    assert saved["id"] == "ev-1"
    items = db.list_evidence(user["id"])
    assert len(items) == 1
    assert items[0]["id"] == "ev-1"


def test_save_and_get_evidence_by_id():
    user = db.create_user("Frank", "frank@example.com", "hashed")
    blob = '{"id": "ev-2", "title": "Demo"}'
    db.save_evidence(user["id"], "ev-2", blob)
    item = db.get_evidence("ev-2", user["id"])
    assert item is not None
    assert item["id"] == "ev-2"


def test_get_evidence_wrong_user_returns_none():
    user = db.create_user("Gina", "gina@example.com", "hashed")
    db.save_evidence(user["id"], "ev-3", '{"id": "ev-3"}')
    assert db.get_evidence("ev-3", "other-user-id") is None


def test_save_and_list_roles():
    user = db.create_user("Hank", "hank@example.com", "hashed")
    blob = '{"id": "role-1", "title": "SWE Intern"}'
    saved = db.save_role(user["id"], "role-1", blob)
    assert saved["id"] == "role-1"
    roles = db.list_roles(user["id"])
    assert len(roles) == 1

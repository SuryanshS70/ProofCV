import json
import sqlite3
import uuid
from datetime import datetime, timezone

from .config import settings


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(settings.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: str | None = None) -> None:
    path = db_path or settings.DB_PATH
    with sqlite3.connect(path) as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                hashed_password TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS evidence_items (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id),
                data TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS role_targets (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id),
                data TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
        """)


# --- Users ---

def create_user(name: str, email: str, hashed_password: str) -> dict:
    uid = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    with _conn() as conn:
        conn.execute(
            "INSERT INTO users (id, name, email, hashed_password, created_at) VALUES (?,?,?,?,?)",
            (uid, name, email, hashed_password, now),
        )
    return {"id": uid, "name": name, "email": email, "hashed_password": hashed_password, "created_at": now}


def get_user_by_email(email: str) -> dict | None:
    with _conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id: str) -> dict | None:
    with _conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


# --- Evidence ---

def save_evidence(user_id: str, evidence_id: str, data_json: str) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    with _conn() as conn:
        conn.execute(
            "INSERT INTO evidence_items (id, user_id, data, created_at) VALUES (?,?,?,?)",
            (evidence_id, user_id, data_json, now),
        )
    return {"id": evidence_id, "user_id": user_id, "data": json.loads(data_json), "created_at": now}


def list_evidence(user_id: str) -> list[dict]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT id, user_id, data, created_at FROM evidence_items WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
    return [{"id": r["id"], "user_id": r["user_id"], "created_at": r["created_at"], **json.loads(r["data"])} for r in rows]


def get_evidence(evidence_id: str, user_id: str) -> dict | None:
    with _conn() as conn:
        row = conn.execute(
            "SELECT id, user_id, data, created_at FROM evidence_items WHERE id = ? AND user_id = ?",
            (evidence_id, user_id),
        ).fetchone()
    if not row:
        return None
    return {"id": row["id"], "user_id": row["user_id"], "created_at": row["created_at"], **json.loads(row["data"])}


# --- Roles ---

def save_role(user_id: str, role_id: str, data_json: str) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    with _conn() as conn:
        conn.execute(
            "INSERT INTO role_targets (id, user_id, data, created_at) VALUES (?,?,?,?)",
            (role_id, user_id, data_json, now),
        )
    return {"id": role_id, "user_id": user_id, "data": json.loads(data_json), "created_at": now}


def list_roles(user_id: str) -> list[dict]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT id, user_id, data, created_at FROM role_targets WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
    return [{"id": r["id"], "user_id": r["user_id"], "created_at": r["created_at"], **json.loads(r["data"])} for r in rows]

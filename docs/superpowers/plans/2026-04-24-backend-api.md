# Backend API Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a FastAPI REST API on top of the existing ProofCV domain library with SQLite storage, JWT auth, and GitHub + manual evidence ingestion.

**Architecture:** Flat router structure — thin routers call existing domain functions (`normalize_to_evidence`, `fetch_github_repos`) and persist results via `db.py`. Domain modules are never modified. All protected routes use a shared `get_current_user` JWT dependency.

**Tech Stack:** FastAPI, uvicorn, python-jose[cryptography], passlib[bcrypt], pydantic-settings, jinja2, httpx (test), pytest — managed via uv at project root.

---

## File Map

| Action | Path | Responsibility |
|--------|------|---------------|
| CREATE | `pyproject.toml` | uv project manifest + all deps |
| CREATE | `.env.example` | env var template |
| CREATE | `Backend/app/api/__init__.py` | package marker |
| CREATE | `Backend/app/api/config.py` | `Settings` (pydantic-settings), module-level `settings` instance |
| CREATE | `Backend/app/api/db.py` | SQLite init, CRUD helpers for users / evidence / roles |
| CREATE | `Backend/app/api/schemas.py` | All Pydantic request/response models |
| CREATE | `Backend/app/api/auth.py` | Password hashing, JWT, `/auth/register`, `/auth/login`, `get_current_user` dep |
| CREATE | `Backend/app/api/main.py` | FastAPI app, lifespan (calls `init_db`), CORS, router mounts |
| CREATE | `Backend/app/api/routers/__init__.py` | package marker |
| CREATE | `Backend/app/api/routers/evidence.py` | `/api/evidence/*` routes |
| CREATE | `Backend/app/api/routers/roles.py` | `/api/roles/*` routes |
| CREATE | `Backend/templates/cv_default.html` | Jinja2 CV template stub |
| CREATE | `Backend/tests/conftest.py` | Shared test fixtures (tmp DB, TestClient, auth helpers) |
| CREATE | `Backend/tests/test_api.py` | Integration tests for all endpoints |
| MODIFY | `Backend/conftest.py` | Add `Backend` to `sys.path` so `app.*` imports work |

---

## Task 1: Project Setup

**Files:**
- Create: `pyproject.toml`
- Create: `.env.example`
- Modify: `Backend/conftest.py`

- [ ] **Step 1: Create `pyproject.toml` at project root**

```toml
[project]
name = "proofcv"
version = "0.2.0"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115.0",
    "uvicorn[standard]>=0.30.0",
    "python-jose[cryptography]>=3.3.0",
    "passlib[bcrypt]>=1.7.4",
    "pydantic-settings>=2.5.0",
    "jinja2>=3.1.0",
]

[dependency-groups]
dev = [
    "pytest>=8.0.0",
    "httpx>=0.27.0",
]

[tool.pytest.ini_options]
testpaths = ["Backend/tests"]
pythonpath = ["Backend"]
```

- [ ] **Step 2: Create `.env.example` at project root**

```
SECRET_KEY=change-this-to-a-long-random-string
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
DB_PATH=proofcv.db
GITHUB_TOKEN=
```

- [ ] **Step 3: Update `Backend/conftest.py`**

Replace its contents so both `app.*` and legacy flat imports (`models`, `normalizer`) both work:

```python
import sys
from pathlib import Path

# app.xxx imports (used by API layer)
sys.path.insert(0, str(Path(__file__).parent))
# models / normalizer flat imports (used by existing tests)
sys.path.insert(0, str(Path(__file__).parent / "app"))
```

- [ ] **Step 4: Create uv venv and install deps**

```bash
uv venv
uv sync --dev
```

Expected: `.venv` directory created at project root.

- [ ] **Step 5: Verify existing tests still pass**

```bash
uv run pytest Backend/tests/test_normalizer.py -v
```

Expected: 85 tests pass.

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml .env.example Backend/conftest.py
git commit -m "chore: add pyproject.toml, uv venv setup, update conftest paths"
```

---

## Task 2: config.py

**Files:**
- Create: `Backend/app/api/__init__.py`
- Create: `Backend/app/api/config.py`

- [ ] **Step 1: Create package markers**

Create `Backend/app/api/__init__.py` — empty file.

- [ ] **Step 2: Create `Backend/app/api/config.py`**

```python
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    SECRET_KEY: str = "dev-secret-change-in-prod"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    DB_PATH: str = "proofcv.db"
    GITHUB_TOKEN: str = ""

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
```

- [ ] **Step 3: Verify import**

```bash
uv run python -c "from app.api.config import settings; print(settings.DB_PATH)"
```

Expected output: `proofcv.db`

- [ ] **Step 4: Commit**

```bash
git add Backend/app/api/__init__.py Backend/app/api/config.py
git commit -m "feat: add api package and config settings"
```

---

## Task 3: db.py + Tests

**Files:**
- Create: `Backend/app/api/db.py`
- Create: `Backend/tests/conftest.py` (shared fixture only — no test assertions yet)

- [ ] **Step 1: Write failing test for `init_db` and user CRUD**

Create `Backend/tests/test_db.py`:

```python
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


def test_save_and_list_evidence(tmp_path):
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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest Backend/tests/test_db.py -v
```

Expected: `ModuleNotFoundError: No module named 'app.api.db'`

- [ ] **Step 3: Create `Backend/app/api/db.py`**

```python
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
```

- [ ] **Step 4: Run db tests**

```bash
uv run pytest Backend/tests/test_db.py -v
```

Expected: all 9 tests pass.

- [ ] **Step 5: Create shared `Backend/tests/conftest.py`**

```python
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
```

- [ ] **Step 6: Commit**

```bash
git add Backend/app/api/db.py Backend/tests/test_db.py Backend/tests/conftest.py
git commit -m "feat: add db layer with sqlite init and crud helpers"
```

---

## Task 4: schemas.py

**Files:**
- Create: `Backend/app/api/schemas.py`

- [ ] **Step 1: Create `Backend/app/api/schemas.py`**

```python
from typing import Optional
from pydantic import BaseModel


class UserCreate(BaseModel):
    name: str
    email: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    created_at: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class GitHubIngestRequest(BaseModel):
    github_username: str
    include_forks: bool = False
    max_repos: int = 100


class ManualIngestRequest(BaseModel):
    title: str
    description: str
    skills: list[str] = []
    tags: list[str] = []
    impact: Optional[str] = None
    date_start: Optional[str] = None
    date_end: Optional[str] = None
    proof_type: Optional[str] = None
    proof_notes: Optional[str] = None
    source_url: Optional[str] = None


class SkillOut(BaseModel):
    id: str
    name: str
    category: str
    aliases: list[str] = []


class EvidenceOut(BaseModel):
    id: str
    user_id: str
    title: str
    description: str
    source_type: str
    source_url: Optional[str] = None
    skills: list[SkillOut] = []
    tags: list[str] = []
    date_start: Optional[str] = None
    date_end: Optional[str] = None
    impact: Optional[str] = None
    confidence_score: float
    proof_type: Optional[str] = None
    proof_notes: Optional[str] = None
    ingestion_warnings: list[str] = []

    model_config = {"extra": "ignore"}


class RoleTargetCreate(BaseModel):
    title: str
    organisation: str
    jd_raw: str
    required_skills: list[str] = []
    priority_tags: list[str] = []


class RoleTargetOut(BaseModel):
    id: str
    user_id: str
    title: str
    organisation: str
    jd_raw: Optional[str] = None
    required_skills: list[str] = []
    priority_tags: list[str] = []
    created_at: str

    model_config = {"extra": "ignore"}
```

- [ ] **Step 2: Verify import**

```bash
uv run python -c "from app.api.schemas import EvidenceOut, Token; print('ok')"
```

Expected: `ok`

- [ ] **Step 3: Commit**

```bash
git add Backend/app/api/schemas.py
git commit -m "feat: add pydantic schemas for all api endpoints"
```

---

## Task 5: auth.py + Tests

**Files:**
- Create: `Backend/app/api/auth.py`
- Create: `Backend/app/api/main.py` (skeleton — auth router only for now)
- Create: `Backend/app/api/routers/__init__.py`

- [ ] **Step 1: Write failing auth tests**

Create `Backend/tests/test_auth.py`:

```python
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
```

- [ ] **Step 2: Run to confirm failure**

```bash
uv run pytest Backend/tests/test_auth.py -v
```

Expected: all fail with connection error (main.py doesn't exist yet).

- [ ] **Step 3: Create `Backend/app/api/routers/__init__.py`** — empty file.

- [ ] **Step 4: Create `Backend/app/api/auth.py`**

```python
import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext

from .config import settings
from .db import create_user, get_user_by_email, get_user_by_id
from .schemas import LoginRequest, Token, UserCreate, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])

_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def hash_password(password: str) -> str:
    return _pwd.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return _pwd.verify(plain, hashed)


def create_access_token(user_id: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode({"sub": user_id, "exp": expire}, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


async def get_current_user(token: Annotated[str, Depends(oauth2_scheme)]) -> UserOut:
    exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        user_id: str | None = payload.get("sub")
        if not user_id:
            raise exc
    except JWTError:
        raise exc
    user = get_user_by_id(user_id)
    if not user:
        raise exc
    return UserOut(**{k: v for k, v in user.items() if k != "hashed_password"})


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
async def register(body: UserCreate):
    if get_user_by_email(body.email):
        raise HTTPException(status_code=400, detail="Email already registered")
    user = create_user(body.name, body.email, hash_password(body.password))
    return Token(access_token=create_access_token(user["id"]))


@router.post("/login", response_model=Token)
async def login(body: LoginRequest):
    user = get_user_by_email(body.email)
    if not user or not verify_password(body.password, user["hashed_password"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return Token(access_token=create_access_token(user["id"]))
```

- [ ] **Step 5: Create skeleton `Backend/app/api/main.py`** (auth only — evidence/roles added in later tasks)

```python
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .auth import router as auth_router
from .db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="ProofCV API", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
```

- [ ] **Step 6: Run auth tests**

```bash
uv run pytest Backend/tests/test_auth.py -v
```

Expected: all 6 tests pass.

- [ ] **Step 7: Commit**

```bash
git add Backend/app/api/auth.py Backend/app/api/main.py Backend/app/api/routers/__init__.py Backend/tests/test_auth.py
git commit -m "feat: add jwt auth with register and login endpoints"
```

---

## Task 6: Evidence Router + Tests

**Files:**
- Create: `Backend/app/api/routers/evidence.py`
- Modify: `Backend/app/api/main.py` (mount evidence router)

- [ ] **Step 1: Write failing evidence tests**

Create `Backend/tests/test_evidence.py`:

```python
from unittest.mock import patch


GITHUB_RAW = [
    {
        "user_id": "usr-test",
        "name": "my-repo",
        "description": "A Python web scraper that extracts data",
        "url": "https://github.com/testuser/my-repo",
        "language": "Python",
        "languages": ["Python"],
        "topics": ["python", "scraping"],
        "created_at": "2024-01-01T00:00:00Z",
        "pushed_at": "2024-06-01T00:00:00Z",
        "readme": "# My Repo\nA Python scraping tool built with requests and BeautifulSoup.",
        "commit_count": 42,
        "visibility": "public",
    }
]


def test_github_ingest_returns_evidence_list(auth_client):
    with patch("app.api.routers.evidence.fetch_github_repos", return_value=GITHUB_RAW):
        resp = auth_client.post("/api/evidence/ingest/github", json={
            "github_username": "testuser",
            "include_forks": False,
            "max_repos": 10,
        })
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 1
    assert data[0]["title"] == "my-repo"
    assert data[0]["source_type"] == "GitHub"
    assert "confidence_score" in data[0]


def test_github_ingest_requires_auth(client):
    resp = client.post("/api/evidence/ingest/github", json={"github_username": "x"})
    assert resp.status_code == 401


def test_manual_ingest_returns_evidence(auth_client):
    resp = auth_client.post("/api/evidence/ingest/manual", json={
        "title": "Built a REST API",
        "description": "Designed and implemented a REST API using Python and FastAPI serving 500 daily users with zero downtime.",
        "skills": ["Python", "REST APIs"],
        "tags": ["backend", "api"],
        "impact": "Served 500 daily users with zero downtime",
        "date_start": "2024-01-01",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "Built a REST API"
    assert data["source_type"] == "Manual"
    assert data["impact"] == "Served 500 daily users with zero downtime"


def test_manual_ingest_requires_auth(client):
    resp = client.post("/api/evidence/ingest/manual", json={"title": "x", "description": "y"})
    assert resp.status_code == 401


def test_list_evidence_empty_for_new_user(auth_client):
    resp = auth_client.get("/api/evidence")
    assert resp.status_code == 200
    assert resp.json() == []


def test_list_evidence_returns_ingested_items(auth_client):
    auth_client.post("/api/evidence/ingest/manual", json={
        "title": "My Project",
        "description": "A Python data pipeline that processed over ten thousand records and reduced manual work by thirty percent.",
    })
    resp = auth_client.get("/api/evidence")
    assert resp.status_code == 200
    assert len(resp.json()) == 1


def test_get_evidence_by_id(auth_client):
    ingest = auth_client.post("/api/evidence/ingest/manual", json={
        "title": "Item",
        "description": "A Python tool that automated report generation saving five hours per week for the team.",
    })
    ev_id = ingest.json()["id"]
    resp = auth_client.get(f"/api/evidence/{ev_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == ev_id


def test_get_evidence_not_found_returns_404(auth_client):
    resp = auth_client.get("/api/evidence/nonexistent-id")
    assert resp.status_code == 404
```

- [ ] **Step 2: Run to confirm failure**

```bash
uv run pytest Backend/tests/test_evidence.py -v
```

Expected: all fail (router not mounted).

- [ ] **Step 3: Create `Backend/app/api/routers/evidence.py`**

```python
import dataclasses
import json
import sys
from datetime import date, datetime
from enum import Enum
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from ..auth import get_current_user
from ..config import settings
from ..db import get_evidence, list_evidence, save_evidence
from ..schemas import EvidenceOut, GitHubIngestRequest, ManualIngestRequest, UserOut

sys.path.insert(0, __file__.split("app")[0] + "app")
from github_ingestor import fetch_github_repos
from models import SourceType
from normalizer import IngestionError, normalize_to_evidence

router = APIRouter(prefix="/api/evidence", tags=["evidence"])


def _serialise(obj):
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    raise TypeError(f"Not serialisable: {type(obj)}")


def _item_to_out(item) -> EvidenceOut:
    d = dataclasses.asdict(item)
    d_json = json.dumps(d, default=_serialise)
    return EvidenceOut(**json.loads(d_json))


CurrentUser = Annotated[UserOut, Depends(get_current_user)]


@router.post("/ingest/github", response_model=list[EvidenceOut])
async def ingest_github(body: GitHubIngestRequest, current_user: CurrentUser):
    token = settings.GITHUB_TOKEN or None
    try:
        raw_repos = fetch_github_repos(
            username=body.github_username,
            user_id=current_user.id,
            include_forks=body.include_forks,
            max_repos=body.max_repos,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    results = []
    for raw in raw_repos:
        try:
            item = normalize_to_evidence(raw, SourceType.GITHUB)
            item.user_id = current_user.id
            data_json = json.dumps(dataclasses.asdict(item), default=_serialise)
            save_evidence(current_user.id, item.id, data_json)
            results.append(_item_to_out(item))
        except IngestionError:
            continue

    return results


@router.post("/ingest/manual", response_model=EvidenceOut)
async def ingest_manual(body: ManualIngestRequest, current_user: CurrentUser):
    raw = {
        "user_id": current_user.id,
        "title": body.title,
        "description": body.description,
        "skills": body.skills,
        "tags": body.tags,
        "impact": body.impact,
        "date_start": body.date_start,
        "date_end": body.date_end,
        "proof_type": body.proof_type,
        "proof_notes": body.proof_notes,
        "source_url": body.source_url,
    }
    try:
        item = normalize_to_evidence(raw, SourceType.MANUAL)
    except IngestionError as exc:
        raise HTTPException(status_code=422, detail=exc.args)

    data_json = json.dumps(dataclasses.asdict(item), default=_serialise)
    save_evidence(current_user.id, item.id, data_json)
    return _item_to_out(item)


@router.get("", response_model=list[EvidenceOut])
async def list_my_evidence(current_user: CurrentUser):
    return [EvidenceOut(**item) for item in list_evidence(current_user.id)]


@router.get("/{evidence_id}", response_model=EvidenceOut)
async def get_my_evidence(evidence_id: str, current_user: CurrentUser):
    item = get_evidence(evidence_id, current_user.id)
    if not item:
        raise HTTPException(status_code=404, detail="Evidence item not found")
    return EvidenceOut(**item)
```

- [ ] **Step 4: Update `Backend/app/api/main.py`** to mount the evidence router

```python
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .auth import router as auth_router
from .db import init_db
from .routers.evidence import router as evidence_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="ProofCV API", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(evidence_router)
```

- [ ] **Step 5: Run evidence tests**

```bash
uv run pytest Backend/tests/test_evidence.py -v
```

Expected: all 8 tests pass.

- [ ] **Step 6: Run full test suite to check for regressions**

```bash
uv run pytest Backend/tests/ -v
```

Expected: all tests pass (85 normalizer + 9 db + 6 auth + 8 evidence).

- [ ] **Step 7: Commit**

```bash
git add Backend/app/api/routers/evidence.py Backend/app/api/main.py Backend/tests/test_evidence.py
git commit -m "feat: add evidence ingestion and listing endpoints"
```

---

## Task 7: Roles Router + Tests

**Files:**
- Create: `Backend/app/api/routers/roles.py`
- Modify: `Backend/app/api/main.py` (mount roles router)

- [ ] **Step 1: Write failing roles tests**

Create `Backend/tests/test_roles.py`:

```python
def test_create_role_returns_role(auth_client):
    resp = auth_client.post("/api/roles", json={
        "title": "Software Engineer Intern",
        "organisation": "Expedia",
        "jd_raw": "We need Python and REST API skills.",
        "priority_tags": ["python", "backend"],
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "Software Engineer Intern"
    assert data["organisation"] == "Expedia"
    assert "id" in data


def test_create_role_requires_auth(client):
    resp = client.post("/api/roles", json={"title": "x", "organisation": "y", "jd_raw": "z"})
    assert resp.status_code == 401


def test_list_roles_empty_for_new_user(auth_client):
    resp = auth_client.get("/api/roles")
    assert resp.status_code == 200
    assert resp.json() == []


def test_list_roles_returns_created_roles(auth_client):
    auth_client.post("/api/roles", json={
        "title": "Data Analyst",
        "organisation": "ACME",
        "jd_raw": "SQL and Python required.",
    })
    resp = auth_client.get("/api/roles")
    assert resp.status_code == 200
    assert len(resp.json()) == 1
    assert resp.json()[0]["title"] == "Data Analyst"


def test_list_roles_requires_auth(client):
    resp = client.get("/api/roles")
    assert resp.status_code == 401
```

- [ ] **Step 2: Run to confirm failure**

```bash
uv run pytest Backend/tests/test_roles.py -v
```

Expected: all fail (router not mounted).

- [ ] **Step 3: Create `Backend/app/api/routers/roles.py`**

```python
import dataclasses
import json
import sys
import uuid
from datetime import date, datetime
from enum import Enum
from typing import Annotated

from fastapi import APIRouter, Depends

from ..auth import get_current_user
from ..db import list_roles, save_role
from ..schemas import RoleTargetCreate, RoleTargetOut, UserOut

sys.path.insert(0, __file__.split("app")[0] + "app")
from models import RoleTarget

router = APIRouter(prefix="/api/roles", tags=["roles"])


def _serialise(obj):
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    raise TypeError(f"Not serialisable: {type(obj)}")


CurrentUser = Annotated[UserOut, Depends(get_current_user)]


@router.post("", response_model=RoleTargetOut, status_code=201)
async def create_role(body: RoleTargetCreate, current_user: CurrentUser):
    role = RoleTarget(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        title=body.title,
        organisation=body.organisation,
        jd_raw=body.jd_raw,
        priority_tags=body.priority_tags,
    )
    data_json = json.dumps(dataclasses.asdict(role), default=_serialise)
    save_role(current_user.id, role.id, data_json)
    return RoleTargetOut(
        id=role.id,
        user_id=role.user_id,
        title=role.title,
        organisation=role.organisation,
        jd_raw=role.jd_raw,
        required_skills=[],
        priority_tags=role.priority_tags,
        created_at=role.created_at.isoformat(),
    )


@router.get("", response_model=list[RoleTargetOut])
async def list_my_roles(current_user: CurrentUser):
    rows = list_roles(current_user.id)
    return [RoleTargetOut(**row) for row in rows]
```

- [ ] **Step 4: Update `Backend/app/api/main.py`** to mount the roles router

```python
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .auth import router as auth_router
from .db import init_db
from .routers.evidence import router as evidence_router
from .routers.roles import router as roles_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="ProofCV API", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(evidence_router)
app.include_router(roles_router)
```

- [ ] **Step 5: Run roles tests**

```bash
uv run pytest Backend/tests/test_roles.py -v
```

Expected: all 5 tests pass.

- [ ] **Step 6: Run full test suite**

```bash
uv run pytest Backend/tests/ -v
```

Expected: all tests pass (85 + 9 + 6 + 8 + 5 = 113 tests).

- [ ] **Step 7: Commit**

```bash
git add Backend/app/api/routers/roles.py Backend/app/api/main.py Backend/tests/test_roles.py
git commit -m "feat: add role target creation and listing endpoints"
```

---

## Task 8: Jinja2 Template Stub

**Files:**
- Create: `Backend/templates/cv_default.html`

- [ ] **Step 1: Create `Backend/templates/cv_default.html`**

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ user.name }} — CV</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 800px; margin: 40px auto; color: #222; }
        h1 { font-size: 2rem; margin-bottom: 0.25rem; }
        .headline { color: #555; margin-bottom: 1.5rem; }
        h2 { font-size: 1.1rem; text-transform: uppercase; letter-spacing: 0.05em; border-bottom: 1px solid #ccc; padding-bottom: 4px; margin-top: 2rem; }
        ul { padding-left: 1.2rem; }
        li { margin-bottom: 0.4rem; }
        .meta { font-size: 0.85rem; color: #666; }
        .warning { color: #b94a00; font-size: 0.8rem; }
    </style>
</head>
<body>

    {# Header #}
    <h1>{{ user.name }}</h1>
    <p class="headline">{{ user.headline }}</p>
    {% if user.email %}<p class="meta">{{ user.email }}</p>{% endif %}

    {# Skills #}
    {% if skills %}
    <h2>Skills</h2>
    <p>{{ skills | join(", ") }}</p>
    {% endif %}

    {# Experience #}
    {% if experience_items %}
    <h2>Experience</h2>
    {% for item in experience_items %}
    <div>
        <strong>{{ item.title }}</strong>
        <span class="meta"> · {{ item.date_start or "" }}{% if item.date_end %} – {{ item.date_end }}{% endif %}</span>
        <p>{{ item.description }}</p>
        {% if item.impact %}<p><em>{{ item.impact }}</em></p>{% endif %}
        {% if item.ingestion_warnings %}
        {% for w in item.ingestion_warnings %}
        <p class="warning">⚠ {{ w }}</p>
        {% endfor %}
        {% endif %}
    </div>
    {% endfor %}
    {% endif %}

    {# Projects #}
    {% if project_items %}
    <h2>Projects</h2>
    {% for item in project_items %}
    <div>
        <strong>{{ item.title }}</strong>
        {% if item.source_url %}<span class="meta"> · <a href="{{ item.source_url }}">{{ item.source_url }}</a></span>{% endif %}
        <p>{{ item.description }}</p>
    </div>
    {% endfor %}
    {% endif %}

</body>
</html>
```

- [ ] **Step 2: Commit**

```bash
git add Backend/templates/cv_default.html
git commit -m "feat: add jinja2 cv template stub"
```

---

## Task 9: Smoke Test + Final Commit

- [ ] **Step 1: Start the server**

```bash
# Windows PowerShell
$env:PYTHONPATH="Backend"; uv run uvicorn app.api.main:app --reload --port 8000

# Unix/Mac
PYTHONPATH=Backend uv run uvicorn app.api.main:app --reload --port 8000
```

Expected: `Application startup complete.`

- [ ] **Step 2: Smoke test register + login**

```bash
curl -s -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"name":"Test","email":"test@example.com","password":"pw123"}' | python -m json.tool
```

Expected: `{"access_token": "...", "token_type": "bearer"}`

- [ ] **Step 3: Smoke test manual ingest**

```bash
TOKEN="<paste access_token here>"
curl -s -X POST http://localhost:8000/api/evidence/ingest/manual \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title":"Test","description":"A Python tool that automated data extraction saving three hours per week for the team."}' | python -m json.tool
```

Expected: JSON with `id`, `confidence_score`, `source_type: "Manual"`.

- [ ] **Step 4: Run full test suite one final time**

```bash
uv run pytest Backend/tests/ -v --tb=short
```

Expected: all 113 tests pass.

- [ ] **Step 5: Update CHANGELOG.md**

In the `[Unreleased]` section, mark all items as done with ✅.

- [ ] **Step 6: Final commit**

```bash
git add -A
git commit -m "feat: complete backend api mvp - auth, evidence, roles endpoints"
```

---

## Self-Review

**Spec coverage check:**
- ✅ uv venv at project root → Task 1
- ✅ config.py with all keys → Task 2
- ✅ SQLite db layer → Task 3
- ✅ Pydantic schemas → Task 4
- ✅ JWT auth (register + login + dependency) → Task 5
- ✅ GitHub ingest endpoint → Task 6
- ✅ Manual ingest endpoint → Task 6
- ✅ Evidence list + get endpoints → Task 6
- ✅ Role create + list endpoints → Task 7
- ✅ Jinja2 template stub → Task 8
- ✅ Smoke test → Task 9

**Type consistency:** `UserOut` is defined in Task 4 (schemas.py) and used as return type in Task 5 (auth.py) and as `CurrentUser` alias in Tasks 6/7. `EvidenceOut` defined in Task 4, used in Task 6 response models. `RoleTargetOut` defined in Task 4, used in Task 7. All consistent.

**No placeholders found.**

# Backend API Design — ProofCV MVP

**Date:** 2026-04-24  
**Branch:** feat/backend-api  
**Scope:** FastAPI REST API with SQLite storage and JWT auth

---

## Decisions

| Topic | Decision |
|-------|----------|
| Framework | FastAPI + uvicorn |
| Storage | SQLite (upgrade path: PostgreSQL / vector DB) |
| Auth | JWT (python-jose + passlib/bcrypt) |
| CV rendering | Jinja2 → HTML; PDF via weasyprint (stub for now) |
| Package manager | uv, .venv at project root |
| Sources | GitHub + Manual only (LinkedIn deferred) |
| Matcher / Composer / JD Parser | Deferred to post-v0.2.0 |

---

## Architecture

Flat router structure — routers call domain functions directly, no extra service layer.

```
ProofCV/
├── pyproject.toml
├── .venv/
└── Backend/app/
    ├── models.py            # unchanged
    ├── normalizer.py        # unchanged
    ├── github_ingestor.py   # unchanged
    ├── seed_data.py         # unchanged
    └── api/
        ├── __init__.py
        ├── main.py          # app, lifespan, CORS, mounts
        ├── config.py        # Settings via pydantic-settings
        ├── auth.py          # register/login + get_current_user dep
        ├── db.py            # SQLite init + CRUD helpers
        ├── schemas.py       # all Pydantic models
        └── routers/
            ├── evidence.py
            └── roles.py
```

---

## Endpoints

### Auth
- `POST /auth/register` — body: `{name, email, password}` → `{access_token, token_type}`
- `POST /auth/login` — body: `{email, password}` → `{access_token, token_type}`

### Evidence (JWT protected)
- `POST /api/evidence/ingest/github` — body: `{github_username, include_forks?, max_repos?}` → `list[EvidenceOut]`
- `POST /api/evidence/ingest/manual` — body: manual raw input dict → `EvidenceOut`
- `GET /api/evidence` — list current user's evidence items
- `GET /api/evidence/{evidence_id}` — get single item

### Roles (JWT protected)
- `POST /api/roles` — body: `{title, organisation, jd_raw, required_skills?, priority_tags?}` → `RoleTargetOut`
- `GET /api/roles` — list current user's role targets

---

## SQLite Schema

```sql
CREATE TABLE users (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    hashed_password TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE evidence_items (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    data TEXT NOT NULL,          -- JSON-serialised EvidenceItem
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE role_targets (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    data TEXT NOT NULL,          -- JSON-serialised RoleTarget
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
```

---

## config.py Keys

```
SECRET_KEY           # JWT signing key
JWT_ALGORITHM        # HS256
ACCESS_TOKEN_EXPIRE_MINUTES  # 60
DB_PATH              # path to .sqlite file
GITHUB_TOKEN         # optional, for higher rate limits
```

---

## Error Handling

- `IngestionError` from normalizer → HTTP 422 with failure list
- Invalid JWT → HTTP 401
- Resource not found → HTTP 404
- Unknown user in GitHub fetch → HTTP 400

---

## Testing

`tests/test_api.py` using FastAPI `TestClient` + in-memory SQLite override:
- Register → login → receive token
- Authenticated GitHub ingest (mock `fetch_github_repos`)
- Authenticated manual ingest
- List evidence + roles
- 401 on unauthenticated requests

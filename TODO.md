# ProofCV — Backend API TODO

Tracks implementation tasks for `feat/backend-api`.
Check items off as PRs merge. Opened issues link to GitHub where noted.

---

## Milestone: Backend API v0.2.0

### Setup
- [ ] Initialise `pyproject.toml` with uv (`fastapi`, `uvicorn`, `python-jose[cryptography]`, `passlib[bcrypt]`, `jinja2`, `weasyprint`, `pytest`, `httpx`)
- [ ] Create `.venv` at project root via `uv venv`
- [ ] Verify `uv run pytest` resolves correctly

### Core Infrastructure
- [ ] `config.py` — `Settings` class via `pydantic-settings` (SECRET_KEY, DB_PATH, GITHUB_TOKEN, JWT_ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES)
- [ ] `db.py` — SQLite connection helper, `init_db()`, CRUD functions for users, evidence, roles
- [ ] `main.py` — FastAPI app, lifespan (calls `init_db`), CORS, router mounts

### Auth
- [ ] `auth.py` — password hashing (`passlib`), JWT creation/verification (`python-jose`)
- [ ] `POST /auth/register` — create user, return access token
- [ ] `POST /auth/login` — verify credentials, return access token
- [ ] `get_current_user` dependency (decodes JWT, loads user from DB)

### Schemas
- [ ] `schemas.py` — Pydantic models for:
  - `UserCreate`, `UserOut`, `Token`
  - `GitHubIngestRequest`, `ManualIngestRequest`, `EvidenceOut`
  - `RoleTargetCreate`, `RoleTargetOut`

### Evidence Router (`/api/evidence`)
- [ ] `POST /api/evidence/ingest/github` — call `fetch_github_repos()` → `normalize_to_evidence()` → store → return list of `EvidenceOut`
- [ ] `POST /api/evidence/ingest/manual` — call `normalize_to_evidence(MANUAL)` → store → return `EvidenceOut`
- [ ] `GET /api/evidence` — list all evidence for current user
- [ ] `GET /api/evidence/{evidence_id}` — get single evidence item

### Roles Router (`/api/roles`)
- [ ] `POST /api/roles` — create role target for current user
- [ ] `GET /api/roles` — list all role targets for current user

### CV Templates
- [ ] `templates/cv_default.html` — Jinja2 template stub (Header, Summary, Skills, Experience, Projects, Education sections)

### Tests
- [ ] `tests/test_api.py` — TestClient integration tests:
  - Auth register/login flow
  - GitHub ingest (mocked `fetch_github_repos`)
  - Manual ingest
  - Evidence listing
  - Role create/list
  - Unauthenticated request rejection (401)

---

## Backlog (post v0.2.0)

- [ ] `matcher.py` — implement `match_evidence_to_role()` per `matching_contract.md`
- [ ] `composer.py` — implement `compose_cv()` per `composition_contract.md`
- [ ] `jd_parser.py` — extract skills/tags from raw JD text
- [ ] `POST /api/matching/match` — rank evidence against a role
- [ ] `POST /api/cv/compose` — compose + render CV draft
- [ ] `GET /api/cv/{cv_id}` — retrieve rendered CV (HTML)
- [ ] `GET /api/cv/{cv_id}/download` — download as PDF (weasyprint)
- [ ] LinkedIn ingestor
- [ ] Migrate SQLite → PostgreSQL
- [ ] Explore vector DB for semantic evidence matching

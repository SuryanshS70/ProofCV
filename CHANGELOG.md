# Changelog

All notable changes to ProofCV are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
Versioning follows [Semantic Versioning](https://semver.org/).

---

## [0.2.0] — 2026-04-24 — feat/backend-api

### Added
- FastAPI application with lifespan setup and CORS middleware (`Backend/app/api/main.py`)
- `config.py` — centralised settings via pydantic-settings (SECRET_KEY, DB_PATH, GITHUB_TOKEN, JWT config)
- `db.py` — SQLite connection, table initialisation, and CRUD helpers for users, evidence, and roles
- `auth.py` — `/auth/register` and `/auth/login` endpoints with bcrypt + JWT issuance; `get_current_user` dependency
- `schemas.py` — Pydantic request/response models for all endpoints
- `routers/evidence.py` — GitHub and manual evidence ingestion + listing endpoints (`/api/evidence/*`)
- `routers/roles.py` — Role target creation and listing endpoints (`/api/roles/*`)
- `templates/cv_default.html` — default Jinja2 CV template stub
- `pyproject.toml` — uv-managed project with all dependencies (bcrypt pinned to <4.0.0 for passlib compatibility)
- 28 new integration tests across `test_db.py`, `test_auth.py`, `test_evidence.py`, `test_roles.py`
- 113 total tests passing

---

## [0.1.0] — 2026-04-24

### Added
- Domain models (`Backend/app/models.py`): `Skill`, `User`, `Project`, `EvidenceItem`, `RoleTarget`, `EvidenceMatch`, `CVSection`, `CVDraft` as pure Python dataclasses
- Ingestion normalizer (`Backend/app/normalizer.py`): `normalize_to_evidence()` for GitHub, LinkedIn, and Manual sources with confidence scoring and ingestion warnings
- GitHub ingestor (`Backend/app/github_ingestor.py`): `fetch_github_repos()` with rate-limit awareness and README extraction
- Seed data (`Backend/app/seed_data.py`): fixture user, skills, evidence items, and role targets
- 85 pytest tests covering all normalizer paths, skill inference, impact extraction, and confidence scoring
- Design contracts in `Backend/docs/`: `evidence_schema.md`, `ingestion_contract.md`, `matching_contract.md`, `composition_contract.md`, `pipeline_flow.md`
- `codebase.md`: full codebase reference document

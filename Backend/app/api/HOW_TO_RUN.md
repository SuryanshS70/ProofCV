# ProofCV Backend API — How to Run

## Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) (fast Python package manager)

### Install uv

```powershell
# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

```bash
# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
```

---

## Setup

All commands run from the **project root** (`ProofCV/`).

### 1. Create the virtual environment

```bash
uv venv
```

This creates `.venv/` at the project root. You don't need to activate it — `uv run` handles that automatically.

### 2. Install dependencies

```bash
uv sync --dev
```

This installs everything from `pyproject.toml` (FastAPI, uvicorn, passlib, etc.) plus dev deps (pytest, httpx).

### 3. Configure environment

Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
```

```env
SECRET_KEY=your-long-random-secret-key-here
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
DB_PATH=proofcv.db
GITHUB_TOKEN=ghp_your_token_here   # optional — increases GitHub rate limit from 60 to 5000 req/hr
```

> **Generate a SECRET_KEY:**
> ```bash
> uv run python -c "import secrets; print(secrets.token_hex(32))"
> ```

---

## Running the Server

### Windows (PowerShell)

```powershell
$env:PYTHONPATH="Backend"; uv run uvicorn app.api.main:app --reload --port 8000
```

### macOS / Linux

```bash
PYTHONPATH=Backend uv run uvicorn app.api.main:app --reload --port 8000
```

Server starts at **`http://127.0.0.1:8000`**.

- **Swagger UI** (interactive docs): `http://127.0.0.1:8000/docs`
- **ReDoc**: `http://127.0.0.1:8000/redoc`

---

## Running Tests

```bash
uv run pytest Backend/tests/ -v
```

Expected: **113 tests pass**.

To run a specific test file:

```bash
uv run pytest Backend/tests/test_auth.py -v
uv run pytest Backend/tests/test_evidence.py -v
```

---

## Quick API Walkthrough (PowerShell)

### 1. Register a user

```powershell
$reg = Invoke-RestMethod -Uri "http://localhost:8000/auth/register" `
  -Method Post -ContentType "application/json" `
  -Body '{"name":"Your Name","email":"you@example.com","password":"yourpassword"}'

$token = $reg.access_token
Write-Host "Token saved."
```

### 2. Login (if already registered)

```powershell
$reg = Invoke-RestMethod -Uri "http://localhost:8000/auth/login" `
  -Method Post -ContentType "application/json" `
  -Body '{"email":"you@example.com","password":"yourpassword"}'

$token = $reg.access_token
```

### 3. Ingest GitHub repos

```powershell
$headers = @{ Authorization = "Bearer $token" }

Invoke-RestMethod -Uri "http://localhost:8000/api/evidence/ingest/github" `
  -Method Post -ContentType "application/json" -Headers $headers `
  -Body '{"github_username":"your-github-username","max_repos":10}' |
  ConvertTo-Json -Depth 3
```

### 4. Add a manual evidence entry

```powershell
$body = @{
  title = "Built a REST API"
  description = "Designed and implemented a REST API using Python and FastAPI serving 500 daily users with zero downtime."
  impact = "Served 500 daily users with zero downtime"
  skills = @("Python", "REST APIs", "FastAPI")
  tags = @("backend", "api")
  date_start = "2024-01-01"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/evidence/ingest/manual" `
  -Method Post -ContentType "application/json" -Headers $headers -Body $body |
  ConvertTo-Json -Depth 3
```

### 5. List your evidence

```powershell
Invoke-RestMethod -Uri "http://localhost:8000/api/evidence" `
  -Method Get -Headers $headers | ConvertTo-Json -Depth 3
```

### 6. Create a role target

```powershell
$role = @{
  title = "SWE Intern"
  organisation = "Google"
  jd_raw = "Looking for Python, REST APIs, FastAPI, problem solving skills."
  priority_tags = @("python", "backend", "api")
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/roles" `
  -Method Post -ContentType "application/json" -Headers $headers -Body $role |
  ConvertTo-Json
```

### 7. List your roles

```powershell
Invoke-RestMethod -Uri "http://localhost:8000/api/roles" `
  -Method Get -Headers $headers | ConvertTo-Json
```

---

## uv Cheatsheet

| Command | What it does |
|---------|-------------|
| `uv venv` | Create `.venv` at current directory |
| `uv sync` | Install deps from `pyproject.toml` |
| `uv sync --dev` | Install deps + dev deps |
| `uv add <package>` | Add a new dependency |
| `uv add --dev <package>` | Add a dev-only dependency |
| `uv remove <package>` | Remove a dependency |
| `uv run <command>` | Run a command inside the venv (no activation needed) |
| `uv run pytest` | Run tests |
| `uv run python` | Open Python REPL in venv |

> **Never run `pip install` directly.** Always use `uv add` so `pyproject.toml` stays in sync.

---

## Project Structure (API layer)

```
Backend/app/api/
├── main.py        # FastAPI app entry point
├── config.py      # Settings (reads from .env)
├── auth.py        # JWT auth + register/login endpoints
├── db.py          # SQLite connection + CRUD helpers
├── schemas.py     # Pydantic request/response models
└── routers/
    ├── evidence.py  # /api/evidence/* endpoints
    └── roles.py     # /api/roles/* endpoints
```

# ProofCV

A backend system that stores your experience as structured evidence and generates tailored CV drafts for specific job applications.

---

## What it does

Most CV tools ask you to write a new CV from scratch for every job. ProofCV works differently — you build an **evidence bank** once, and the system selects and composes the most relevant entries for each role you target.

The pipeline:
1. You add experience from GitHub, LinkedIn, or manually
2. Each entry is normalised into a structured `EvidenceItem` with a confidence score
3. You paste a job description
4. The system scores every item in your bank against the role
5. The highest-ranking items are composed into a tailored CV draft

---

## Project structure

```
Backend/
  app/
    models.py            # Domain entities: User, EvidenceItem, Skill, Project, RoleTarget
    normalizer.py        # Transforms raw inputs into EvidenceItems
    github_ingestor.py   # Fetches real GitHub repos and formats them for the normalizer
    seed_data.py         # Example data for development and testing
  tests/
    test_normalizer.py   # Pytest suite for the normalizer (85 tests)
  conftest.py            # Adds Backend/app to sys.path for pytest
  docs/
    evidence_schema.md       # Core data model and entity definitions
    ingestion_contract.md    # Rules for raw input → EvidenceItem transformation
    matching_contract.md     # Rules for scoring evidence against a job description
    composition_contract.md  # Rules for composing a CV from ranked evidence
    pipeline_flow.md         # End-to-end runtime flow across all stages
```

---

## Setup

**Requirements:** Python 3.12+

No external dependencies are needed to run the core logic. pytest is required for the test suite.

```bash
pip install pytest
```

---

## Running the tests

From the `Backend/` directory:

```bash
pytest tests/test_normalizer.py -v
```

Or from the project root:

```bash
pytest Backend/tests/test_normalizer.py -v
```

Expected output: **85 passed**.

---

## Testing the ingestion engine

The GitHub ingestor fetches real repos from the GitHub API and formats them as raw inputs ready for the normalizer.

**Without a token** (60 API requests/hour — runs out fast with many repos):

```bash
cd Backend
python app/github_ingestor.py your_github_username
```

**With a token** (5000 requests/hour — recommended):

```bash
# macOS / Linux
GITHUB_TOKEN=ghp_xxxxxxxxxxxx python app/github_ingestor.py your_github_username

# Windows PowerShell
$env:GITHUB_TOKEN="ghp_xxxxxxxxxxxx"
python app/github_ingestor.py your_github_username
```

To get a token: `github.com/settings/tokens` → Generate new token (classic) → no scopes needed for public repos.

---

## Running the full pipeline end-to-end

To see the ingestor and normalizer working together, save this as `Backend/app/run_demo.py` and run it from `Backend/`:

```python
import sys
sys.path.insert(0, "app")

from github_ingestor import fetch_github_repos
from normalizer import normalize_to_evidence

repos = fetch_github_repos("your_github_username", user_id="usr-001")

for raw in repos:
    item = normalize_to_evidence(raw, "GitHub")
    print(f"{item.title}")
    print(f"  confidence : {item.confidence_score}")
    print(f"  skills     : {[s.name for s in item.skills]}")
    print(f"  impact     : {item.impact}")
    print(f"  warnings   : {item.ingestion_warnings}")
    print()
```

```bash
python app/run_demo.py
```

---

## Pipeline stages

| Stage | Function | What it does | Status |
|---|---|---|---|
| 1 | `collect_inputs` | Accepts and validates raw source data | Implemented |
| 2 | `normalize_evidence` | Transforms raw input into a canonical `EvidenceItem` | Implemented |
| 3 | `store_evidence` | Persists the item and assigns an ID | Pending |
| 4 | `parse_role_target` | Parses a job description into a structured `RoleTarget` | Pending |
| 5 | `match_evidence` | Scores and ranks all evidence against the role | Pending |
| 6 | `compose_cv` | Composes a tailored CV draft from the ranked evidence | Pending |

---

## Implemented so far

- **Data models** — all five entities as Python dataclasses with no framework dependencies. Includes `EvidenceItem.ingestion_warnings` for transparent flagging of inferred or missing fields.
- **Normalizer** — `normalize_to_evidence(raw_input, source_type)` supporting GitHub, LinkedIn, and Manual sources. Enforces strict integrity rules: no invented metrics, no invented dates, no invented impact, confidence penalties for inferred fields. Skill inference uses word-boundary regex patterns to prevent substring collisions (e.g. "go" never matches inside "django"). Impact extraction uses a two-tier system requiring either a standalone percentage/multiplier or both an outcome verb and a concrete quantity in the same sentence.
- **GitHub ingestor** — `fetch_github_repos(username)` fetches real repository data from the GitHub API including README content, language breakdown, topics, and estimated commit count. Outputs directly into the normalizer's raw input format.
- **Seed data** — three `EvidenceItem` records and two `RoleTarget` records ready for pipeline testing.

---

## Design principles

- **Evidence over assertion** — every CV bullet must trace to a field in an `EvidenceItem`. Nothing is invented.
- **Confidence is explicit** — every item carries a score reflecting how much was sourced vs inferred. That score follows the item through matching and composition.
- **Warnings, not silence** — when a field is missing or assumed (e.g. `pushed_at` absent from a GitHub payload), the item is flagged via `ingestion_warnings` rather than failing silently.
- **One responsibility per stage** — each pipeline stage has a single input contract and a single output contract. No stage does hidden work.
- **Relevance over completeness** — the matching and composition layers prefer fewer, stronger items over a full but diluted output.

---

## Docs

The `docs/` folder contains the full design contracts for every layer of the system. If you want to understand why a specific rule exists, start there.

| File | Covers |
|---|---|
| `evidence_schema.md` | Entity definitions, field types, example data |
| `ingestion_contract.md` | Per-source field mapping, confidence penalties, blocked fields |
| `matching_contract.md` | Five ranking factors, weights, worked examples |
| `composition_contract.md` | Section rules, evidence budget, bullet constraints |
| `pipeline_flow.md` | Stage-by-stage execution order, handoff contracts |

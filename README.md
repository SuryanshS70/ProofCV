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
    models.py          # Domain entities: User, EvidenceItem, Skill, Project, RoleTarget
    normalizer.py      # Transforms raw inputs into EvidenceItems
    seed_data.py       # Example data for development and testing
  tests/
    test_normalizer.py # Pytest suite for the normalizer (60 tests)
  conftest.py          # Adds Backend/app to sys.path for pytest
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

Expected output: **60 passed**.

---

## Pipeline stages

| Stage | Function | What it does |
|---|---|---|
| 1 | `collect_inputs` | Accepts and validates raw source data |
| 2 | `normalize_evidence` | Transforms raw input into a canonical `EvidenceItem` |
| 3 | `store_evidence` | Persists the item and assigns an ID |
| 4 | `parse_role_target` | Parses a job description into a structured `RoleTarget` |
| 5 | `match_evidence` | Scores and ranks all evidence against the role |
| 6 | `compose_cv` | Composes a tailored CV draft from the ranked evidence |

Stages 1–3 are implemented. Stages 4–6 are specified in `docs/` and ready to build.

---

## Implemented so far

- **Data models** — all five entities defined as Python dataclasses with no framework dependencies
- **Normalizer** — `normalize_to_evidence(raw_input, source_type)` supporting GitHub, LinkedIn, and Manual sources, with strict integrity rules: no invented metrics, no invented dates, no invented impact, confidence penalties for inferred fields
- **Seed data** — three `EvidenceItem` records and two `RoleTarget` records ready for pipeline testing

---

## Design principles

- **Evidence over assertion** — every CV bullet must trace to a field in an `EvidenceItem`. Nothing is invented.
- **Confidence is explicit** — every item carries a score reflecting how much was sourced vs inferred. That score follows the item through matching and composition.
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

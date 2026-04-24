# ProofCV Codebase Reference

## 1. Project Overview

ProofCV stores professional experience as structured, verifiable **evidence items** and generates tailored CV drafts matched to specific job descriptions. Rather than editing a static CV for each application, users maintain an evidence bank (sourced from GitHub repos, LinkedIn profiles, and manual entries) that the system ranks and composes into a role-specific draft.

The system is designed around a strict contract: no information is ever invented. Every claim in a CV draft traces directly to a source field, and every inferred field carries a confidence penalty.

---

## 2. Tech Stack

| Layer | Technology | Status |
|-------|-----------|--------|
| Language | Python 3.12+ | Active |
| Core architecture | Pure dataclasses (no ORM, no framework) | Active |
| Testing | pytest | Active |
| Web API framework | FastAPI (planned) | Pending |
| Database / persistence | Not yet chosen | Pending |
| External APIs used | GitHub REST API v3 | Active |

No external dependencies are required for the core domain logic. `pytest` is the only dev dependency.

---

## 3. Directory Map

```
ProofCV/
├── README.md                        # Project overview and quick-start
├── codebase.md                      # This file — full codebase reference
│
└── Backend/
    ├── conftest.py                  # Pytest path config (adds Backend/app to sys.path)
    │
    ├── app/                         # Core domain modules
    │   ├── models.py                # All dataclass entities and enumerations
    │   ├── normalizer.py            # Stage 2: raw input → EvidenceItem transformation
    │   ├── github_ingestor.py       # Stage 1 source: GitHub API → raw input dicts
    │   └── seed_data.py             # Dev/test fixtures (user, skills, evidence, roles)
    │
    ├── tests/
    │   └── test_normalizer.py       # 85-test pytest suite covering normalizer
    │
    └── docs/                        # Authoritative design contracts
        ├── evidence_schema.md       # Entity definitions with field specs and examples
        ├── ingestion_contract.md    # raw input → EvidenceItem rules and penalties
        ├── matching_contract.md     # Evidence ranking algorithm and scoring weights
        ├── composition_contract.md  # CV draft composition rules and section logic
        └── pipeline_flow.md        # Six-stage pipeline with handoff contracts
```

---

## 4. Domain Models

All entities live in `Backend/app/models.py` as Python dataclasses. No ORM — no framework coupling.

### Enumerations

| Enum | Values |
|------|--------|
| `SourceType` | `GITHUB`, `LINKEDIN`, `MANUAL`, `CV`, `CERTIFICATE` |
| `ProofType` | `LINK`, `SCREENSHOT`, `CERTIFICATE`, `TESTIMONIAL`, `NONE` |
| `SkillCategory` | `TECHNICAL`, `ANALYTICAL`, `LEADERSHIP`, `COMMUNICATION`, `DOMAIN` |
| `ApplicationStage` | `DRAFTING`, `APPLIED`, `INTERVIEWING`, `CLOSED` |
| `CVSectionType` | `HEADER`, `SUMMARY`, `SKILLS`, `EXPERIENCE`, `PROJECTS`, `EDUCATION` |

### Core Dataclasses

| Model | Key Fields | Purpose |
|-------|-----------|---------|
| `Skill` | `id`, `name`, `category`, `aliases: list[str]` | Reusable canonical capability |
| `User` | `id`, `name`, `email`, `headline`, `location`, `education`, `github_url`, `linkedin_url` | Person in the system |
| `Project` | `id`, `user_id`, `name`, `organisation`, `date_start`, `date_end`, `evidence_items` | Named initiative grouping evidence |
| `EvidenceItem` | `id`, `user_id`, `title`, `description`, `source_type`, `source_url`, `skills`, `tags`, `impact`, `confidence_score`, `ingestion_warnings`, `proof_type`, `proof_notes`, `date_start`, `date_end` | Central unit — one demonstrable piece of experience |
| `RoleTarget` | `id`, `user_id`, `title`, `organisation`, `jd_raw`, `required_skills`, `priority_tags`, `application_deadline`, `stage` | Job being applied to |

### Output Dataclasses

| Model | Key Fields | Purpose |
|-------|-----------|---------|
| `EvidenceMatch` | `rank`, `evidence_item`, `match_score`, `skill_overlap_score`, `keyword_overlap_score`, `recency_score`, `confidence_score`, `source_relevance_score`, `matched_skills`, `zero_match` | Ranked evidence result |
| `CVSection` | `section_type`, `content`, `evidence_ids`, `is_required` | One section of a CV draft |
| `CVDraft` | `id`, `user_id`, `role_target_id`, `sections`, `evidence_ids_used`, `warnings` | Full composed CV output |

---

## 5. Pipeline Stages

All six stages are defined in `Backend/docs/pipeline_flow.md`.

| # | Stage | Function (planned) | Input | Output | File | Status |
|---|-------|-------------------|-------|--------|------|--------|
| 1 | collect_inputs | `collect_inputs()` | Raw source data | Validated raw dicts | `github_ingestor.py` | ✅ Done |
| 2 | normalize_evidence | `normalize_to_evidence()` | Raw dict + SourceType | `EvidenceItem` | `normalizer.py` | ✅ Done |
| 3 | store_evidence | `store_evidence()` | `EvidenceItem` | Persisted + deduplicated | `storage.py` (pending) | ⏳ Pending |
| 4 | parse_role_target | `parse_role_target()` | Raw JD text | `RoleTarget` | `jd_parser.py` (pending) | ⏳ Pending |
| 5 | match_evidence | `match_evidence_to_role()` | `RoleTarget` + `list[EvidenceItem]` | `list[EvidenceMatch]` | `matcher.py` (pending) | ⏳ Pending |
| 6 | compose_cv | `compose_cv()` | `list[EvidenceMatch]` + `RoleTarget` | `CVDraft` | `composer.py` (pending) | ⏳ Pending |

---

## 6. Implemented Modules

### `Backend/app/normalizer.py` (729 lines)

The canonical transformation layer. Implements `ingestion_contract.md` exactly.

**Public API:**
```python
normalize_to_evidence(raw_input: dict, source_type: SourceType | str) -> EvidenceItem
```

**Raises:** `IngestionError(source_type, failures: list[str])` — reports all validation failures in one pass.

**Constants:**
- `CONFIDENCE_FLOOR = 0.10` — minimum confidence regardless of missing fields
- `EVIDENCE_BUDGET = 7` — max evidence items per CV draft
- `MIN_DESCRIPTION_WORDS = 30` — threshold for short-description penalty

**Source-specific normalizers:**
- `_normalize_github(raw)` — maps GitHub repo dict to EvidenceItem; impact always `None`
- `_normalize_linkedin(raw)` — maps LinkedIn entry; impact extracted verbatim if metric present
- `_normalize_manual(raw)` — maps user-provided entry; user's exact words preserved

**Confidence penalties by source (deducted from 1.0):**

| Condition | GitHub | LinkedIn | Manual |
|-----------|--------|----------|--------|
| No README / No description | −0.10 | −0.20 | — |
| Inferred skills | −0.08 | −0.10 | −0.08 |
| No impact | — | −0.08 | −0.10 |
| Missing date_start | — | −0.05 | −0.07 |
| Private repo | −0.15 | — | — |
| No commits | −0.15 | — | — |
| Missing proof | — | — | −0.05 |

**Blocked soft skills (never inferred from text):** leadership, communication, teamwork, collaboration, interpersonal, empathy, creativity, work ethic.

---

### `Backend/app/github_ingestor.py` (383 lines)

Fetches public GitHub repos and formats them as raw input dicts for the normalizer.

**Public API:**
```python
fetch_github_repos(
    username: str,
    user_id: str = "",
    include_forks: bool = False,
    max_repos: int = 100
) -> list[dict[str, Any]]
```

**Output dict shape:**
```python
{
    "user_id": str,
    "name": str,
    "description": str | None,
    "url": str,
    "language": str | None,      # primary
    "languages": list[str],      # all, ordered by usage
    "topics": list[str],
    "created_at": str,           # ISO 8601
    "pushed_at": str | None,
    "readme": str | None,
    "commit_count": int | None,
    "visibility": str,           # "public" | "private"
}
```

**Rate limits:** 60 req/hr unauthenticated; 5,000 req/hr with `GITHUB_TOKEN` env var. 0.25s delay between per-repo detail requests.

**CLI usage:**
```bash
python app/github_ingestor.py <username>
GITHUB_TOKEN=ghp_xxx python app/github_ingestor.py <username>
```

---

## 7. Contract Docs Summary

All five files in `Backend/docs/` are authoritative — implementation must match them exactly.

**`evidence_schema.md`** — Defines the canonical shape of all entities with field-level types, constraints, and worked JSON examples. The source of truth for `models.py`.

**`ingestion_contract.md`** — Specifies exactly how raw source data maps to `EvidenceItem` fields for each source type. Defines which fields can be inferred (with what penalty), which are blocked, and how `confidence_score` is calculated. Core invariant: _"A field is either sourced, inferred with a penalty, or left null. It is never invented."_

**`matching_contract.md`** — Defines the five-factor scoring algorithm for ranking evidence against a job description. Weights: skill overlap (0.35), keyword overlap (0.25), recency (0.15), confidence passthrough (0.15), source relevance (0.10). Output is a ranked `list[EvidenceMatch]` with per-factor scores exposed for transparency.

**`composition_contract.md`** — Rules for selecting and composing ranked evidence into a `CVDraft`. Defines six CV section types, which are required vs optional, how bullets are formed, and the evidence budget (max 7 items). Items below confidence 0.60 are excluded; items 0.60–0.74 appear in description only.

**`pipeline_flow.md`** — Ties all six stages into an ordered pipeline with strict handoff contracts: each stage has one responsibility, cannot reach backwards, and cannot perform hidden work from another stage.

---

## 8. API Endpoints to Build

These endpoints are derived from the pipeline contracts and do not yet exist. FastAPI is the recommended framework.

| Method | Path | Stage | Calls | Status |
|--------|------|-------|-------|--------|
| `POST` | `/api/evidence/ingest` | 1–2 | `fetch_github_repos()` + `normalize_to_evidence()` | ⏳ |
| `POST` | `/api/evidence/ingest/manual` | 2 | `normalize_to_evidence(..., MANUAL)` | ⏳ |
| `GET` | `/api/evidence/{user_id}` | — | `storage.list_evidence(user_id)` | ⏳ |
| `POST` | `/api/roles` | 4 | `parse_role_target(jd_text)` | ⏳ |
| `GET` | `/api/roles/{user_id}` | — | `storage.list_roles(user_id)` | ⏳ |
| `POST` | `/api/matching/match` | 5 | `match_evidence_to_role(role, evidence)` | ⏳ |
| `POST` | `/api/cv/compose` | 6 | `compose_cv(matches, role_target)` | ⏳ |
| `GET` | `/api/cv/{cv_id}` | — | `storage.get_cv_draft(cv_id)` | ⏳ |

**Planned file structure for API:**
```
Backend/app/
├── api/
│   ├── __init__.py
│   ├── main.py          # FastAPI app, mounts routers
│   ├── schemas.py       # Pydantic request/response models
│   └── routers/
│       ├── evidence.py  # /api/evidence/* 
│       ├── roles.py     # /api/roles/*
│       └── cv.py        # /api/cv/* + /api/matching/*
├── matcher.py           # implements matching_contract.md
├── composer.py          # implements composition_contract.md
├── jd_parser.py         # Stage 4: JD text → RoleTarget
└── storage.py           # Stage 3: persist + deduplicate
```

---

## 9. Implementation Status

### Pipeline Stages
- [x] Stage 1 — `collect_inputs` (GitHub ingestor)
- [x] Stage 2 — `normalize_evidence` (normalizer, all three source types)
- [ ] Stage 3 — `store_evidence` (persistence layer)
- [ ] Stage 4 — `parse_role_target` (JD parser)
- [ ] Stage 5 — `match_evidence` (ranking engine)
- [ ] Stage 6 — `compose_cv` (section composer)

### Infrastructure
- [ ] FastAPI app + routers
- [ ] Pydantic schemas for request/response
- [ ] Database integration
- [ ] LinkedIn ingestor (normalizer ready; fetcher not built)

### Testing
- [x] Normalizer unit tests (85 tests, all passing)
- [ ] Matcher tests
- [ ] Composer tests
- [ ] API integration tests

---

## 10. Key Design Rules (Non-Negotiable)

These rules are enforced across all contracts and must be respected in all new code:

1. **Never invent data.** No hallucinated metrics, dates, impact statements, or skill inferences beyond the defined keyword map.
2. **Impact is sourced or null.** GitHub: always `None`. LinkedIn/Manual: extracted verbatim from user-provided text only if an explicit metric exists.
3. **Soft skills are never inferred.** The eight blocked skills (leadership, communication, teamwork, collaboration, interpersonal, empathy, creativity, work ethic) cannot be inferred from text alone.
4. **Confidence floor is 0.10.** No `EvidenceItem` can have `confidence_score < 0.10` regardless of penalty accumulation.
5. **Evidence budget is 7.** A `CVDraft` uses at most 7 `EvidenceItem`s total (1–4 for Experience, 0–3 for Projects).
6. **Confidence threshold for inclusion is 0.60.** Items below 0.60 are excluded from drafts. Items 0.60–0.74 appear in description text only (no bullet points).
7. **Warn, don't silence.** Missing or inferred fields must be recorded in `ingestion_warnings` — never silently assumed.
8. **One stage, one responsibility.** No stage reaches backwards or performs hidden work belonging to another stage.
9. **Skill deduplication.** Multiple keywords mapping to the same canonical skill produce one `Skill` object, not duplicates.
10. **Score transparency.** `EvidenceMatch` exposes per-factor scores. The ranking is never a black box.

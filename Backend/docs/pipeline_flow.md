# Evidence Bank — Pipeline Flow (MVP)

---

## Overview

This document defines the exact order in which the system processes a user from raw inputs to a final CV draft. Each stage has one responsibility, one input contract, and one output contract. The output of each stage is the complete and sole input to the next.

The core invariant is:

> **No stage reaches backwards into a previous stage's inputs, and no stage does work that belongs to the next stage.**

---

## Pipeline Stages — Execution Order

```
1. collect_inputs
        ↓
2. normalize_evidence
        ↓
3. store_evidence
        ↓
4. parse_role_target
        ↓
5. match_evidence
        ↓
6. compose_cv
        ↓
   cv_draft  ✓
```

Each arrow represents a single handoff. The output of the stage above becomes the input of the stage below. No stage may skip ahead, reach back, or invoke a sibling stage.

---

## Stage Definitions

---

### Stage 1 — `collect_inputs`

**Purpose:** Accept raw source data from the user. Validate that it is structurally usable before passing it on. Do nothing else.

| | Detail |
|---|---|
| **Input** | Raw source data from the user: a GitHub repository payload, a LinkedIn experience entry, or a manual form submission. Also accepts `source_type` as a declared parameter. |
| **Output** | A validated `raw_input` object and its declared `source_type`, ready for normalisation. Rejected inputs are returned to the caller with a structured error — they do not proceed down the pipeline. |
| **Responsibility** | Receive, identify, and validate. Not transform. |

**Validation rules (minimum):**
- `source_type` must be one of `GitHub`, `LinkedIn`, `Manual`.
- Raw input must be non-empty and structurally parseable (valid JSON, non-empty text, or well-formed form payload).
- If `source_type` is `GitHub`: a repository name and at least one of `description` or `readme` must be present.
- If `source_type` is `LinkedIn`: a job title and company name must be present.
- If `source_type` is `Manual`: a title and description must be present.

**What this stage must not do:**
- Must not interpret, classify, or transform the raw input.
- Must not call any external API or enrichment service.
- Must not write to storage.

---

### Stage 2 — `normalize_evidence`

**Purpose:** Transform one validated `raw_input` into one canonical `EvidenceItem`. Apply all field mapping and confidence scoring rules defined in the ingestion contract.

| | Detail |
|---|---|
| **Input** | A validated `raw_input` object and its `source_type`, as produced by `collect_inputs`. |
| **Output** | One fully-formed `EvidenceItem` with all fields populated, inferred, or explicitly set to `null`. `confidence_score` is calculated and present. |
| **Responsibility** | Transform raw input into schema-conformant evidence. Nothing else. |

**Rules:**
- Executes `normalize_to_evidence(raw_input, source_type)` as defined in the ingestion contract.
- All field-level integrity rules from the ingestion contract apply here and nowhere else.
- Does not validate the input — that is Stage 1's job.
- Does not persist the item — that is Stage 3's job.
- Does not match or score for any role — that is Stage 5's job.

**What this stage must not do:**
- Must not write to storage.
- Must not fetch additional data from external sources to fill missing fields.
- Must not silently discard a valid item because its confidence is low. Low-confidence items pass through; they carry their score.

---

### Stage 3 — `store_evidence`

**Purpose:** Persist the normalised `EvidenceItem` to the evidence bank. Check for duplicates. Return the stored record with its assigned `id`.

| | Detail |
|---|---|
| **Input** | One `EvidenceItem` as produced by `normalize_evidence`, without a persistent `id`. |
| **Output** | The same `EvidenceItem` with a confirmed, persisted `id` and `created_at` timestamp. |
| **Responsibility** | Write to storage. Deduplicate. Assign identity. Nothing else. |

**Deduplication rule (MVP):**
- Before writing, check whether an item with the same `user_id`, `source_type`, and `source_url` already exists.
- If a match is found: return the existing record unchanged. Do not overwrite.
- If `source_url` is null (Manual entries): check for matching `user_id` + `title` + `date_start`. If matched, return existing record.
- Deduplication does not merge or update. An exact match is returned as-is.

**What this stage must not do:**
- Must not modify any field on the `EvidenceItem` during storage.
- Must not trigger matching or scoring.
- Must not fetch the full evidence bank for any other purpose — this stage touches one record.

---

### Stage 4 — `parse_role_target`

**Purpose:** Transform raw job description text into a structured `RoleTarget` with populated `required_skills[]` and `priority_tags[]`.

| | Detail |
|---|---|
| **Input** | Raw job description text (`string`) and the job title and organisation name (`string` each), as provided by the user. |
| **Output** | A fully-formed `RoleTarget` object with `required_skills[]` and `priority_tags[]` extracted from the JD text, and all other fields populated or set to null. |
| **Responsibility** | Parse and structure the role. Nothing else. |

**Extraction rules:**
- `required_skills[]` is populated by identifying skill names — technical tools, methodologies, domain terms, and explicitly stated soft skills — that appear in the JD text. Skills are matched against the canonical `Skill` library using `name` and `aliases[]`.
- `priority_tags[]` is populated from high-frequency or emphasised keywords in the JD text that do not resolve to a named Skill (e.g. "fast-paced", "cross-functional", "client-facing"). Maximum 10 tags.
- Skills inferred from JD text rather than explicitly named are valid but must be marked `inferred: true` internally — this feeds into matching weight later.
- If the JD text is too short to reliably extract skills (under 50 words): `required_skills[]` is set to `[]` and a warning is issued. The `RoleTarget` is still created.

**Integrity rules:**
- Must not add skills to `required_skills[]` that are not evidenced in the JD text. Role targets must reflect what the employer stated, not what the system assumes they want.
- Must not guess the application deadline or stage — those default to `null` and `Drafting` respectively.
- Must not reach into the evidence bank at this stage.

**What this stage must not do:**
- Must not match the role against evidence.
- Must not persist the `RoleTarget` — that happens implicitly as part of the user's profile state, outside this pipeline run.
- Must not rewrite or improve the JD text.

---

### Stage 5 — `match_evidence`

**Purpose:** Score and rank all available `EvidenceItem` records for the given `RoleTarget`. Produce an ordered list with per-factor breakdowns.

| | Detail |
|---|---|
| **Input** | One `RoleTarget` as produced by `parse_role_target`, and the full pool of `EvidenceItem` records belonging to this user from storage. |
| **Output** | An ordered list of `EvidenceMatch` objects — `ranked_evidence_items` — as defined in the matching contract. Includes all items, including those with `zero_match: true`. |
| **Responsibility** | Score and rank. Nothing else. |

**Execution:**
- Executes `match_evidence_to_role(role_target, evidence_items)` as defined in the matching contract.
- All five ranking factors are applied to every item in the pool.
- Items are sorted descending by `match_score`. Ties broken by `confidence_score`.
- No item is dropped or filtered. `zero_match` items appear at the bottom.

**What this stage must not do:**
- Must not write match results to storage (they are ephemeral per pipeline run).
- Must not modify any `EvidenceItem` record.
- Must not begin composing any CV output.
- Must not re-run normalisation or re-score confidence.

---

### Stage 6 — `compose_cv`

**Purpose:** Select evidence from the ranked list and compose a structured `cv_draft` targeted at the role.

| | Detail |
|---|---|
| **Input** | The `RoleTarget`, the `ranked_evidence_items` list from `match_evidence`, and the `user_profile`. |
| **Output** | One `cv_draft` object with all sections composed, evidence IDs logged, and any warnings recorded. |
| **Responsibility** | Compose the CV. Nothing else. |

**Execution:**
- Executes `compose_cv(role_target, ranked_evidence_items, user_profile)` as defined in the composition contract.
- Works strictly from the ranked list — does not access the evidence bank directly.
- Respects the evidence budget (max 7 items), section capacity rules, and all integrity constraints from the composition contract.
- Logs all skipped items and overrides in `cv_draft.warnings[]`.

**What this stage must not do:**
- Must not re-rank or re-score evidence.
- Must not invent content not traceable to input fields.
- Must not apply formatting, styling, or export logic — `cv_draft` is structured data, not a rendered document.
- Must not access the evidence bank directly — only the ranked list passed to it.

---

## Strict Pipeline Rules

1. **Each stage has one clear responsibility.** If a stage is doing two things, one of them belongs elsewhere.

2. **Outputs of one stage are the complete inputs of the next.** No stage fetches supplementary data that the previous stage could have provided. No stage passes partial outputs.

3. **No stage does hidden extra work.** A stage must not silently enrich, modify, persist, or discard data beyond what its contract defines. Side effects must be explicit and logged.

4. **Stages do not call each other.** The pipeline orchestrator calls each stage in order. Stages are not aware of each other.

5. **A failure at any stage halts the pipeline.** The error is returned to the orchestrator with the stage name and reason. Downstream stages do not run on partial inputs.

6. **The pipeline is stateless within a run.** Each run is independent. No stage caches outputs for use in a future run.

---

## Example End-to-End Flow

**Scenario:** A user connects their GitHub account, pastes a job description, and receives a tailored CV draft.

---

### Step 1 — `collect_inputs` (GitHub)

**What happens:** The system receives the GitHub repository payload for `companies-house-matcher` via the GitHub API. It confirms the payload is non-empty, structurally valid JSON, and contains at minimum a repository name and README.

```
Input:   GitHub API payload for "companies-house-matcher"
Output:  { raw_input: { name, description, readme, language, topics, ... },
           source_type: "GitHub" }
```

---

### Step 2 — `normalize_evidence`

**What happens:** The raw payload is transformed into a canonical `EvidenceItem`. Title is derived from the repo name. Description is taken from the README first paragraph. Skills are inferred from language and topics. `impact` is set to null — no outcome data exists in the repo. `confidence_score` is calculated as `0.89`.

```
Input:   { raw_input, source_type: "GitHub" }
Output:  EvidenceItem {
           title: "Companies House Matcher",
           description: "A CLI tool that reconciles...",
           source_type: "GitHub",
           skills: ["Python", "pandas", "Fuzzy Matching", "Data Cleaning"],
           impact: null,
           confidence_score: 0.89,
           ...
         }
```

---

### Step 3 — `store_evidence`

**What happens:** The system checks for an existing item with the same `user_id`, `source_type: GitHub`, and `source_url`. None found. The item is written to storage and returned with a confirmed `id`.

```
Input:   EvidenceItem (no id)
Output:  EvidenceItem { id: "evd-003", created_at: "2025-04-22T...", ... }
```

---

### Step 4 — `parse_role_target`

**What happens:** The user pastes the Expedia Group JD text. The system parses it and identifies required skills (Java, Python, REST APIs, Git, Agile) and priority tags (backend, api-design, collaboration, testing, fast-learner).

```
Input:   raw_jd: "Contribute to backend services, write clean and testable code...",
         title: "Software Engineering Intern",
         organisation: "Expedia Group"

Output:  RoleTarget {
           id: "role-001",
           title: "Software Engineering Intern",
           organisation: "Expedia Group",
           required_skills: ["Java", "Python", "REST APIs", "Git", "Agile"],
           priority_tags: ["backend", "api-design", "collaboration", "testing", "fast-learner"],
           stage: "Drafting",
           ...
         }
```

---

### Step 5 — `match_evidence`

**What happens:** All `EvidenceItem` records in the user's bank (now including the newly stored GitHub item) are scored against the `RoleTarget`. Five ranking factors are applied to each item. Items are sorted by `match_score`.

```
Input:   RoleTarget { role-001 },
         EvidenceItem[] — full user bank (e.g. 5 items)

Output:  ranked_evidence_items: [
           { rank: 1, evidence_item: E1, match_score: 0.488, ... },
           { rank: 2, evidence_item: E5, match_score: 0.479, ... },
           { rank: 3, evidence_item: E2, match_score: 0.438, ... },
           { rank: 4, evidence_item: E3, match_score: 0.436, ... },
           { rank: 5, evidence_item: E4, match_score: 0.205, zero_match: true }
         ]
```

---

### Step 6 — `compose_cv`

**What happens:** The composition layer works through the ranked list in order, assigns items to sections, writes bullets from evidence fields only, aggregates skills, and produces the complete `cv_draft`. E4 is excluded (zero_match). Budget: 4 of 7 items used.

```
Input:   RoleTarget { role-001 },
         ranked_evidence_items (from Stage 5),
         user_profile { name, email, headline, education }

Output:  cv_draft {
           role_target_id: "role-001",
           evidence_ids_used: ["E1", "E5", "E2", "E3"],
           evidence_budget_used: 4,
           sections: [
             { section_type: "Header",     content: "Ali Applicant ..." },
             { section_type: "Summary",    content: "Computer Science student ..." },
             { section_type: "Skills",     content: "Java · Python · REST APIs ..." },
             { section_type: "Experience", content: "Technology Intern | Sopher + Co ..." },
             { section_type: "Projects",   content: "IPOS-PU ... / Clinical Pipeline ... / Companies House Matcher ..." },
             { section_type: "Education",  content: "BSc Computer Science ..." }
           ],
           warnings: ["E4 excluded: zero_match"]
         }
```

---

### Complete Flow Summary

```
User connects GitHub
        ↓
collect_inputs       →  validated raw_input
        ↓
normalize_evidence   →  EvidenceItem (no id, confidence: 0.89)
        ↓
store_evidence       →  EvidenceItem (id: evd-003, persisted)
        ↓
User pastes JD
        ↓
parse_role_target    →  RoleTarget (required_skills, priority_tags)
        ↓
match_evidence       →  ranked_evidence_items (5 items, scored)
        ↓
compose_cv           →  cv_draft (4 items used, 6 sections, 1 warning)
        ↓
        ✓  Tailored CV draft ready
```

---

## Stage Responsibility Reference

| Stage | Takes | Produces | Must Not |
|---|---|---|---|
| `collect_inputs` | Raw source data | Validated raw input | Transform, persist, or enrich |
| `normalize_evidence` | Validated raw input | Canonical EvidenceItem | Persist, match, or fetch external data |
| `store_evidence` | EvidenceItem (no id) | EvidenceItem (persisted, with id) | Modify fields, trigger matching |
| `parse_role_target` | Raw JD text | Structured RoleTarget | Access evidence bank, match, or persist |
| `match_evidence` | RoleTarget + evidence pool | Ranked EvidenceMatch list | Persist results, compose output, modify records |
| `compose_cv` | RoleTarget + ranked list + user profile | cv_draft | Re-rank, invent content, access bank directly, render |

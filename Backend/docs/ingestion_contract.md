# Evidence Bank — Ingestion Contract (MVP)

---

## Overview

This document defines how raw source data is transformed into canonical `EvidenceItem` records. It is the authoritative reference for any ingestion layer — whether a parsing script, an LLM prompt, or a manual entry form.

The core invariant is:

> **A field is either sourced, inferred with a penalty, or left null. It is never invented.**

---

## Terminology

| Term | Meaning |
|---|---|
| **Sourced** | Value taken directly from raw input with no transformation beyond formatting |
| **Inferred** | Value derived by reasoning over raw input; must be flagged and must reduce `confidence_score` |
| **Blocked** | Field must never be populated unless the user explicitly provides the value |
| **Null** | Field is left empty and the record remains valid |

---

## Integrity Rules (Non-Negotiable)

These rules apply regardless of source type. No logic, prompt, or parser may override them.

1. **Never hallucinate metrics.** If the raw input does not contain a number, percentage, or explicit scale, the `impact` field must be left null or set to a qualitative description with a `[inferred]` flag. Do not write "improved performance by 30%" unless 30% appears in the source.

2. **Never invent dates.** If `date_start` or `date_end` cannot be parsed from the raw input, they must be set to `null`. Do not substitute the current date, estimate from context, or assume a duration.

3. **Never infer impact without an explicit signal.** An explicit signal is a measurable outcome, a direct comparison, a stated time saving, a user count, or a quoted stakeholder statement present in the raw input. The existence of a project does not imply impact.

4. **`confidence_score` must decrease for every inferred field.** Start at `1.0` and apply the penalties defined per source type below. The final score reflects how much of the record is grounded versus assumed.

5. **Skills may be inferred from content, but must be marked as inferred.** Language names, tool names, and domain terms found in raw input are valid inference targets. Soft skills (e.g. "leadership", "communication") must not be inferred unless explicitly stated in the source.

6. **A record with all Blocked fields null is still a valid EvidenceItem.** Incompleteness is preferable to fabrication.

---

## Source Type 1: GitHub

### Expected Raw Inputs

| Input | Source |
|---|---|
| Repository name | GitHub API / URL |
| Repository description | GitHub API (`description` field) |
| README content | File content (`README.md`) |
| Primary language | GitHub API (`language` field) |
| Topics / tags | GitHub API (`topics[]`) |
| `created_at` | GitHub API |
| `pushed_at` / `updated_at` | GitHub API |
| Commit messages (optional) | Git log |
| Languages breakdown (optional) | GitHub API (`/languages`) |

### Field Mapping

| EvidenceItem Field | Status | Source |
|---|---|---|
| `title` | Sourced | Repository name, formatted as a readable label |
| `description` | Sourced / Inferred | README first paragraph if present; else repo description; else null |
| `source_type` | Sourced | Fixed: `"GitHub"` |
| `source_url` | Sourced | Repository URL |
| `date_start` | Sourced | `created_at` from GitHub API |
| `date_end` | Sourced | `pushed_at` (last active date); null if still active |
| `skills[]` | Inferred | Derived from `language`, `topics[]`, README tool mentions |
| `tags[]` | Inferred | Derived from `topics[]`, language name, README keywords |
| `impact` | **Blocked** | Must not be inferred from a repository alone |
| `confidence_score` | Calculated | See penalty table below |
| `proof_type` | Sourced | Fixed: `"Link"` |
| `proof_notes` | Sourced | Null unless repo is private, in which case: `"Private repository"` |
| `project_id` | Null | Not resolvable from GitHub alone |

### Blocked Fields — GitHub

| Field | Reason |
|---|---|
| `impact` | A repository's existence does not imply outcome. Stars, forks, or deployment evidence would be required. |
| `date_start` | Must not be guessed if GitHub API returns null (e.g. private repo with no API access). |

### Confidence Score — GitHub Penalty Table

Start at `1.0`. Apply all applicable deductions.

| Condition | Penalty |
|---|---|
| No README present | −0.10 |
| Skills inferred from language/topics only (no README) | −0.08 |
| `description` taken from repo description only (no README) | −0.05 |
| Repository has no commits beyond initial | −0.15 |
| `date_end` set to `pushed_at` (activity assumed, not confirmed) | −0.03 |

---

## Source Type 2: LinkedIn

### Expected Raw Inputs

LinkedIn data arrives either via manual copy-paste of an experience entry, or via a structured export (LinkedIn's data archive JSON/CSV).

| Input | Source |
|---|---|
| Job title | Experience entry |
| Company name | Experience entry |
| Date range | Experience entry (`start`, `end` month/year) |
| Description / bullet points | Experience entry (user-written) |
| Skills listed on profile | Profile section |
| Recommendations (optional) | Profile section |
| Headline (optional) | Profile top-level |

### Field Mapping

| EvidenceItem Field | Status | Source |
|---|---|---|
| `title` | Sourced | Job title + company (e.g. "Software Intern — Sopher + Co LLP") |
| `description` | Sourced | Experience description / bullet points, concatenated as prose |
| `source_type` | Sourced | Fixed: `"LinkedIn"` |
| `source_url` | Sourced | Profile URL if available; else null |
| `date_start` | Sourced | Start month/year from experience entry |
| `date_end` | Sourced | End month/year; null if "Present" |
| `skills[]` | Inferred | Skills section of the profile, filtered to those plausibly related to this role |
| `tags[]` | Inferred | Derived from job title, company sector, and description keywords |
| `impact` | Sourced | Taken verbatim from any metric or outcome stated in the description |
| `confidence_score` | Calculated | See penalty table below |
| `proof_type` | Sourced | `"Link"` if profile URL present; else `"None"` |
| `proof_notes` | Null | Unless a recommendation references this role, in which case note it |
| `project_id` | Null | Not automatically resolvable |

### Blocked Fields — LinkedIn

| Field | Reason |
|---|---|
| `impact` | Must not be augmented. If the user wrote "improved efficiency", that is the impact. Do not add a percentage or scale that is not present. |
| `skills[]` | Must not include skills from the global LinkedIn Skills section that are unrelated to this specific experience entry. Only include skills that are directly plausible for this role. |

### Confidence Score — LinkedIn Penalty Table

Start at `1.0`. Apply all applicable deductions.

| Condition | Penalty |
|---|---|
| No description / bullet points present | −0.20 |
| Skills inferred from profile-level list, not role-specific | −0.10 |
| `impact` contains no metric — qualitative only | −0.08 |
| Date range is year-only (no month) | −0.05 |
| No `source_url` available | −0.03 |

---

## Source Type 3: Manual

### Expected Raw Inputs

The user fills a structured form or provides free text describing an experience. Manual entry is the highest-trust source because the user is the author.

| Input | Expectation |
|---|---|
| Title | Required |
| Description | Required |
| Date start | Required |
| Date end | Optional |
| Impact | Optional — user's own words |
| Skills | Optional — user-selected or typed |
| Tags | Optional |
| Proof URL | Optional |
| Proof type | Optional |
| Proof notes | Optional |

### Field Mapping

| EvidenceItem Field | Status | Source |
|---|---|---|
| `title` | Sourced | Taken directly from user input |
| `description` | Sourced | Taken directly from user input |
| `source_type` | Sourced | Fixed: `"Manual"` |
| `source_url` | Sourced | User-provided; null if not given |
| `date_start` | Sourced | User-provided; null if not given |
| `date_end` | Sourced | User-provided; null if not given |
| `skills[]` | Sourced / Inferred | Sourced if user selects; inferred from description text if not provided (with penalty) |
| `tags[]` | Sourced / Inferred | Sourced if user provides; inferred from description keywords if not |
| `impact` | Sourced | User's own words only; never modified or embellished |
| `confidence_score` | Calculated | See penalty table below |
| `proof_type` | Sourced | User-selected; null if not provided |
| `proof_notes` | Sourced | User's own text; null if not provided |

### Blocked Fields — Manual

| Field | Reason |
|---|---|
| `impact` | Must never be rewritten to sound stronger. The user's phrasing is the record. |
| `date_start` / `date_end` | Must not be estimated if the user leaves them blank. Null is correct. |

### Confidence Score — Manual Penalty Table

Start at `1.0`. Apply all applicable deductions.

| Condition | Penalty |
|---|---|
| `skills[]` inferred from description (not user-selected) | −0.08 |
| `impact` absent | −0.10 |
| No proof of any kind (`proof_type` is null) | −0.05 |
| `date_start` is null | −0.07 |
| Description is under 30 words | −0.10 |

> Manual entries start with a higher baseline trust than inferred sources, but the same penalties apply. A well-filled manual entry should score higher than a sparse GitHub repo ingestion.

---

## Canonical Function Contract

```
normalize_to_evidence(raw_input, source_type) -> EvidenceItem
```

### Inputs

| Parameter | Type | Description |
|---|---|---|
| `raw_input` | `object` | Parsed representation of the source data (repo JSON, LinkedIn export object, or form payload) |
| `source_type` | `enum` | One of: `GitHub`, `LinkedIn`, `Manual` |

### Outputs

Returns a fully-formed `EvidenceItem` object. Fields that cannot be populated are explicitly set to `null`. The function never throws on missing data — it returns a partial record.

### Behaviour Contract

1. Apply the source-specific field mapping defined above.
2. For each inferred field, attach an `_inferred: true` annotation internally before stripping it for storage (annotations are for pipeline transparency, not persisted on the record).
3. Calculate `confidence_score` by starting at `1.0` and summing applicable penalties. Floor is `0.10` — no record scores below this regardless of how many fields are missing.
4. Return the completed `EvidenceItem`. Do not filter out low-confidence records — that is the caller's decision.

### Pseudocode

```
function normalize_to_evidence(raw_input, source_type):

  item = new EvidenceItem()
  item.source_type = source_type
  score = 1.0
  inferred_fields = []

  if source_type == "GitHub":
    item.title        = format_repo_name(raw_input.name)
    item.source_url   = raw_input.url
    item.date_start   = raw_input.created_at OR null
    item.date_end     = raw_input.pushed_at OR null
    item.proof_type   = "Link"

    if raw_input.readme exists:
      item.description = extract_first_paragraph(raw_input.readme)
    else if raw_input.description exists:
      item.description = raw_input.description
      score -= 0.05
    else:
      item.description = null
      score -= 0.10

    item.skills = infer_skills_from(raw_input.language, raw_input.topics, raw_input.readme)
    item.tags   = infer_tags_from(raw_input.topics, raw_input.language)
    inferred_fields += ["skills", "tags"]
    score -= 0.08

    item.impact = null   // BLOCKED — never inferred from GitHub

  else if source_type == "LinkedIn":
    item.title       = raw_input.title + " — " + raw_input.company
    item.description = join(raw_input.bullets)
    item.source_url  = raw_input.profile_url OR null
    item.date_start  = raw_input.start_date OR null
    item.date_end    = raw_input.end_date OR null

    if raw_input.description contains metric or outcome:
      item.impact = extract_impact_verbatim(raw_input.description)
    else:
      item.impact = null
      score -= 0.08

    item.skills = filter_skills_to_role(raw_input.profile_skills, raw_input.title)
    inferred_fields += ["skills", "tags"]
    score -= 0.10

  else if source_type == "Manual":
    item.title       = raw_input.title
    item.description = raw_input.description
    item.date_start  = raw_input.date_start OR null
    item.date_end    = raw_input.date_end OR null
    item.impact      = raw_input.impact OR null
    item.proof_type  = raw_input.proof_type OR null
    item.proof_notes = raw_input.proof_notes OR null

    if raw_input.skills provided:
      item.skills = raw_input.skills
    else:
      item.skills = infer_skills_from_description(raw_input.description)
      inferred_fields += ["skills"]
      score -= 0.08

    if item.impact is null:
      score -= 0.10

  item.confidence_score = max(0.10, score)
  item.created_at = now()
  item.updated_at = now()

  return item
```

---

## Mapping Examples

---

### Example 1 — GitHub Repository → EvidenceItem

**Raw Input**

```json
{
  "name": "companies-house-matcher",
  "description": "Fuzzy matching tool for Companies House records against internal client data",
  "url": "https://github.com/ali/companies-house-matcher",
  "language": "Python",
  "topics": ["python", "fuzzy-matching", "data-cleaning", "companies-house"],
  "created_at": "2024-03-12",
  "pushed_at": "2024-07-04",
  "readme": "## Companies House Matcher\nA CLI tool that reconciles internal client records against the Companies House API using fuzzy string matching. Built with `rapidfuzz` and `pandas`. Outputs a scored match report as CSV."
}
```

**Resulting EvidenceItem**

```json
{
  "id": "evd-gh-001",
  "title": "Companies House Matcher",
  "description": "A CLI tool that reconciles internal client records against the Companies House API using fuzzy string matching. Built with rapidfuzz and pandas. Outputs a scored match report as CSV.",
  "source_type": "GitHub",
  "source_url": "https://github.com/ali/companies-house-matcher",
  "date_start": "2024-03-12",
  "date_end": "2024-07-04",
  "skills": ["Python", "Data Cleaning", "Fuzzy Matching", "pandas"],
  "tags": ["python", "data-cleaning", "companies-house", "cli"],
  "impact": null,
  "confidence_score": 0.87,
  "proof_type": "Link",
  "proof_notes": null
}
```

**Score Derivation**

| Step | Value |
|---|---|
| Base | 1.00 |
| Skills inferred from README + topics | −0.08 |
| `date_end` set to `pushed_at` | −0.03 |
| `impact` blocked (null) — no penalty applied | — |
| **Final** | **0.89** |

> `impact` is null. The repository does not state any outcome, user count, or deployment context. This is correct behaviour.

---

### Example 2 — LinkedIn Experience Entry → EvidenceItem

**Raw Input**

```json
{
  "title": "Technology Intern",
  "company": "Sopher + Co LLP",
  "start_date": "2024-06-01",
  "end_date": "2024-08-31",
  "bullets": [
    "Built a Python and SQLite data extraction pipeline to automate reconciliation of client financial records.",
    "Delivered a Streamlit dashboard used in live client engagements.",
    "Saved approximately 10 hours of analyst effort per client."
  ],
  "profile_url": "https://linkedin.com/in/ali-example",
  "profile_skills": ["Python", "SQL", "Excel", "Communication", "Teamwork", "Streamlit", "Data Analysis"]
}
```

**Resulting EvidenceItem**

```json
{
  "id": "evd-li-001",
  "title": "Technology Intern — Sopher + Co LLP",
  "description": "Built a Python and SQLite data extraction pipeline to automate reconciliation of client financial records. Delivered a Streamlit dashboard used in live client engagements. Saved approximately 10 hours of analyst effort per client.",
  "source_type": "LinkedIn",
  "source_url": "https://linkedin.com/in/ali-example",
  "date_start": "2024-06-01",
  "date_end": "2024-08-31",
  "skills": ["Python", "SQL", "Streamlit", "Data Analysis"],
  "tags": ["internship", "finance", "python", "automation", "client-facing"],
  "impact": "Saved approximately 10 hours of analyst effort per client.",
  "confidence_score": 0.87,
  "proof_type": "Link",
  "proof_notes": null
}
```

**Score Derivation**

| Step | Value |
|---|---|
| Base | 1.00 |
| Skills filtered from profile list (inferred per-role) | −0.10 |
| `impact` present with explicit metric — no penalty | — |
| Profile URL present — no penalty | — |
| **Final** | **0.90** |

> "Communication" and "Teamwork" from the profile skills list were excluded. They are not evidenced by this specific role description and soft skills must not be inferred. Only technically plausible skills were included.

---

### Example 3 — Manual User Entry → EvidenceItem

**Raw Input**

```json
{
  "title": "Led clinical data extraction pipeline for NHS MDT hackathon dataset",
  "description": "Built a regex-based extractor with optional Groq LLM gap-filling to parse structured fields from 50 unstructured NHS MDT patient records. Achieved 100% accuracy on the final evaluation dataset. Worked independently under a 24-hour time constraint.",
  "date_start": "2024-11-15",
  "date_end": "2024-11-16",
  "impact": "100% accuracy on a 50-patient NHS evaluation dataset.",
  "skills": ["Python", "Regex", "NLP", "LLM Integration", "Clinical Data"],
  "tags": ["hackathon", "nhs", "nlp", "python", "clinical-ai"],
  "proof_type": "None",
  "proof_notes": "Internal hackathon — results verified by organisers but no public artefact."
}
```

**Resulting EvidenceItem**

```json
{
  "id": "evd-mn-001",
  "title": "Led clinical data extraction pipeline for NHS MDT hackathon dataset",
  "description": "Built a regex-based extractor with optional Groq LLM gap-filling to parse structured fields from 50 unstructured NHS MDT patient records. Achieved 100% accuracy on the final evaluation dataset. Worked independently under a 24-hour time constraint.",
  "source_type": "Manual",
  "source_url": null,
  "date_start": "2024-11-15",
  "date_end": "2024-11-16",
  "skills": ["Python", "Regex", "NLP", "LLM Integration", "Clinical Data"],
  "tags": ["hackathon", "nhs", "nlp", "python", "clinical-ai"],
  "impact": "100% accuracy on a 50-patient NHS evaluation dataset.",
  "confidence_score": 0.95,
  "proof_type": "None",
  "proof_notes": "Internal hackathon — results verified by organisers but no public artefact."
}
```

**Score Derivation**

| Step | Value |
|---|---|
| Base | 1.00 |
| Skills user-provided — no penalty | — |
| `impact` present and metric-backed — no penalty | — |
| No proof URL — no `source_url` | −0.05 |
| **Final** | **0.95** |

> This is the highest-confidence example because the user provided all fields directly, including a concrete metric. The only deduction is the absence of an external proof link, which is acknowledged honestly in `proof_notes`.

---

## Field Status Reference

Quick-reference table across all three sources.

| EvidenceItem Field | GitHub | LinkedIn | Manual |
|---|---|---|---|
| `title` | Sourced | Sourced | Sourced |
| `description` | Sourced / Inferred | Sourced | Sourced |
| `source_type` | Sourced | Sourced | Sourced |
| `source_url` | Sourced | Sourced | Sourced |
| `date_start` | Sourced | Sourced | Sourced |
| `date_end` | Sourced | Sourced | Sourced |
| `skills[]` | Inferred | Inferred | Sourced / Inferred |
| `tags[]` | Inferred | Inferred | Sourced / Inferred |
| `impact` | **Blocked** | Sourced (verbatim) | Sourced (verbatim) |
| `proof_type` | Sourced | Sourced | Sourced |
| `proof_notes` | Sourced | Sourced | Sourced |
| `confidence_score` | Calculated | Calculated | Calculated |
| `project_id` | Null | Null | Null |

# Evidence Bank — Composition Contract (MVP)

---

## Overview

This document defines how a ranked list of `EvidenceItem` records is composed into a tailored `cv_draft` for a specific `RoleTarget`. The composition layer sits downstream of matching and upstream of any export or rendering layer.

The core invariant is:

> **A CV draft is a curated selection and reframing of existing evidence. It never introduces new facts, new metrics, or new claims.**

---

## Canonical Function

```
compose_cv(role_target, ranked_evidence_items, user_profile) -> cv_draft
```

### Inputs

| Parameter | Type | Description |
|---|---|---|
| `role_target` | `RoleTarget` | The job being applied to — used to tune language, section emphasis, and skill selection |
| `ranked_evidence_items` | `EvidenceMatch[]` | Ordered output from `match_evidence_to_role()` — must be used in rank order |
| `user_profile` | `User` | Name, headline, and contact fields for the Header section |

### Output

Returns a `cv_draft` object. Defined in full below.

---

## Composition Integrity Rules (Non-Negotiable)

These rules govern every composition decision. No section logic, rewrite instruction, or output template may override them.

1. **Only use ranked evidence.** The composition layer may not reach into the full evidence bank. It receives only the output of `match_evidence_to_role()`. If an item is not in the ranked list, it does not appear in the CV.

2. **Do not invent achievements.** Bullet points, impact statements, and metrics must trace directly to `EvidenceItem.impact` or `EvidenceItem.description`. If a field is null in the source item, the corresponding claim does not appear in the CV. A bullet point with no evidential basis is a fabrication.

3. **Do not repeat the same evidence across sections without necessity.** An `EvidenceItem` assigned to Experience must not also appear as a Project entry. The only permitted exception is when a single item is legitimately both (e.g. a major independent project undertaken during an employment period) — in which case one section takes the full entry and the other may reference the item's title only, with no repeated bullet points.

4. **Prioritise relevance over completeness.** A CV draft with four strong, relevant entries is better than one with seven that dilute the signal. Sections with no sufficiently scoring evidence should be omitted rather than padded with weak items.

5. **Rewrite for role fit, but keep factual meaning unchanged.** Language may be adapted to reflect the role's vocabulary (e.g. "data reconciliation tool" may become "internal data pipeline" if the JD uses that framing). The underlying fact — what was built, what the outcome was, what the scale was — must remain identical. Changing a number, removing a qualifier, or strengthening an outcome beyond its source is a fabrication.

6. **Items with `zero_match: true` must not appear in the CV draft.** They were surfaced in the matching output for diagnostic purposes only. Their presence in a CV would actively misrepresent fit.

7. **Skills listed in the CV must appear in at least one included EvidenceItem.** Do not promote skills from `RoleTarget.required_skills[]` into the CV if they are not evidenced by the selected items. Aspiration is not evidence.

8. **`confidence_score` thresholds apply at composition time.** Items below `0.60` must not be used without an explicit override from the user. Items between `0.60–0.74` may be used but must not carry impact claims in the CV — description only.

---

## Sections

### Required Sections

These must appear in every `cv_draft`.

| Section | Description |
|---|---|
| **Header** | Name, contact details, and headline. Drawn entirely from `user_profile`. |
| **Skills** | Curated list of evidenced skills most relevant to the role. |
| **Experience** | Professional roles, internships, and employment-context contributions. |

### Optional Sections

These are included only when sufficient relevant evidence exists.

| Section | Inclusion Condition |
|---|---|
| **Summary** | Included if the role is senior, competitive, or the JD explicitly signals culture/narrative fit. At MVP, include always unless the user opts out. |
| **Projects** | Included if at least one `EvidenceItem` with `source_type: GitHub` or a standalone project scores above `0.45` and is not already covered by Experience. |
| **Education** | Always included if present on `user_profile`. Not drawn from evidence items — drawn from user profile directly. |

---

## Evidence Allocation Rules

### How Many Items Per Section

| Section | Min Items | Max Items | Notes |
|---|---|---|---|
| Summary | — | — | Not evidence-driven. Synthesised from top 3 ranked items and role target. |
| Skills | — | — | Aggregated from all included evidence items. Not counted per-item. |
| Experience | 1 | 4 | Each item becomes one role block with bullet points |
| Projects | 0 | 3 | Each item becomes one project entry |
| Education | — | — | From `user_profile`, not evidence items |

### Item Assignment Priority

Work through the ranked list top to bottom. For each item:

1. If `source_type` is `LinkedIn` and the item represents an employment role → assign to **Experience**.
2. If `source_type` is `GitHub` or the item explicitly represents an independent project → assign to **Projects**.
3. If `source_type` is `Manual` → assign based on context:
   - Employment or work-placement context → **Experience**
   - Academic, personal, or side-project context → **Projects**
4. If the section it belongs to is already at max capacity → skip the item. Do not reassign it to a different section to force inclusion.
5. If `zero_match: true` → skip unconditionally.

### Evidence Budget

The total number of `EvidenceItem` records drawn into a single CV draft must not exceed **7**. This forces the composition layer to select, not aggregate.

```
total_used = experience_items + project_items
max = 7
```

---

## Section Composition Rules

---

### Header

Drawn entirely from `user_profile`. Not derived from evidence.

| Output Field | Source |
|---|---|
| Full name | `user_profile.name` |
| Email | `user_profile.email` |
| Location | `user_profile.location` (if present) |
| LinkedIn URL | `user_profile.linkedin_url` (if present) |
| GitHub URL | `user_profile.github_url` (if present) |
| Headline | Rewritten from `user_profile.headline` to reflect `role_target.title` |

The headline rewrite rule: take the user's stored headline and orient it toward the target role. Do not fabricate experience. Example: "CS student, City St George's" → "Computer Science student seeking Software Engineering internship at Expedia Group".

---

### Summary

Two to four sentences. Synthesised from the top 3 ranked evidence items and the role target. Must not introduce any claim not present in those items or in `user_profile`.

**Structure:**
1. Who the candidate is (from `user_profile.headline`).
2. What they have demonstrably done that is relevant to this role (from top-ranked evidence).
3. What they are looking for / why this role (from `role_target`, kept brief).

Do not use filler phrases: "passionate about", "team player", "hard worker", "eager to learn". These are not evidenced claims.

---

### Skills

Aggregate all `skills[]` arrays from the included experience and project items. Filter to those that appear in `role_target.required_skills[]` or `role_target.priority_tags[]`. Present the remainder as secondary.

**Structure:**
- **Primary skills:** Skills present in the role target and evidenced by at least one included item.
- **Secondary skills:** Evidenced skills not in the role target but plausibly relevant.

Do not list skills that appear only in `role_target.required_skills[]` but in none of the selected evidence items. If a skill is aspirational, it is not listed.

---

### Experience

Each item assigned to Experience becomes one block.

**Block structure:**
```
[Role Title]  |  [Organisation]  |  [date_start] – [date_end or "Present"]
- [Bullet 1: what was done, how]
- [Bullet 2: outcome or impact — only if EvidenceItem.impact is not null]
- [Bullet 3: secondary contribution — only if description supports it]
```

**Bullet rules:**
- Maximum 3 bullets per experience block.
- Minimum 1 bullet.
- Bullet 1 must always describe action and method. It is derived from `EvidenceItem.description`.
- Bullet 2 may only exist if `EvidenceItem.impact` is not null. It must quote or paraphrase the impact directly — no embellishment.
- Bullet 3 is optional. May describe a secondary contribution visible in the description. Must not be invented.
- All bullets begin with a past-tense action verb unless the role is ongoing.
- Numbers and metrics must appear exactly as they appear in the source `impact` field. They may not be rounded, scaled, or reframed to sound larger.

---

### Projects

Each item assigned to Projects becomes one block.

**Block structure:**
```
[Project Title]  |  [source_url or "Private" or ""]  |  [date_start] – [date_end]
Tech: [comma-separated skills from item]
- [Bullet 1: what was built and why]
- [Bullet 2: outcome — only if impact is not null]
```

**Rules:**
- Maximum 2 bullets per project block.
- If `source_url` is null and `proof_type` is None: omit the URL entirely. Do not write "Available on request" unless `proof_notes` states this explicitly.
- Skills listed under "Tech:" must come from `EvidenceItem.skills[]` only. Do not add skills from the role target that are not in the item.

---

### Education

Drawn from `user_profile.education[]` if present. Not evidence-driven.

**Block structure:**
```
[Degree / Qualification]  |  [Institution]  |  [Year]
[Notable achievement or grade — only if present on user_profile]
```

No bullets. No role-targeted rewriting. Education facts are stable and must not be reframed.

---

## Output Shape — `cv_draft`

| Field | Type | Description |
|---|---|---|
| `id` | `UUID` | Unique identifier for this draft |
| `user_id` | `UUID` | Owner |
| `role_target_id` | `UUID` | The role this draft was composed for |
| `created_at` | `datetime` | Composition timestamp |
| `evidence_ids_used[]` | `UUID[]` | Ordered list of EvidenceItem IDs drawn into this draft |
| `sections` | `CVSection[]` | Ordered list of composed sections — see below |
| `evidence_budget_used` | `integer` | Count of distinct evidence items used (max 7) |
| `warnings[]` | `string[]` | Any integrity flags raised during composition (e.g. "2 items skipped: confidence below threshold", "Project section omitted: no qualifying items") |

### CVSection

| Field | Type | Description |
|---|---|---|
| `section_type` | `enum` | One of: `Header`, `Summary`, `Skills`, `Experience`, `Projects`, `Education` |
| `content` | `string` | Fully composed text for this section, ready for rendering |
| `evidence_ids[]` | `UUID[]` | IDs of evidence items that contributed to this section |
| `is_required` | `boolean` | Whether this section is required or optional |

---

## Example CV Drafts

---

### Example 1 — Software Engineering Internship (Expedia Group)

**Inputs used:**
- `role_target`: Software Engineering Intern, Expedia Group
- Top ranked items (from matching_contract.md Example 1): E1, E5, E2, E3 (E4 excluded: zero_match)

**Evidence assignment:**
- E1 (IPOS-PU, GitHub private) → Projects
- E5 (Clinical pipeline, Manual) → Projects
- E2 (Sopher + Co, LinkedIn) → Experience
- E3 (Companies House Matcher, GitHub public) → Projects (3 project slots filled)

---

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Ali Applicant
ali@email.com  ·  London, UK  ·  linkedin.com/in/ali  ·  github.com/ali
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

SUMMARY
Computer Science student at City St George's, University of London (92.2% first-year
average), with practical experience building backend tools in Java and Python that have
been used in real client and team environments. Seeking a Software Engineering internship
at Expedia Group to contribute to production backend services and grow within an agile
engineering team.

SKILLS
Primary:   Java · Python · REST APIs · SQLite · Git
Secondary: Streamlit · Data Engineering · Regex · NLP · MVVM · Software Architecture

EXPERIENCE

Technology Intern  |  Sopher + Co LLP  |  Jun 2024 – Aug 2024
- Built a Python and SQLite data extraction pipeline to automate reconciliation of
  client financial records, delivered as a Streamlit dashboard.
- Saved approximately 10 hours of analyst effort per client engagement.

PROJECTS

IPOS-PU — Public Portal Subsystem  |  Private Repository  |  Oct 2024 – Apr 2025
Tech: Java, MVVM, REST APIs, Software Architecture
- Designed and built the public-facing portal in a four-subsystem distributed Java
  application, including a PaymentGatewayService HTTP API on port 8084 consumed by
  two external subsystem teams.
- Interface adopted across integration sprints with zero breaking changes.

Clinical Data Extraction Pipeline  |  Apr 2025
Tech: Python, Regex, NLP, LLM Integration
- Built a regex-based extractor with optional LLM gap-filling to parse structured
  fields from unstructured NHS MDT patient records under a 24-hour time constraint.
- Achieved 100% accuracy on a 50-patient evaluation dataset.

Companies House Matcher  |  github.com/ali/companies-house-matcher  |  Mar – Jul 2024
Tech: Python, pandas, Fuzzy Matching
- Developed a CLI tool to reconcile internal client records against the Companies
  House API using fuzzy string matching, outputting a scored match report as CSV.

EDUCATION

BSc Computer Science  |  City St George's, University of London  |  2023 – Present
First-year average: 92.2%  ·  President's International Scholarship
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

**`cv_draft` metadata:**
```json
{
  "role_target_id": "role-001",
  "evidence_ids_used": ["evd-E1", "evd-E5", "evd-E2", "evd-E3"],
  "evidence_budget_used": 4,
  "warnings": [
    "E4 (EduBridge Tutoring) excluded: zero_match for this role.",
    "E1 source_url omitted: private repository — proof_notes does not offer availability."
  ]
}
```

---

### Example 2 — Operations & Strategy Internship (Greenlight Re Innovations)

**Inputs used:**
- `role_target`: Operations & Strategy Intern, Greenlight Re Innovations
- Top ranked items (from matching_contract.md Example 2): E2, E4, E1 (E3 and E5 excluded: zero_match or below contribution threshold; E1 included as supporting project despite zero_match flag — override justified below)

**Override note:** E1 has `zero_match: true` for skill overlap but scores `0.389` overall due to recency and confidence. For a management role, the cross-team coordination context in its description does provide behavioural evidence for "cross-functional" working. This override must be logged in `warnings[]`. The item may appear in Projects only and must not carry technical skill claims as primary bullets.

**Evidence assignment:**
- E2 (Sopher + Co, LinkedIn) → Experience
- E4 (EduBridge, Manual) → Experience
- E1 (IPOS-PU, GitHub private) → Projects (coordination framing only)

---

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Ali Applicant
ali@email.com  ·  London, UK  ·  linkedin.com/in/ali
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

SUMMARY
Computer Science student at City St George's, University of London, with hands-on
experience delivering data-driven tools in a professional finance environment and
sustained client-facing work across an ongoing tutoring role. Looking to apply
structured thinking and cross-functional experience in an Operations & Strategy
internship at Greenlight Re Innovations.

SKILLS
Primary:   Data Analysis · Stakeholder Communication · Structured Thinking
Secondary: Python · SQLite · Adaptability · Presentation

EXPERIENCE

Technology Intern  |  Sopher + Co LLP  |  Jun 2024 – Aug 2024
- Designed and delivered a data pipeline automating client financial record
  reconciliation, used in live client engagements by the analyst team.
- Saved approximately 10 hours of analyst effort per client.

Tutor  |  EduBridge  |  Sep 2023 – Present
- Delivered one-to-one and small-group tuition in Mathematics and Computer Science,
  adapting explanations to different learning styles across multi-week programmes.
- Consistently re-booked across terms; multiple students achieved grade improvements.

PROJECTS

IPOS-PU — Cross-Team Software Project  |  Private Repository  |  Oct 2024 – Apr 2025
Tech: Java, Cross-Team Coordination, Interface Design
- Coordinated interface design and delivery across a four-team student software
  project, defining API contracts adopted by two dependent teams.

EDUCATION

BSc Computer Science  |  City St George's, University of London  |  2023 – Present
First-year average: 92.2%  ·  President's International Scholarship
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

**`cv_draft` metadata:**
```json
{
  "role_target_id": "role-002",
  "evidence_ids_used": ["evd-E2", "evd-E4", "evd-E1"],
  "evidence_budget_used": 3,
  "warnings": [
    "E3 (Companies House Matcher) excluded: zero_match for this role.",
    "E5 (Clinical Pipeline) excluded: zero_match for this role.",
    "E1 (IPOS-PU) included under manual override: zero_match on skills, but cross-team coordination context in description supports 'cross-functional' tag. Technical skills suppressed from primary bullets.",
    "E4 date fields null: no date range rendered for EduBridge — Start date displayed as Sep 2023 from user_profile context only."
  ]
}
```

---

## Composition Decision Summary

| Decision Point | Rule |
|---|---|
| Which items enter the CV | Top of ranked list, in order, up to budget of 7 |
| Which section an item goes to | Determined by source_type and context; not reassigned to fill gaps |
| What bullets can say | Only what description and impact fields contain |
| What skills can be listed | Only what selected items evidence |
| What the summary can claim | Only what top 3 items and user_profile contain |
| When a section is omitted | When no qualifying items exist for it |
| When an item is skipped | zero_match, confidence below 0.60, or section at capacity |
| When a metric appears | Only when it appears verbatim or near-verbatim in EvidenceItem.impact |
| When an override is allowed | Only for Project section; must be logged in warnings[] |

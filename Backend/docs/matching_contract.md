# Evidence Bank — Matching Contract (MVP)

---

## Overview

This document defines how a `RoleTarget` is matched against a pool of `EvidenceItem` records to produce a ranked shortlist. The output is the input to any downstream layer — CV generation, cover letter drafting, interview prep — but this contract covers only the matching and ranking logic itself.

The core invariant is:

> **Rank evidence by what it demonstrably proves, not by how well it is written or how plausible it sounds.**

---

## Canonical Function

```
match_evidence_to_role(role_target, evidence_items) -> ranked_evidence_items
```

### Inputs

| Parameter | Type | Description |
|---|---|---|
| `role_target` | `RoleTarget` | The job being applied to, including required skills, priority tags, and raw JD text |
| `evidence_items` | `EvidenceItem[]` | The full pool of evidence records from the user's bank |

### Output

Returns `ranked_evidence_items`: an ordered list of evidence records with their match scores and factor breakdowns. Defined in full at the end of this document.

---

## Matching Integrity Rules (Non-Negotiable)

These rules constrain every scoring decision. No factor, weight, or heuristic may override them.

1. **Do not rank by writing quality.** A well-written but vague item must score lower than a plainly-written item with concrete outcomes. Fluency is not evidence.

2. **Do not reward vague items.** An item whose `impact` is null, whose `description` is generic, or whose `skills[]` were fully inferred scores lower than one with sourced, specific content — regardless of how relevant the title sounds.

3. **Penalise low-evidence claims.** `confidence_score` is a direct input to the final rank. An item that was mostly inferred during ingestion carries that penalty forward into matching. High apparent relevance cannot compensate for low ingestion confidence.

4. **Prefer concrete, recent, high-confidence evidence.** When two items score similarly on skill and keyword overlap, recency and confidence break the tie. A recent, well-evidenced item beats an older, partially-inferred one.

5. **Never manufacture relevance.** If an item's skills and tags have zero overlap with the role, its match score is zero regardless of how senior-sounding the title is. Do not use `description` text similarity alone to justify inclusion.

6. **Scores are transparent.** Every ranked item must carry a per-factor breakdown. The final score must be derivable from its components by inspection.

---

## Ranking Factors

There are five factors. Each contributes a sub-score in a defined range. The final match score is their weighted sum.

---

### Factor 1 — Skill Overlap

**What it means:** How many of the skills demonstrated by this `EvidenceItem` match the skills required or implied by the `RoleTarget`.

**Allowed range:** `0.0 – 1.0`

**Scoring rule:**

```
skill_overlap_score = matched_skills / total_required_skills

where:
  matched_skills   = count of EvidenceItem.skills[] that appear in
                     RoleTarget.required_skills[] or their aliases[]
  total_required_skills = count of RoleTarget.required_skills[]
```

Cap at `1.0` if the item matches more skills than required (i.e. it is a superset).

**Weight in final score:** `0.35`

**Notes:**
- Skill matching uses `Skill.aliases[]` to handle synonym variation (e.g. "JS" matches "JavaScript").
- Skills that were inferred during ingestion (not sourced) contribute half their normal value to this score: each inferred skill counts as `0.5` matched skills rather than `1.0`.
- Soft skills (Leadership, Communication, etc.) match only against roles that explicitly list them in `required_skills[]`. They are never used as tiebreakers.

---

### Factor 2 — Keyword Overlap

**What it means:** How many of the `RoleTarget.priority_tags[]` appear in the `EvidenceItem`'s `tags[]`, `title`, or `description`.

**Allowed range:** `0.0 – 1.0`

**Scoring rule:**

```
keyword_overlap_score = matched_keywords / total_priority_tags

where:
  matched_keywords   = count of RoleTarget.priority_tags[] found in
                       EvidenceItem.tags[] ∪ EvidenceItem.title ∪ EvidenceItem.description
  total_priority_tags = count of RoleTarget.priority_tags[]
```

**Weight in final score:** `0.25`

**Notes:**
- Matching is case-insensitive and checks for substring presence, not exact token match (e.g. "automate" matches the tag "automation").
- Keyword matches in `tags[]` count at full value. Matches found only in `description` text count at half value (`0.5` per match) — they are less deliberately placed.
- Do not count keywords matched only in `title` as primary signal. Title matches count at `0.3` per match. A job title alone does not prove the skill was exercised.

---

### Factor 3 — Recency

**What it means:** How recent the evidence is relative to the current date. Older evidence is less likely to reflect the candidate's current capability level.

**Allowed range:** `0.0 – 1.0`

**Scoring rule:**

```
age_in_months = months between EvidenceItem.date_end (or date_start if null) and today

recency_score:
  age_in_months <= 6    →  1.00
  age_in_months <= 12   →  0.85
  age_in_months <= 24   →  0.65
  age_in_months <= 36   →  0.45
  age_in_months <= 60   →  0.25
  age_in_months >  60   →  0.10
```

If both `date_start` and `date_end` are null: recency_score = `0.20` (item exists but is undated — penalised, not zeroed).

**Weight in final score:** `0.15`

**Notes:**
- Ongoing items (`date_end` is null, `date_start` is present) are treated as if `date_end` is today. They receive the maximum applicable recency score.
- Recency is a tiebreaker signal, not a disqualifier. A highly relevant item from 3 years ago still surfaces — it just ranks behind an equally relevant recent one.

---

### Factor 4 — Evidence Confidence

**What it means:** The ingestion-time `confidence_score` of the item, carried forward directly. Reflects how much of the record was sourced versus inferred during ingestion.

**Allowed range:** `0.0 – 1.0`

**Scoring rule:**

```
confidence_factor = EvidenceItem.confidence_score
```

No transformation. The value is used as-is.

**Weight in final score:** `0.15`

**Notes:**
- This factor is the primary penalty mechanism for low-quality ingestion. An item where impact was never provided, skills were inferred, and no proof exists will have a confidence_score around `0.60–0.70`, which meaningfully suppresses its final rank.
- Do not re-derive confidence at match time. The ingestion contract owns that calculation.

---

### Factor 5 — Source Relevance

**What it means:** How credible and verifiable the source of the evidence is in the context of this specific role type.

**Allowed range:** `0.0 – 1.0`

**Scoring rule:**

```
Base scores by source_type:
  GitHub    →  0.85
  LinkedIn  →  0.75
  Manual    →  0.65

Adjustments:
  + 0.10  if proof_type is not null and not "None"
  − 0.10  if proof_type is "None" and source_type is "Manual"
  + 0.05  if source_url is present
  − 0.15  if proof_notes contains "private" or "not available"

Floor at 0.10. Cap at 1.0.
```

**Weight in final score:** `0.10`

**Notes:**
- Source relevance is the lowest-weighted factor deliberately. A manual entry with strong proof beats a GitHub repo with a vague README.
- Private repositories are penalised because they cannot be independently verified by a recruiter. The penalty is mild — the code still exists — but it is not equivalent to a public link.
- For management and non-technical roles, `LinkedIn` and `Manual` entries are more credible source types than GitHub. This contract does not adjust base scores by role type at MVP — that is a future enrichment.

---

## Final Score Calculation

```
match_score = (skill_overlap_score   × 0.35)
            + (keyword_overlap_score × 0.25)
            + (recency_score         × 0.15)
            + (confidence_factor     × 0.15)
            + (source_relevance      × 0.10)
```

**Range:** `0.0 – 1.0`

Items are sorted descending by `match_score`. In the case of a tie (within `0.01`), the item with the higher `confidence_score` ranks first.

---

## Output Shape — `ranked_evidence_items`

Each entry in the returned list is an `EvidenceMatch` object.

| Field | Type | Description |
|---|---|---|
| `rank` | `integer` | Position in the ranked list, 1-indexed |
| `evidence_item` | `EvidenceItem` | The full evidence record |
| `match_score` | `float (0.0–1.0)` | Final weighted score |
| `skill_overlap_score` | `float (0.0–1.0)` | Raw score for Factor 1 |
| `keyword_overlap_score` | `float (0.0–1.0)` | Raw score for Factor 2 |
| `recency_score` | `float (0.0–1.0)` | Raw score for Factor 3 |
| `confidence_factor` | `float (0.0–1.0)` | Raw score for Factor 4 (passthrough) |
| `source_relevance` | `float (0.0–1.0)` | Raw score for Factor 5 |
| `matched_skills[]` | `string[]` | Skills from this item that matched the role |
| `matched_keywords[]` | `string[]` | Tags/keywords from this item that matched the role |
| `zero_match` | `boolean` | True if skill and keyword overlap are both 0.0 — item is included for transparency but should not be used |

Items where `zero_match` is `true` are included in the output at the bottom of the list. They are not silently dropped, so the caller can inspect what failed to match and why.

---

## Worked Examples

---

### Example 1 — Software Engineering Internship

**RoleTarget**

```json
{
  "title": "Software Engineering Intern",
  "organisation": "Expedia Group",
  "required_skills": ["Java", "Python", "REST APIs", "Git", "Agile", "Problem Solving"],
  "priority_tags": ["backend", "api-design", "collaboration", "agile", "testing", "fast-learner"],
  "jd_raw": "Contribute to backend services, write clean and testable code, participate in code reviews, and collaborate in an agile environment."
}
```

**Evidence Pool (5 items)**

| ID | Title | Skills | Tags | Impact | Confidence | Source | date_end |
|---|---|---|---|---|---|---|---|
| E1 | Architected IPOS-PU subsystem | Java, MVVM, REST APIs, Software Architecture | java, api-design, architecture, team-project | Interface adopted with zero breaking changes | 0.88 | GitHub (private) | 2025-04-30 |
| E2 | Built client data pipeline at Sopher + Co | Python, SQLite, Streamlit, Data Engineering | python, automation, finance, client-facing | Saved ~10 hrs analyst effort per client | 0.90 | LinkedIn | 2024-08-31 |
| E3 | Companies House Matcher (CLI tool) | Python, Data Cleaning, Fuzzy Matching, pandas | python, data-cleaning, cli | null | 0.89 | GitHub (public) | 2024-07-04 |
| E4 | Tutored students at EduBridge | Teaching, Communication, Adaptability | tutoring, education, communication | Consistent re-bookings across terms | 0.80 | Manual | null |
| E5 | Clinical data extraction pipeline | Python, Regex, NLP, LLM Integration | hackathon, nlp, python, clinical-ai | 100% accuracy on 50-patient dataset | 0.95 | Manual (no proof) | 2024-11-16 |

---

**Scoring Breakdown**

#### E1 — IPOS-PU Subsystem

| Factor | Calculation | Score |
|---|---|---|
| Skill Overlap | Matched: Java ✓, REST APIs ✓ = 2/6 | 0.33 |
| Keyword Overlap | tags: api-design ✓, team-project → "collaboration" partial; description: agile not found = 1/6 full + 0 | 0.17 |
| Recency | date_end 2025-04-30 → ~0 months | 1.00 |
| Confidence | 0.88 | 0.88 |
| Source Relevance | GitHub (0.85) − 0.15 private = 0.70 | 0.70 |
| **match_score** | (0.33×0.35)+(0.17×0.25)+(1.00×0.15)+(0.88×0.15)+(0.70×0.10) | **0.488** |

#### E2 — Sopher + Co Pipeline

| Factor | Calculation | Score |
|---|---|---|
| Skill Overlap | Matched: Python ✓ = 1/6; no Java, REST APIs, Git, Agile direct match | 0.17 |
| Keyword Overlap | tags: automation → partial, client-facing = 0/6 exact; "backend" not present | 0.08 |
| Recency | date_end 2024-08-31 → ~8 months | 0.85 |
| Confidence | 0.90 | 0.90 |
| Source Relevance | LinkedIn (0.75) + proof (link) +0.10 + URL +0.05 = 0.90 | 0.90 |
| **match_score** | (0.17×0.35)+(0.08×0.25)+(0.85×0.15)+(0.90×0.15)+(0.90×0.10) | **0.438** |

#### E3 — Companies House Matcher

| Factor | Calculation | Score |
|---|---|---|
| Skill Overlap | Matched: Python ✓ = 1/6 | 0.17 |
| Keyword Overlap | tags: python ✓, data-cleaning = 0 role tags matched; cli = 0 = 1 partial | 0.08 |
| Recency | date_end 2024-07-04 → ~9.5 months | 0.85 |
| Confidence | 0.89 | 0.89 |
| Source Relevance | GitHub (0.85) + public URL +0.05 = 0.90 | 0.90 |
| **match_score** | (0.17×0.35)+(0.08×0.25)+(0.85×0.15)+(0.89×0.15)+(0.90×0.10) | **0.436** |

#### E4 — EduBridge Tutoring

| Factor | Calculation | Score |
|---|---|---|
| Skill Overlap | Matched: none of the 6 required skills | 0.00 |
| Keyword Overlap | tags: communication = 0 role tags; education = 0 = none matched | 0.00 |
| Recency | date_end null, date_start null → 0.20 | 0.20 |
| Confidence | 0.80 | 0.80 |
| Source Relevance | Manual (0.65) − 0.10 (no proof) = 0.55 | 0.55 |
| **match_score** | (0.00×0.35)+(0.00×0.25)+(0.20×0.15)+(0.80×0.15)+(0.55×0.10) | **0.205** |
| **zero_match** | true — skill and keyword overlap both 0.0 | — |

#### E5 — Clinical Data Pipeline

| Factor | Calculation | Score |
|---|---|---|
| Skill Overlap | Matched: Python ✓ = 1/6 | 0.17 |
| Keyword Overlap | tags: python ✓, nlp = 0 role tags = 1/6 | 0.17 |
| Recency | date_end 2024-11-16 → ~5 months | 1.00 |
| Confidence | 0.95 | 0.95 |
| Source Relevance | Manual (0.65) − 0.10 no proof = 0.55 | 0.55 |
| **match_score** | (0.17×0.35)+(0.17×0.25)+(1.00×0.15)+(0.95×0.15)+(0.55×0.10) | **0.479** |

---

**Final Ranked Output — Software Internship**

| Rank | Evidence Item | match_score | Key Signal |
|---|---|---|---|
| 1 | E1 — IPOS-PU Subsystem | **0.488** | Java + REST APIs direct match; recent; strong architecture evidence |
| 2 | E5 — Clinical Data Pipeline | **0.479** | Highest confidence in pool; very recent; Python match; concrete metric |
| 3 | E2 — Sopher + Co Pipeline | **0.438** | Strong confidence + best source score; real-world delivery; Python match |
| 4 | E3 — Companies House Matcher | **0.436** | Public GitHub proof; Python match; no impact suppresses score |
| 5 | E4 — EduBridge Tutoring | **0.205** | zero_match: true — no skill or keyword overlap with this role |

> **Interpretation:** E1 and E5 are the priority items. E4 is surfaced with `zero_match: true` — it should not be used for this application, but its presence in the output makes the gap visible to the user.

---

### Example 2 — Management / Operations Internship

**RoleTarget**

```json
{
  "title": "Operations & Strategy Intern",
  "organisation": "Greenlight Re Innovations",
  "required_skills": ["Stakeholder Communication", "Structured Thinking", "Data Analysis", "Business Analysis", "Initiative", "Presentation"],
  "priority_tags": ["strategy", "stakeholder", "cross-functional", "reporting", "initiative", "communication"],
  "jd_raw": "Support business analysis, process improvement, and stakeholder reporting. Work cross-functionally and contribute to strategic planning cycles."
}
```

**Evidence Pool (5 items — same bank, different role)**

| ID | Title | Skills | Tags | Impact | Confidence | Source | date_end |
|---|---|---|---|---|---|---|---|
| E1 | Architected IPOS-PU subsystem | Java, MVVM, REST APIs, Software Architecture | java, api-design, architecture, team-project | Interface adopted with zero breaking changes | 0.88 | GitHub (private) | 2025-04-30 |
| E2 | Built client data pipeline at Sopher + Co | Python, SQLite, Streamlit, Data Engineering | python, automation, finance, client-facing | Saved ~10 hrs analyst effort per client | 0.90 | LinkedIn | 2024-08-31 |
| E3 | Companies House Matcher (CLI tool) | Python, Data Cleaning, Fuzzy Matching, pandas | python, data-cleaning, cli | null | 0.89 | GitHub (public) | 2024-07-04 |
| E4 | Tutored students at EduBridge | Teaching, Communication, Adaptability | tutoring, education, communication, interpersonal | Consistent re-bookings across terms | 0.80 | Manual | null |
| E5 | Clinical data extraction pipeline | Python, Regex, NLP, LLM Integration | hackathon, nlp, python, clinical-ai | 100% accuracy on 50-patient dataset | 0.95 | Manual (no proof) | 2024-11-16 |

---

**Scoring Breakdown**

#### E1 — IPOS-PU Subsystem

| Factor | Calculation | Score |
|---|---|---|
| Skill Overlap | Matched: none of 6 required non-technical skills | 0.00 |
| Keyword Overlap | tags: team-project → "cross-functional" partial (0.5); no strategy, stakeholder, reporting | 0.08 |
| Recency | ~0 months | 1.00 |
| Confidence | 0.88 | 0.88 |
| Source Relevance | GitHub − private = 0.70 | 0.70 |
| **match_score** | (0.00×0.35)+(0.08×0.25)+(1.00×0.15)+(0.88×0.15)+(0.70×0.10) | **0.389** |
| **zero_match** | true — skill overlap is 0.0 | — |

#### E2 — Sopher + Co Pipeline

| Factor | Calculation | Score |
|---|---|---|
| Skill Overlap | Matched: Data Analysis ✓ (inferred, ×0.5 = 0.5/6) | 0.08 |
| Keyword Overlap | tags: finance ✓ → strategy partial (0.5), client-facing → stakeholder partial (0.5); reporting not present = 2×0.5/6 | 0.17 |
| Recency | ~8 months | 0.85 |
| Confidence | 0.90 | 0.90 |
| Source Relevance | LinkedIn + proof + URL = 0.90 | 0.90 |
| **match_score** | (0.08×0.35)+(0.17×0.25)+(0.85×0.15)+(0.90×0.15)+(0.90×0.10) | **0.494** |

#### E3 — Companies House Matcher

| Factor | Calculation | Score |
|---|---|---|
| Skill Overlap | Matched: Data Analysis possible but not listed as a skill | 0.00 |
| Keyword Overlap | tags: data-cleaning → "reporting" stretch, not matched = 0 | 0.00 |
| Recency | ~9.5 months | 0.85 |
| Confidence | 0.89 | 0.89 |
| Source Relevance | GitHub public = 0.90 | 0.90 |
| **match_score** | (0.00×0.35)+(0.00×0.25)+(0.85×0.15)+(0.89×0.15)+(0.90×0.10) | **0.346** |
| **zero_match** | true | — |

#### E4 — EduBridge Tutoring

| Factor | Calculation | Score |
|---|---|---|
| Skill Overlap | Matched: Communication ✓, Adaptability → Initiative partial (0.5) = 1.5/6 | 0.25 |
| Keyword Overlap | tags: communication ✓, interpersonal → stakeholder partial (0.5) = 1.5/6 | 0.25 |
| Recency | No dates → 0.20 | 0.20 |
| Confidence | 0.80 | 0.80 |
| Source Relevance | Manual − no proof = 0.55 | 0.55 |
| **match_score** | (0.25×0.35)+(0.25×0.25)+(0.20×0.15)+(0.80×0.15)+(0.55×0.10) | **0.420** |

#### E5 — Clinical Data Pipeline

| Factor | Calculation | Score |
|---|---|---|
| Skill Overlap | Matched: Structured Thinking → present in description but not in skills[] = 0 direct | 0.00 |
| Keyword Overlap | tags: hackathon → initiative partial (0.5) = 0.5/6 | 0.08 |
| Recency | ~5 months | 1.00 |
| Confidence | 0.95 | 0.95 |
| Source Relevance | Manual − no proof = 0.55 | 0.55 |
| **match_score** | (0.00×0.35)+(0.08×0.25)+(1.00×0.15)+(0.95×0.15)+(0.55×0.10) | **0.372** |

---

**Final Ranked Output — Management Internship**

| Rank | Evidence Item | match_score | Key Signal |
|---|---|---|---|
| 1 | E2 — Sopher + Co Pipeline | **0.494** | Real-world delivery; client-facing context; data analysis; best source credibility |
| 2 | E4 — EduBridge Tutoring | **0.420** | Only item with direct communication and initiative signals for this role |
| 3 | E1 — IPOS-PU Subsystem | **0.389** | Recent + confident, but zero_match: true — no skill overlap with role |
| 4 | E5 — Clinical Data Pipeline | **0.372** | High confidence; recency saves it; but no management-relevant skills |
| 5 | E3 — Companies House Matcher | **0.346** | zero_match: true — no overlap at all; surfaced for transparency only |

> **Interpretation:** E2 and E4 are the items to lead with. E1 ranks 3rd despite being technically impressive and very recent — because it has zero skill overlap with what this role requires. The matching logic correctly deprioritises it rather than rewarding proximity in time alone. E3 and E4 swap rank order entirely compared to Example 1, illustrating that the same evidence bank surfaces different records for different roles.

---

## Factor Weight Summary

| Factor | Weight | Rationale |
|---|---|---|
| Skill Overlap | 0.35 | The primary signal — does the item prove what the role needs |
| Keyword Overlap | 0.25 | Secondary signal — does the item speak the role's language |
| Recency | 0.15 | Reflects current capability level; tiebreaker at similar relevance |
| Confidence | 0.15 | Penalises inferred or unverified records carried forward from ingestion |
| Source Relevance | 0.10 | Credibility modifier; lowest weight — source does not determine relevance |
| **Total** | **1.00** | |

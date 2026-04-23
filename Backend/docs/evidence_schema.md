# Evidence Bank — Core Data Schema (MVP)

---

## Overview

The **EvidenceItem** is the central object of the system. Everything else — users, skills, projects, and role targets — either feeds into it or matches against it. The goal is to store lived experience in a structured, reusable form that can be surfaced and tailored for any job application.

---

## Entities

---

### 1. User

Represents the person whose experience is being stored.

| Field | Type | Purpose |
|---|---|---|
| `id` | `UUID` | Unique identifier |
| `name` | `string` | Display name |
| `email` | `string` | Primary contact / account key |
| `headline` | `string` | Short self-description (e.g. "CS student, City St George's") |
| `evidence_items[]` | `EvidenceItem[]` | All evidence owned by this user |
| `role_targets[]` | `RoleTarget[]` | Jobs or roles the user is targeting |
| `created_at` | `datetime` | Account creation timestamp |

---

### 2. EvidenceItem *(central object)*

A single unit of demonstrable experience. Can represent a project, an achievement, a responsibility, a metric, or a moment. Designed to be reused across multiple applications.

| Field | Type | Purpose |
|---|---|---|
| `id` | `UUID` | Unique identifier |
| `user_id` | `UUID` | Owner reference |
| `title` | `string` | Short label for this piece of evidence (e.g. "Built automated data pipeline at Sopher + Co") |
| `description` | `string` | Full narrative of what was done, how, and why — the raw material for STAR answers |
| `source_type` | `enum` | Origin of the evidence: `GitHub`, `LinkedIn`, `Manual`, `CV`, `Certificate` |
| `source_url` | `string \| null` | Link to proof (repo, post, credential) |
| `project_id` | `UUID \| null` | Optional link to a parent Project |
| `skills[]` | `Skill[]` | Skills demonstrated by this evidence |
| `tags[]` | `string[]` | Free-form labels for flexible filtering (e.g. `["python", "client-facing", "finance"]`) |
| `date_start` | `date` | When this work began |
| `date_end` | `date \| null` | When it ended; null if ongoing |
| `impact` | `string` | Quantified or qualified outcome (e.g. "Saved ~10 hours of analyst effort per client") |
| `confidence_score` | `float (0.0–1.0)` | How strongly this item demonstrates the associated skills; used for ranking in job matching |
| `proof_type` | `enum \| null` | Nature of attached proof: `Link`, `Screenshot`, `Certificate`, `Testimonial`, `None` |
| `proof_notes` | `string \| null` | Any context about the proof (e.g. "Private repo — available on request") |
| `created_at` | `datetime` | When the item was added to the bank |
| `updated_at` | `datetime` | Last edit timestamp |

---

### 3. Skill

A reusable, normalised capability that can be attached to many EvidenceItems.

| Field | Type | Purpose |
|---|---|---|
| `id` | `UUID` | Unique identifier |
| `name` | `string` | Canonical skill name (e.g. "Python", "Stakeholder Communication") |
| `category` | `enum` | Broad grouping: `Technical`, `Analytical`, `Leadership`, `Communication`, `Domain` |
| `aliases[]` | `string[]` | Alternative names used in job descriptions (e.g. "Python 3", "scripting") — used for JD matching |

---

### 4. Project

A container grouping multiple EvidenceItems under a single initiative or role.

| Field | Type | Purpose |
|---|---|---|
| `id` | `UUID` | Unique identifier |
| `user_id` | `UUID` | Owner reference |
| `name` | `string` | Project or role name (e.g. "Sopher + Co Internship", "IN2033 Team Project") |
| `organisation` | `string \| null` | Company, university, or team (e.g. "City St George's") |
| `description` | `string` | Brief summary of the project's purpose and context |
| `date_start` | `date` | Start of involvement |
| `date_end` | `date \| null` | End of involvement; null if ongoing |
| `evidence_items[]` | `EvidenceItem[]` | All evidence produced within this project |

---

### 5. RoleTarget

A job or internship the user is applying to. Used to match and rank evidence against what the role actually requires.

| Field | Type | Purpose |
|---|---|---|
| `id` | `UUID` | Unique identifier |
| `user_id` | `UUID` | Owner reference |
| `title` | `string` | Role title (e.g. "Software Engineering Intern") |
| `organisation` | `string` | Employer name |
| `jd_raw` | `string \| null` | Raw job description text — used as matching input |
| `required_skills[]` | `Skill[]` | Skills explicitly or implicitly required by the role |
| `priority_tags[]` | `string[]` | Keywords to weight during evidence ranking (e.g. `["data", "agile", "communication"]`) |
| `application_deadline` | `date \| null` | Deadline for submission |
| `stage` | `enum` | Current status: `Drafting`, `Applied`, `Interviewing`, `Closed` |
| `notes` | `string \| null` | Any personal context about this application |
| `created_at` | `datetime` | When this target was added |

---

## Example Data

---

### EvidenceItem Examples

#### Example 1 — Technical Tool at Internship

```json
{
  "id": "evd-001",
  "user_id": "usr-001",
  "title": "Built client data extraction tool at accounting firm",
  "description": "Designed and implemented a Python + SQLite pipeline at Sopher + Co LLP to automate the extraction and reconciliation of client financial data. Replaced a manual spreadsheet process. Delivered as a Streamlit dashboard used in live client engagements.",
  "source_type": "Manual",
  "source_url": null,
  "project_id": "prj-001",
  "skills": ["Python", "SQLite", "Streamlit", "Data Engineering", "Client Delivery"],
  "tags": ["finance", "automation", "internship", "python", "client-facing"],
  "date_start": "2024-06-01",
  "date_end": "2024-08-31",
  "impact": "Saved approximately 10 hours of analyst effort per client engagement",
  "confidence_score": 0.92,
  "proof_type": "None",
  "proof_notes": "Internal tooling — not publicly shareable, but can be discussed in interview",
  "created_at": "2025-01-10T09:00:00Z",
  "updated_at": "2025-01-10T09:00:00Z"
}
```

#### Example 2 — Academic Team Project

```json
{
  "id": "evd-002",
  "user_id": "usr-001",
  "title": "Architected public portal subsystem for multi-team Java application",
  "description": "Led development of IPOS-PU, the public-facing portal in a four-subsystem distributed Java application built across a 10-person team. Designed the MVVM architecture, defined inter-subsystem interfaces, and implemented a PaymentGatewayService exposing an HTTP API on port 8084 consumed by two other teams.",
  "source_type": "GitHub",
  "source_url": "https://github.com/example/ipos-pu",
  "project_id": "prj-002",
  "skills": ["Java", "MVVM", "REST APIs", "Software Architecture", "Team Collaboration"],
  "tags": ["java", "architecture", "team-project", "api-design", "university"],
  "date_start": "2024-10-01",
  "date_end": "2025-04-30",
  "impact": "Interface adopted by two dependent subsystem teams with zero breaking changes across integration sprints",
  "confidence_score": 0.88,
  "proof_type": "Link",
  "proof_notes": "Repository is private — can be shared with permission from module convenor",
  "created_at": "2025-02-15T14:30:00Z",
  "updated_at": "2025-03-20T11:00:00Z"
}
```

#### Example 3 — Teaching and Communication

```json
{
  "id": "evd-003",
  "user_id": "usr-001",
  "title": "Tutored secondary school students in STEM subjects at tuition centre",
  "description": "Delivered one-to-one and small group tutoring sessions in Mathematics and Computer Science at EduBridge. Adapted explanations to different learning styles and tracked student progress over multi-week engagements. Several students improved by at least one grade boundary.",
  "source_type": "Manual",
  "source_url": null,
  "project_id": "prj-003",
  "skills": ["Teaching", "Communication", "Adaptability", "Mentoring"],
  "tags": ["tutoring", "communication", "education", "interpersonal", "part-time"],
  "date_start": "2023-09-01",
  "date_end": null,
  "impact": "Multiple students achieved grade improvements; consistently re-booked across terms",
  "confidence_score": 0.80,
  "proof_type": "Testimonial",
  "proof_notes": "References available from tuition centre management",
  "created_at": "2025-01-05T10:00:00Z",
  "updated_at": "2025-01-05T10:00:00Z"
}
```

---

### RoleTarget Examples

#### Example 1 — Software Engineering Internship

```json
{
  "id": "role-001",
  "user_id": "usr-001",
  "title": "Software Engineering Intern",
  "organisation": "Expedia Group",
  "jd_raw": "We are looking for a software engineering intern to join one of our product teams. You will contribute to backend services, write clean and testable code, participate in code reviews, and collaborate in an agile environment. Strong programming fundamentals and the ability to learn quickly are essential.",
  "required_skills": ["Java", "Python", "REST APIs", "Agile", "Problem Solving", "Version Control"],
  "priority_tags": ["backend", "agile", "code-quality", "collaboration", "fast-learner"],
  "application_deadline": "2025-05-01",
  "stage": "Interviewing",
  "notes": "Final round invite accepted. Focus on system design and concrete project examples.",
  "created_at": "2025-03-01T08:00:00Z"
}
```

#### Example 2 — Non-Technical Leadership / Management Internship

```json
{
  "id": "role-002",
  "user_id": "usr-001",
  "title": "Operations & Strategy Intern",
  "organisation": "Greenlight Re Innovations",
  "jd_raw": "Join our team to support business analysis, process improvement, and stakeholder reporting. You will work cross-functionally, help structure and communicate insights from data, and contribute to strategic planning cycles. Strong analytical thinking, communication skills, and initiative are key.",
  "required_skills": ["Stakeholder Communication", "Data Analysis", "Business Analysis", "Presentation", "Initiative", "Structured Thinking"],
  "priority_tags": ["strategy", "stakeholder", "reporting", "cross-functional", "communication", "initiative"],
  "application_deadline": "2025-04-15",
  "stage": "Applied",
  "notes": "Emphasis on demonstrating non-technical impact. Lead with tutoring, internship outcomes, and any cross-team coordination experience.",
  "created_at": "2025-03-10T09:30:00Z"
}
```

---

## Entity Relationship Summary

```
User
 ├── owns → EvidenceItem[]    (core experience records)
 ├── owns → Project[]         (grouped context for evidence)
 └── owns → RoleTarget[]      (jobs being targeted)

Project
 └── contains → EvidenceItem[]

EvidenceItem
 └── tagged with → Skill[]    (normalised, reusable capabilities)

RoleTarget
 └── requires → Skill[]       (matched against EvidenceItem skills for ranking)
```

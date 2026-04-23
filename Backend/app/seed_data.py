"""
seed_data.py
------------
Example seed data for the Evidence Bank MVP.

Contains:
  - A base User
  - Shared Skill objects (reused across items and role targets)
  - 3 EvidenceItems drawn from the ingestion_contract.md examples
  - 2 RoleTargets drawn from the evidence_schema.md and matching_contract.md examples

This file is purely declarative — no ingestion logic, no matching, no persistence.
Import these objects directly in tests, pipeline stubs, or a dev database seeder.
"""

from datetime import date, datetime
from models import (
    ApplicationStage,
    CVDraft,
    CVSection,
    CVSectionType,
    EvidenceItem,
    EvidenceMatch,
    ProofType,
    Project,
    RoleTarget,
    Skill,
    SkillCategory,
    SourceType,
    User,
)


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------

BASE_USER = User(
    id="usr-001",
    name="Ali Applicant",
    email="ali@example.com",
    headline="Computer Science student at City St George's, University of London",
    location="London, UK",
    linkedin_url="https://linkedin.com/in/ali-example",
    github_url="https://github.com/ali-example",
    education=[
        "BSc Computer Science | City St George's, University of London | 2023 – Present | First-year average: 92.2% · President's International Scholarship"
    ],
    created_at=datetime(2025, 1, 1),
)


# ---------------------------------------------------------------------------
# Skills
# (Reused across EvidenceItems and RoleTargets — single source of truth)
# ---------------------------------------------------------------------------

SKILL_PYTHON = Skill(
    id="skl-001",
    name="Python",
    category=SkillCategory.TECHNICAL,
    aliases=["Python 3", "scripting", "python3"],
)

SKILL_SQLITE = Skill(
    id="skl-002",
    name="SQLite",
    category=SkillCategory.TECHNICAL,
    aliases=["SQL", "sqlite3"],
)

SKILL_STREAMLIT = Skill(
    id="skl-003",
    name="Streamlit",
    category=SkillCategory.TECHNICAL,
    aliases=[],
)

SKILL_DATA_ENGINEERING = Skill(
    id="skl-004",
    name="Data Engineering",
    category=SkillCategory.TECHNICAL,
    aliases=["data pipeline", "ETL"],
)

SKILL_JAVA = Skill(
    id="skl-005",
    name="Java",
    category=SkillCategory.TECHNICAL,
    aliases=["Java 17", "Java SE"],
)

SKILL_REST_APIS = Skill(
    id="skl-006",
    name="REST APIs",
    category=SkillCategory.TECHNICAL,
    aliases=["RESTful APIs", "HTTP API", "web services"],
)

SKILL_SOFTWARE_ARCHITECTURE = Skill(
    id="skl-007",
    name="Software Architecture",
    category=SkillCategory.TECHNICAL,
    aliases=["system design", "architecture"],
)

SKILL_MVVM = Skill(
    id="skl-008",
    name="MVVM",
    category=SkillCategory.TECHNICAL,
    aliases=["Model-View-ViewModel", "MVVM pattern"],
)

SKILL_NLP = Skill(
    id="skl-009",
    name="NLP",
    category=SkillCategory.TECHNICAL,
    aliases=["Natural Language Processing", "text processing"],
)

SKILL_REGEX = Skill(
    id="skl-010",
    name="Regex",
    category=SkillCategory.TECHNICAL,
    aliases=["regular expressions", "regexp"],
)

SKILL_LLM_INTEGRATION = Skill(
    id="skl-011",
    name="LLM Integration",
    category=SkillCategory.TECHNICAL,
    aliases=["LLM", "large language model", "AI integration"],
)

SKILL_COMMUNICATION = Skill(
    id="skl-012",
    name="Stakeholder Communication",
    category=SkillCategory.COMMUNICATION,
    aliases=["communication", "client communication", "stakeholder management"],
)

SKILL_DATA_ANALYSIS = Skill(
    id="skl-013",
    name="Data Analysis",
    category=SkillCategory.ANALYTICAL,
    aliases=["data analytics", "analysis"],
)

SKILL_AGILE = Skill(
    id="skl-014",
    name="Agile",
    category=SkillCategory.TECHNICAL,
    aliases=["scrum", "agile methodology", "sprint"],
)

SKILL_STRUCTURED_THINKING = Skill(
    id="skl-015",
    name="Structured Thinking",
    category=SkillCategory.ANALYTICAL,
    aliases=["analytical thinking", "problem structuring", "frameworks"],
)

SKILL_ADAPTABILITY = Skill(
    id="skl-016",
    name="Adaptability",
    category=SkillCategory.COMMUNICATION,
    aliases=["flexible", "adaptable"],
)


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------

PROJECT_SOPHER = Project(
    id="prj-001",
    user_id="usr-001",
    name="Sopher + Co Internship",
    organisation="Sopher + Co LLP",
    description="Technology internship at an accounting firm — built internal data tools used in live client engagements.",
    date_start=date(2024, 6, 1),
    date_end=date(2024, 8, 31),
)

PROJECT_IPOS = Project(
    id="prj-002",
    user_id="usr-001",
    name="IN2033 Team Project — IPOS",
    organisation="City St George's, University of London",
    description="Multi-subsystem Java application built across a 10-person student team. Four subsystems: PU, SA, CA, and a central server.",
    date_start=date(2024, 10, 1),
    date_end=date(2025, 4, 30),
)


# ---------------------------------------------------------------------------
# EvidenceItems  (3 items)
# ---------------------------------------------------------------------------

# Item 1 — Professional internship, LinkedIn-sourced
# High confidence: description present, impact explicit and metric-backed,
# source is LinkedIn with a URL.
EVIDENCE_SOPHER_PIPELINE = EvidenceItem(
    id="evd-001",
    user_id="usr-001",
    title="Built client data extraction tool at accounting firm",
    description=(
        "Designed and implemented a Python and SQLite data extraction pipeline at "
        "Sopher + Co LLP to automate the reconciliation of client financial records. "
        "Replaced a manual spreadsheet process. Delivered as a Streamlit dashboard "
        "used in live client engagements by the analyst team."
    ),
    source_type=SourceType.LINKEDIN,
    source_url="https://linkedin.com/in/ali-example",
    project_id="prj-001",
    skills=[SKILL_PYTHON, SKILL_SQLITE, SKILL_STREAMLIT, SKILL_DATA_ENGINEERING],
    tags=["internship", "finance", "automation", "python", "client-facing"],
    date_start=date(2024, 6, 1),
    date_end=date(2024, 8, 31),
    impact="Saved approximately 10 hours of analyst effort per client engagement.",
    confidence_score=0.90,
    proof_type=ProofType.LINK,
    proof_notes=None,
    created_at=datetime(2025, 1, 10),
    updated_at=datetime(2025, 1, 10),
)

# Item 2 — Academic team project, GitHub-sourced (private repo)
# Confidence reduced: skills inferred from README/topics, repo is private.
# Impact is present because it was explicitly stated in the description.
EVIDENCE_IPOS_PU = EvidenceItem(
    id="evd-002",
    user_id="usr-001",
    title="Architected public portal subsystem for multi-team Java application",
    description=(
        "Led development of IPOS-PU, the public-facing portal in a four-subsystem "
        "distributed Java application built across a 10-person team. Designed the MVVM "
        "architecture, defined inter-subsystem interfaces, and implemented a "
        "PaymentGatewayService exposing an HTTP API on port 8084 consumed by two "
        "external subsystem teams."
    ),
    source_type=SourceType.GITHUB,
    source_url=None,  # Private repository — no public URL
    project_id="prj-002",
    skills=[SKILL_JAVA, SKILL_MVVM, SKILL_REST_APIS, SKILL_SOFTWARE_ARCHITECTURE],
    tags=["java", "api-design", "architecture", "team-project", "university"],
    date_start=date(2024, 10, 1),
    date_end=date(2025, 4, 30),
    impact="Interface adopted by two dependent subsystem teams with zero breaking changes across integration sprints.",
    confidence_score=0.88,
    proof_type=ProofType.NONE,
    proof_notes="Private repository — available on request with module convenor permission.",
    created_at=datetime(2025, 2, 15),
    updated_at=datetime(2025, 3, 20),
)

# Item 3 — Hackathon project, Manual entry
# Highest confidence in the pool: all fields user-provided, explicit metric,
# detailed description. Only deduction: no external proof URL.
EVIDENCE_CLINICAL_PIPELINE = EvidenceItem(
    id="evd-003",
    user_id="usr-001",
    title="Led clinical data extraction pipeline for NHS MDT hackathon dataset",
    description=(
        "Built a regex-based extractor with optional Groq LLM gap-filling to parse "
        "structured fields from 50 unstructured NHS MDT patient records. Achieved 100% "
        "accuracy on the final evaluation dataset. Worked independently under a "
        "24-hour time constraint."
    ),
    source_type=SourceType.MANUAL,
    source_url=None,
    project_id=None,
    skills=[SKILL_PYTHON, SKILL_REGEX, SKILL_NLP, SKILL_LLM_INTEGRATION],
    tags=["hackathon", "nlp", "python", "clinical-ai", "nhs"],
    date_start=date(2024, 11, 15),
    date_end=date(2024, 11, 16),
    impact="100% accuracy on a 50-patient NHS evaluation dataset.",
    confidence_score=0.95,
    proof_type=ProofType.NONE,
    proof_notes="Internal hackathon — results verified by organisers but no public artefact.",
    created_at=datetime(2025, 1, 5),
    updated_at=datetime(2025, 1, 5),
)


# ---------------------------------------------------------------------------
# RoleTargets  (2 targets)
# ---------------------------------------------------------------------------

# Target 1 — Software Engineering Internship
# Skills and tags reflect a typical backend SWE intern JD.
ROLE_SWE_INTERN = RoleTarget(
    id="role-001",
    user_id="usr-001",
    title="Software Engineering Intern",
    organisation="Expedia Group",
    jd_raw=(
        "We are looking for a software engineering intern to join one of our product "
        "teams. You will contribute to backend services, write clean and testable code, "
        "participate in code reviews, and collaborate in an agile environment. Strong "
        "programming fundamentals and the ability to learn quickly are essential."
    ),
    required_skills=[
        SKILL_JAVA,
        SKILL_PYTHON,
        SKILL_REST_APIS,
        SKILL_AGILE,
    ],
    priority_tags=["backend", "api-design", "collaboration", "agile", "testing", "fast-learner"],
    application_deadline=date(2025, 5, 1),
    stage=ApplicationStage.INTERVIEWING,
    notes="Final round invite accepted. Focus on system design and concrete project examples.",
    created_at=datetime(2025, 3, 1),
)

# Target 2 — Operations & Strategy Internship (non-technical)
# Skills skew toward analytical and communication competencies.
# priority_tags reflect the cross-functional, reporting-heavy JD language.
ROLE_OPS_INTERN = RoleTarget(
    id="role-002",
    user_id="usr-001",
    title="Operations & Strategy Intern",
    organisation="Greenlight Re Innovations",
    jd_raw=(
        "Join our team to support business analysis, process improvement, and "
        "stakeholder reporting. You will work cross-functionally, help structure and "
        "communicate insights from data, and contribute to strategic planning cycles. "
        "Strong analytical thinking, communication skills, and initiative are key."
    ),
    required_skills=[
        SKILL_COMMUNICATION,
        SKILL_DATA_ANALYSIS,
        SKILL_STRUCTURED_THINKING,
        SKILL_ADAPTABILITY,
    ],
    priority_tags=["strategy", "stakeholder", "cross-functional", "reporting", "initiative", "communication"],
    application_deadline=date(2025, 4, 15),
    stage=ApplicationStage.APPLIED,
    notes="Emphasis on non-technical impact. Lead with internship outcomes and cross-team coordination.",
    created_at=datetime(2025, 3, 10),
)


# ---------------------------------------------------------------------------
# Convenience collections
# (import these directly in pipeline stubs and tests)
# ---------------------------------------------------------------------------

ALL_SKILLS: list[Skill] = [
    SKILL_PYTHON, SKILL_SQLITE, SKILL_STREAMLIT, SKILL_DATA_ENGINEERING,
    SKILL_JAVA, SKILL_REST_APIS, SKILL_SOFTWARE_ARCHITECTURE, SKILL_MVVM,
    SKILL_NLP, SKILL_REGEX, SKILL_LLM_INTEGRATION, SKILL_COMMUNICATION,
    SKILL_DATA_ANALYSIS, SKILL_AGILE, SKILL_STRUCTURED_THINKING, SKILL_ADAPTABILITY,
]

ALL_EVIDENCE: list[EvidenceItem] = [
    EVIDENCE_SOPHER_PIPELINE,
    EVIDENCE_IPOS_PU,
    EVIDENCE_CLINICAL_PIPELINE,
]

ALL_ROLE_TARGETS: list[RoleTarget] = [
    ROLE_SWE_INTERN,
    ROLE_OPS_INTERN,
]

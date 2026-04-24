"""
models.py
---------
Domain model for the Evidence Bank MVP.

All entities are plain Python dataclasses — no ORM, no framework bindings.
They are the canonical data structures consumed by:
  - ingestion  (normalize_to_evidence)
  - matching   (match_evidence_to_role)
  - composition (compose_cv)

Field names and types mirror the evidence_schema.md exactly.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
from typing import Optional


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class SourceType(str, Enum):
    """Origin of a raw evidence input."""
    GITHUB   = "GitHub"
    LINKEDIN = "LinkedIn"
    MANUAL   = "Manual"
    CV          = "CV"
    CERTIFICATE = "Certificate"


class ProofType(str, Enum):
    """Nature of the attached proof for an evidence item."""
    LINK        = "Link"
    SCREENSHOT  = "Screenshot"
    CERTIFICATE = "Certificate"
    TESTIMONIAL = "Testimonial"
    NONE        = "None"


class SkillCategory(str, Enum):
    """Broad grouping for a skill."""
    TECHNICAL     = "Technical"
    ANALYTICAL    = "Analytical"
    LEADERSHIP    = "Leadership"
    COMMUNICATION = "Communication"
    DOMAIN        = "Domain"


class ApplicationStage(str, Enum):
    """Current status of a role application."""
    DRAFTING    = "Drafting"
    APPLIED     = "Applied"
    INTERVIEWING = "Interviewing"
    CLOSED      = "Closed"


# ---------------------------------------------------------------------------
# Skill
# ---------------------------------------------------------------------------

@dataclass
class Skill:
    """
    A reusable, normalised capability.

    Attached to EvidenceItems and RoleTargets.
    aliases[] allows synonym matching against varied JD language.
    """
    id:       str = field(default_factory=lambda: str(uuid.uuid4()))
    name:     str = ""                  # Canonical name, e.g. "Python"
    category: SkillCategory = SkillCategory.TECHNICAL
    aliases:  list[str] = field(default_factory=list)  # e.g. ["Python 3", "scripting"]


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------

@dataclass
class User:
    """
    The person whose experience is stored in the bank.

    education[] is a free-form list of strings at MVP level —
    sufficient for the composition layer to render an Education section.
    """
    id:             str = field(default_factory=lambda: str(uuid.uuid4()))
    name:           str = ""
    email:          str = ""
    headline:       str = ""            # Short self-description
    location:       Optional[str] = None
    linkedin_url:   Optional[str] = None
    github_url:     Optional[str] = None
    education:      list[str] = field(default_factory=list)  # e.g. ["BSc CS | City | 2023–Present"]
    created_at:     datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    # Resolved at runtime — not stored on the record itself
    evidence_items: list["EvidenceItem"] = field(default_factory=list, repr=False)
    role_targets:   list["RoleTarget"]   = field(default_factory=list, repr=False)


# ---------------------------------------------------------------------------
# Project
# ---------------------------------------------------------------------------

@dataclass
class Project:
    """
    A named initiative that groups related EvidenceItems.

    Links evidence produced within the same role or effort,
    without duplicating the content of individual items.
    """
    id:           str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id:      str = ""
    name:         str = ""              # e.g. "Sopher + Co Internship"
    organisation: Optional[str] = None
    description:  str = ""
    date_start:   Optional[date] = None
    date_end:     Optional[date] = None

    # Resolved at runtime
    evidence_items: list["EvidenceItem"] = field(default_factory=list, repr=False)


# ---------------------------------------------------------------------------
# EvidenceItem  (central object)
# ---------------------------------------------------------------------------

@dataclass
class EvidenceItem:
    """
    A single unit of demonstrable experience.

    This is the central object of the system. Every other entity either
    feeds into it (User, Project, Skill) or matches against it (RoleTarget).

    confidence_score (0.0–1.0):
        Calculated at ingestion time by normalize_to_evidence().
        Reflects how much of the record is sourced vs inferred.
        Carried forward unchanged into matching and composition.
        Floor: 0.10. No item scores below this regardless of missing fields.
    """
    id:               str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id:          str = ""
    title:            str = ""
    description:      str = ""

    source_type:      SourceType = SourceType.MANUAL
    source_url:       Optional[str] = None

    project_id:       Optional[str] = None  # FK → Project.id

    skills:           list[Skill] = field(default_factory=list)
    tags:             list[str]   = field(default_factory=list)

    date_start:       Optional[date] = None
    date_end:         Optional[date] = None  # None = ongoing

    # impact must never be inferred or invented.
    # Set only when an explicit outcome exists in the source material.
    impact:           Optional[str] = None

    # Calculated by normalize_to_evidence(). Never set manually after ingestion.
    confidence_score: float = 1.0

    proof_type:       Optional[ProofType] = None
    proof_notes:      Optional[str] = None

    # Populated by normalize_to_evidence() when fields were absent, unparseable,
    # or assumed. Does not affect validity — a record with warnings is still usable.
    # Examples: "pushed_at missing — date_end set to None"
    ingestion_warnings: list[str] = field(default_factory=list)

    created_at:       datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at:       datetime = field(default_factory=lambda: datetime.now(timezone.utc))


# ---------------------------------------------------------------------------
# RoleTarget
# ---------------------------------------------------------------------------

@dataclass
class RoleTarget:
    """
    A job or internship the user is applying to.

    required_skills[] and priority_tags[] are populated by parse_role_target()
    from raw JD text. They are the inputs to match_evidence_to_role().

    jd_raw stores the original text so the parsing step is always
    reproducible and auditable.
    """
    id:                   str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id:              str = ""
    title:                str = ""
    organisation:         str = ""

    jd_raw:               Optional[str] = None  # Original JD text, unparsed

    required_skills:      list[Skill] = field(default_factory=list)
    priority_tags:        list[str]   = field(default_factory=list)

    application_deadline: Optional[date] = None
    stage:                ApplicationStage = ApplicationStage.DRAFTING
    notes:                Optional[str] = None

    created_at:           datetime = field(default_factory=lambda: datetime.now(timezone.utc))


# ---------------------------------------------------------------------------
# Matching output types
# (defined here so ingestion, matching, and composition share one import)
# ---------------------------------------------------------------------------

@dataclass
class EvidenceMatch:
    """
    A single ranked result from match_evidence_to_role().

    Carries the full EvidenceItem alongside its per-factor scores
    so the composition layer can inspect exactly why each item ranked
    where it did.
    """
    rank:                  int
    evidence_item:         EvidenceItem

    match_score:           float   # Final weighted score (0.0–1.0)

    # Per-factor breakdown — weights defined in matching_contract.md
    skill_overlap_score:   float   # weight: 0.35
    keyword_overlap_score: float   # weight: 0.25
    recency_score:         float   # weight: 0.15
    confidence_factor:     float   # weight: 0.15  (passthrough of confidence_score)
    source_relevance:      float   # weight: 0.10

    matched_skills:        list[str] = field(default_factory=list)
    matched_keywords:      list[str] = field(default_factory=list)

    # True if both skill_overlap and keyword_overlap are 0.0.
    # Item must not be used in CV composition.
    zero_match:            bool = False


# ---------------------------------------------------------------------------
# Composition output types
# ---------------------------------------------------------------------------

class CVSectionType(str, Enum):
    HEADER     = "Header"
    SUMMARY    = "Summary"
    SKILLS     = "Skills"
    EXPERIENCE = "Experience"
    PROJECTS   = "Projects"
    EDUCATION  = "Education"


@dataclass
class CVSection:
    """One composed section of a CV draft."""
    section_type:  CVSectionType
    content:       str            # Fully composed text, ready for rendering
    evidence_ids:  list[str] = field(default_factory=list)  # EvidenceItem IDs used
    is_required:   bool = False


@dataclass
class CVDraft:
    """
    The output of compose_cv().

    Structured data only — no formatting, no styling, no export logic.
    Downstream rendering layers consume this object.
    """
    id:                    str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id:               str = ""
    role_target_id:        str = ""

    sections:              list[CVSection] = field(default_factory=list)
    evidence_ids_used:     list[str]       = field(default_factory=list)
    evidence_budget_used:  int = 0         # Max 7 per composition_contract.md

    # Any integrity flags raised during composition.
    # e.g. "E4 excluded: zero_match", "Section Projects omitted: no qualifying items"
    warnings:              list[str] = field(default_factory=list)

    created_at:            datetime = field(default_factory=lambda: datetime.now(timezone.utc))
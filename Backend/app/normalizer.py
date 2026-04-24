"""
normalizer.py
-------------
Canonical transformation layer for the Evidence Bank MVP.

Implements normalize_to_evidence(raw_input, source_type) -> EvidenceItem
following the ingestion_contract.md exactly.

Responsibilities:
  - Validate raw input for the declared source type
  - Map raw fields to EvidenceItem fields
  - Infer skills and tags where allowed, with confidence penalties
  - Calculate confidence_score
  - Return a fully-formed EvidenceItem or raise IngestionError

This file does not:
  - write to a database
  - expose an API route
  - perform matching or ranking
  - compose CV output
"""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timezone
from typing import Any

from models import (
    EvidenceItem,
    ProofType,
    Skill,
    SkillCategory,
    SourceType,
)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class IngestionError(ValueError):
    """
    Raised when raw input cannot be transformed into a valid EvidenceItem.

    Carries the source_type and a list of all validation failures so the
    caller receives the complete picture in one pass.
    """
    def __init__(self, source_type: str, failures: list[str]) -> None:
        self.source_type = source_type
        self.failures    = failures
        joined = "; ".join(failures)
        super().__init__(f"[{source_type}] Ingestion validation failed: {joined}")


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Confidence floor — no record scores below this regardless of missing fields.
CONFIDENCE_FLOOR = 0.10

# Evidence budget ceiling for composition (informational reference).
EVIDENCE_BUDGET  = 7

# Minimum description length (words) below which a penalty is applied.
MIN_DESCRIPTION_WORDS = 30

# Soft skills that must never be inferred from text alone.
# They require an explicit statement in the source.
BLOCKED_INFERRED_SOFT_SKILLS = {
    "leadership", "communication", "teamwork", "collaboration",
    "interpersonal", "empathy", "creativity", "work ethic",
}

# ---------------------------------------------------------------------------
# Skill inference helpers
# ---------------------------------------------------------------------------

# Keyword → canonical skill name.
# Keys must NOT contain trailing spaces — word boundaries are enforced by
# _compile_skill_pattern() at module load time instead.
_SKILL_KEYWORD_MAP: dict[str, str] = {
    # Languages — short names (go, r, java) get strict \b boundaries below
    "python":       "Python",
    "java":         "Java",
    "javascript":   "JavaScript",
    "typescript":   "TypeScript",
    "kotlin":       "Kotlin",
    "swift":        "Swift",
    "c++":          "C++",
    "rust":         "Rust",
    "go":           "Go",
    "ruby":         "Ruby",
    "scala":        "Scala",
    "r":            "R",
    # Data / ML
    "pandas":             "pandas",
    "numpy":              "NumPy",
    "scikit":             "scikit-learn",
    "tensorflow":         "TensorFlow",
    "pytorch":            "PyTorch",
    "sql":                "SQL",
    "sqlite":             "SQLite",
    "postgresql":         "PostgreSQL",
    "mysql":              "MySQL",
    "mongodb":            "MongoDB",
    "spark":              "Apache Spark",
    "kafka":              "Apache Kafka",
    "nlp":                "NLP",
    "natural language":   "NLP",
    "regex":              "Regex",
    "regular expression": "Regex",
    "llm":                "LLM Integration",
    "large language":     "LLM Integration",
    "openai":             "LLM Integration",
    "groq":               "LLM Integration",
    "fuzzy":              "Fuzzy Matching",
    # Web / infra
    "rest":        "REST APIs",
    "graphql":     "GraphQL",
    "docker":      "Docker",
    "kubernetes":  "Kubernetes",
    "aws":         "AWS",
    "gcp":         "GCP",
    "azure":       "Azure",
    "streamlit":   "Streamlit",
    "flask":       "Flask",
    "django":      "Django",
    "fastapi":     "FastAPI",
    "react":       "React",
    "node":        "Node.js",
    # Practices
    "mvvm":         "MVVM",
    "agile":        "Agile",
    "scrum":        "Agile",
    "git":          "Git",
    "ci/cd":        "CI/CD",
    "test-driven":  "TDD",
    # Domains
    "data engineer":      "Data Engineering",
    "data pipeline":      "Data Engineering",
    "etl":                "Data Engineering",
    "data clean":         "Data Cleaning",
    "data analys":        "Data Analysis",
    "machine learning":   "Machine Learning",
    "software architect": "Software Architecture",
    "system design":      "Software Architecture",
    "clinical":           "Clinical Data",
}


def _compile_skill_pattern(keyword: str) -> re.Pattern:
    """
    Compile a keyword into a word-boundary-aware regex pattern.

    Rules:
    - If the keyword starts/ends with an alphanumeric character, use \\b on that
      side so "go" never matches inside "django" or "mongo".
    - If it starts/ends with a non-word character (e.g. "c++" ends with "+"),
      use a zero-width lookahead/lookbehind instead, since \\b cannot be placed
      next to a non-word character.
    - re.escape() handles special characters ("+", "/", ".") safely.
    - Matching is case-insensitive.
    """
    stripped = keyword.strip()
    escaped  = re.escape(stripped)
    prefix   = r"\b"      if stripped[0].isalnum()  else r"(?<!\w)"
    suffix   = r"\b"      if stripped[-1].isalnum() else r"(?!\w)"
    return re.compile(prefix + escaped + suffix, re.IGNORECASE)


# Compiled at module load — list of (pattern, canonical_skill_name).
# Multiple keywords can map to the same canonical (e.g. "nlp" and "natural language" → "NLP").
# All aliases are checked; only one Skill object is created per canonical.
_SKILL_PATTERNS: list[tuple[re.Pattern, str]] = [
    (_compile_skill_pattern(kw), canonical)
    for kw, canonical in _SKILL_KEYWORD_MAP.items()
]


# ---------------------------------------------------------------------------
# Impact detection — two-tier approach
# ---------------------------------------------------------------------------
#
# Tier 1 (high-confidence): patterns that are sufficient alone.
#   These represent unambiguous outcome signals — a percentage, a multiplier,
#   a zero-defect claim. No context check required.
#
# Tier 2 (requires both): an outcome verb AND a concrete quantity must appear
#   in the same sentence. Either alone is not enough:
#   - "reduced complexity" (verb, no quantity) → NOT impact
#   - "working with 3 clients" (quantity, no outcome verb) → NOT impact
#   - "reduced manual work for 3 clients" (both) → IS impact
#
_IMPACT_TIER1_RE = re.compile(
    r"""
    \d+\s*%                                             # percentage:  "30%", "3 %"
    | \b\d+x\b                                          # multiplier:  "3x faster"
    | \b(zero|no)\s+(errors?|bugs?|breaks?|downtimes?)  # zero-defect: "zero errors"
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Outcome verbs: the subject of the sentence achieved or caused a measurable change.
# sav\w* covers: save, saved, saving, saves
# Deliberately excludes bare "accuracy" / "improve" without an agent/result.
_IMPACT_OUTCOME_VERBS_RE = re.compile(
    r"\b(sav\w+|eliminat\w+|reduc\w+|increas\w+|improv\w+|deploy\w+|"
    r"deliver\w+|achiev\w+|automat\w+|cut\b|shorten\w*|generat\w+|replac\w+)\b",
    re.IGNORECASE,
)

# Concrete quantities: a number paired with a unit representing scope or scale.
# Plural forms (hours, days, clients, ...) are explicitly covered with s?
_IMPACT_QUANTITY_RE = re.compile(
    r"\b\d+\s*(hours?|hr|days?|weeks?|months?|years?|"
    r"users?|clients?|customers?|patients?|students?|"
    r"records?|requests?|transactions?|rows?|items?|cases?|teams?|repos?|projects?)\b",
    re.IGNORECASE,
)


def _sentence_is_impact(sentence: str) -> bool:
    """
    Return True only if the sentence contains an unambiguous outcome signal.

    Tier 1 alone is sufficient.
    Tier 2 requires both an outcome verb and a concrete quantity.
    """
    if _IMPACT_TIER1_RE.search(sentence):
        return True
    if _IMPACT_OUTCOME_VERBS_RE.search(sentence) and _IMPACT_QUANTITY_RE.search(sentence):
        return True
    return False


def _infer_skills_from_text(*text_sources: str | None) -> list[Skill]:
    """
    Scan one or more text sources for known skill keywords using word-boundary
    regex matching. Returns a deduplicated list of Skill objects.

    Soft skills are never inferred — see BLOCKED_INFERRED_SOFT_SKILLS.
    Short ambiguous keywords (e.g. "go", "r") are matched with \\b so they
    cannot match as substrings inside longer words ("django", "for", etc.).
    """
    combined = " ".join(t for t in text_sources if t)
    seen: set[str] = set()
    skills: list[Skill] = []

    for pattern, canonical in _SKILL_PATTERNS:
        if canonical not in seen and pattern.search(combined):
            seen.add(canonical)
            skills.append(Skill(
                id=f"skl-inferred-{uuid.uuid4().hex[:8]}",
                name=canonical,
                category=SkillCategory.TECHNICAL,
                aliases=[],
            ))

    return skills


def _extract_impact_verbatim(text: str) -> str | None:
    """
    Return the first sentence in `text` that passes the two-tier impact check.
    Returns None if no qualifying sentence is found.

    Never invents content — only surfaces sentences already in the source text.
    """
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    for sentence in sentences:
        if _sentence_is_impact(sentence):
            return sentence.strip()
    return None


def _infer_tags_from(*sources: str | None) -> list[str]:
    """
    Derive tags from text sources using the same word-boundary patterns as
    skill inference. Returns lowercase canonical names as tag strings.
    """
    combined = " ".join(s for s in sources if s)
    tags: list[str] = []
    seen: set[str] = set()

    for pattern, canonical in _SKILL_PATTERNS:
        tag = canonical.lower()
        if tag not in seen and pattern.search(combined):
            seen.add(tag)
            tags.append(tag)

    return tags


def _parse_date(value: Any) -> date | None:
    """
    Parse a date value from string ("YYYY-MM-DD") or date/datetime object.
    Returns None on failure — never raises, never guesses.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        for fmt in ("%Y-%m-%d", "%Y-%m", "%Y"):
            try:
                return datetime.strptime(value, fmt).date()
            except ValueError:
                continue
    return None


def _clamp_confidence(score: float) -> float:
    return max(CONFIDENCE_FLOOR, min(1.0, round(score, 3)))


# ---------------------------------------------------------------------------
# Source-specific normalizers
# ---------------------------------------------------------------------------

def _normalize_github(raw: dict[str, Any]) -> EvidenceItem:
    """
    Map a GitHub repository payload to an EvidenceItem.

    Expected raw keys (see ingestion_contract.md):
        name, description, url, language, topics[], created_at,
        pushed_at, readme (optional)

    Blocked: impact — never inferred from a repository.
    """
    # --- Validation ---
    failures: list[str] = []
    if not raw.get("name"):
        failures.append("'name' is required for GitHub source")
    if not raw.get("readme") and not raw.get("description"):
        failures.append("at least one of 'readme' or 'description' is required for GitHub source")
    if failures:
        raise IngestionError("GitHub", failures)

    # --- Field mapping ---
    score   = 1.0
    inferred: list[str] = []

    # title: formatted from repo name
    title = raw["name"].replace("-", " ").replace("_", " ").title()

    # description: README first paragraph preferred; repo description as fallback
    readme      = raw.get("readme") or ""
    repo_desc   = raw.get("description") or ""

    if readme:
        # First non-empty paragraph of the README
        paragraphs  = [p.strip() for p in readme.split("\n\n") if p.strip()]
        # Skip heading-only lines (start with #)
        body_paras  = [p for p in paragraphs if not p.startswith("#")]
        description = body_paras[0] if body_paras else paragraphs[0] if paragraphs else repo_desc
    else:
        description = repo_desc
        score -= 0.05   # penalty: description from repo desc only, no README

    if not readme:
        score -= 0.10   # penalty: no README present at all

    # skills: inferred from language, topics, readme text
    language = raw.get("language") or ""
    topics   = raw.get("topics") or []
    skills   = _infer_skills_from_text(language, " ".join(topics), readme)
    if skills:
        inferred.append("skills")
        score -= 0.08
    else:
        score -= 0.08   # penalty applies even if no skills found

    # tags: from topics and language
    tags = list(dict.fromkeys(
        [t.lower() for t in topics] +
        ([language.lower()] if language else [])
    ))

    # dates
    date_start    = _parse_date(raw.get("created_at"))
    pushed_at_raw = raw.get("pushed_at")
    date_end      = _parse_date(pushed_at_raw)

    ingestion_warnings: list[str] = []

    if pushed_at_raw is None:
        # Field was not provided at all — activity recency is unknown.
        # Apply a larger penalty than when it's present-but-assumed,
        # and surface a warning so downstream consumers know why date_end is None.
        score -= 0.05
        ingestion_warnings.append(
            "pushed_at not provided — date_end set to None; "
            "activity recency and repo end date cannot be determined."
        )
    elif date_end is None:
        # Field was provided but could not be parsed into a valid date.
        score -= 0.05
        ingestion_warnings.append(
            f"pushed_at value {pushed_at_raw!r} could not be parsed — "
            "date_end set to None."
        )
    else:
        # Field present and parsed — apply the standard assumption penalty:
        # pushed_at is the last push date, not a confirmed project end date.
        score -= 0.03

    # impact: BLOCKED for GitHub
    impact = None

    # proof
    source_url = raw.get("url") or None
    proof_type = ProofType.LINK if source_url else None

    proof_notes = None
    if source_url is None:
        proof_notes = "No public URL available."
    elif "private" in str(raw.get("visibility", "")).lower():
        proof_notes = "Private repository."
        score -= 0.15

    # commits check — penalise repos with no real activity
    if raw.get("commit_count", None) == 0:
        score -= 0.15

    return EvidenceItem(
        id=str(uuid.uuid4()),
        user_id=raw.get("user_id", ""),
        title=title,
        description=description,
        source_type=SourceType.GITHUB,
        source_url=source_url,
        project_id=raw.get("project_id"),
        skills=skills,
        tags=tags,
        date_start=date_start,
        date_end=date_end,
        impact=impact,          # Always None — blocked for GitHub
        confidence_score=_clamp_confidence(score),
        proof_type=proof_type,
        proof_notes=proof_notes,
        ingestion_warnings=ingestion_warnings,
    )


def _normalize_linkedin(raw: dict[str, Any]) -> EvidenceItem:
    """
    Map a LinkedIn experience entry to an EvidenceItem.

    Expected raw keys (see ingestion_contract.md):
        title, company, start_date, end_date (optional), bullets[] or description,
        profile_url (optional), profile_skills[] (optional)

    impact: extracted verbatim from description text only if an explicit
            metric or outcome signal is present. Never added otherwise.
    """
    # --- Validation ---
    failures: list[str] = []
    if not raw.get("title"):
        failures.append("'title' is required for LinkedIn source")
    if not raw.get("company"):
        failures.append("'company' is required for LinkedIn source")
    if not raw.get("bullets") and not raw.get("description"):
        failures.append("at least one of 'bullets' or 'description' is required for LinkedIn source")
    if failures:
        raise IngestionError("LinkedIn", failures)

    # --- Field mapping ---
    score    = 1.0
    inferred: list[str] = []

    # title: role + company
    item_title = f"{raw['title']} — {raw['company']}"

    # description: bullets joined as prose, or raw description field
    bullets     = raw.get("bullets") or []
    raw_desc    = raw.get("description") or ""
    description = " ".join(bullets) if bullets else raw_desc

    if not description.strip():
        score -= 0.20   # penalty: no description at all

    # impact: verbatim extraction only — never invented
    impact = _extract_impact_verbatim(description) if description else None
    if impact is None:
        score -= 0.08   # penalty: no quantified outcome present

    # skills: filtered from profile-level skills list to those plausible for this role
    # Soft skills excluded unless explicitly listed AND role title is compatible
    profile_skills_raw: list[str] = raw.get("profile_skills") or []
    role_text = f"{raw['title']} {raw.get('company', '')}".lower()

    skills: list[Skill] = []
    for skill_name in profile_skills_raw:
        lower = skill_name.lower()

        # Block soft skills from inference
        if any(blocked in lower for blocked in BLOCKED_INFERRED_SOFT_SKILLS):
            continue

        skills.append(Skill(
            id=f"skl-inferred-{uuid.uuid4().hex[:8]}",
            name=skill_name,
            category=SkillCategory.TECHNICAL,
            aliases=[],
        ))

    if skills:
        inferred.append("skills")
        score -= 0.10

    # tags: inferred from title, company, description
    tags = list(dict.fromkeys(
        _infer_tags_from(raw.get("title"), raw.get("company"), description)
    ))

    # dates
    date_start = _parse_date(raw.get("start_date"))
    date_end   = _parse_date(raw.get("end_date"))  # None if "Present"

    if date_start is None:
        score -= 0.05   # penalty: year-only or missing date

    # proof
    profile_url = raw.get("profile_url") or None
    proof_type  = ProofType.LINK if profile_url else ProofType.NONE
    if profile_url is None:
        score -= 0.03

    return EvidenceItem(
        id=str(uuid.uuid4()),
        user_id=raw.get("user_id", ""),
        title=item_title,
        description=description,
        source_type=SourceType.LINKEDIN,
        source_url=profile_url,
        project_id=raw.get("project_id"),
        skills=skills,
        tags=tags,
        date_start=date_start,
        date_end=date_end,
        impact=impact,
        confidence_score=_clamp_confidence(score),
        proof_type=proof_type,
        proof_notes=None,
    )


def _normalize_manual(raw: dict[str, Any]) -> EvidenceItem:
    """
    Map a user-provided manual entry to an EvidenceItem.

    Expected raw keys (see ingestion_contract.md):
        title, description, date_start (optional), date_end (optional),
        impact (optional), skills[] (optional), tags[] (optional),
        proof_type (optional), proof_notes (optional), source_url (optional)

    Manual entries are highest-trust: all supplied values are taken verbatim.
    Inference only occurs for skills and tags when the user omits them.
    Impact is never rewritten or embellished — user's exact words only.
    """
    # --- Validation ---
    failures: list[str] = []
    if not raw.get("title"):
        failures.append("'title' is required for Manual source")
    if not raw.get("description"):
        failures.append("'description' is required for Manual source")
    if failures:
        raise IngestionError("Manual", failures)

    # --- Field mapping ---
    score    = 1.0
    inferred: list[str] = []

    title       = raw["title"].strip()
    description = raw["description"].strip()

    # Penalise very short descriptions
    if len(description.split()) < MIN_DESCRIPTION_WORDS:
        score -= 0.10

    # impact: user's exact words — never modified, never added
    impact = raw.get("impact")
    if impact:
        impact = impact.strip() or None
    if impact is None:
        score -= 0.10

    # skills: sourced if user provided them; inferred with penalty if not
    raw_skills: list[str] = raw.get("skills") or []
    if raw_skills:
        skills = [
            Skill(
                id=f"skl-user-{uuid.uuid4().hex[:8]}",
                name=s.strip(),
                category=SkillCategory.TECHNICAL,
                aliases=[],
            )
            for s in raw_skills if s.strip()
        ]
    else:
        skills = _infer_skills_from_text(description)
        if skills:
            inferred.append("skills")
        score -= 0.08

    # tags: sourced if provided; inferred with no additional penalty (already penalised above)
    raw_tags: list[str] = raw.get("tags") or []
    if raw_tags:
        tags = [t.strip().lower() for t in raw_tags if t.strip()]
    else:
        tags = _infer_tags_from(description, title)

    # dates: user-provided only — never guessed
    date_start = _parse_date(raw.get("date_start"))
    date_end   = _parse_date(raw.get("date_end"))
    if date_start is None:
        score -= 0.07

    # proof
    proof_type_raw = raw.get("proof_type")
    try:
        proof_type = ProofType(proof_type_raw) if proof_type_raw else None
    except ValueError:
        proof_type = None   # Unrecognised value — treat as absent, don't raise

    if proof_type is None or proof_type == ProofType.NONE:
        score -= 0.05

    proof_notes = raw.get("proof_notes") or None
    source_url  = raw.get("source_url") or None

    return EvidenceItem(
        id=str(uuid.uuid4()),
        user_id=raw.get("user_id", ""),
        title=title,
        description=description,
        source_type=SourceType.MANUAL,
        source_url=source_url,
        project_id=raw.get("project_id"),
        skills=skills,
        tags=tags,
        date_start=date_start,
        date_end=date_end,
        impact=impact,
        confidence_score=_clamp_confidence(score),
        proof_type=proof_type,
        proof_notes=proof_notes,
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

_NORMALIZERS = {
    SourceType.GITHUB:   _normalize_github,
    SourceType.LINKEDIN: _normalize_linkedin,
    SourceType.MANUAL:   _normalize_manual,
}


def normalize_to_evidence(
    raw_input:   dict[str, Any],
    source_type: SourceType | str,
) -> EvidenceItem:
    """
    Transform a raw source payload into a canonical EvidenceItem.

    Parameters
    ----------
    raw_input : dict
        Parsed representation of the source data. Expected keys vary by
        source_type — see ingestion_contract.md for the full specification.

    source_type : SourceType or str
        Declared origin of the raw input. One of:
          SourceType.GITHUB   / "GitHub"
          SourceType.LINKEDIN / "LinkedIn"
          SourceType.MANUAL   / "Manual"

    Returns
    -------
    EvidenceItem
        Fully-formed record. Fields that cannot be populated are explicitly
        None. confidence_score reflects how much was sourced vs inferred.

    Raises
    ------
    IngestionError
        If required fields for the declared source_type are absent.
        Carries a list of all failures so the caller sees everything at once.

    ValueError
        If source_type is not a recognised value.

    Notes
    -----
    - impact is NEVER inferred for GitHub items.
    - impact is NEVER embellished for LinkedIn or Manual items.
    - Dates are NEVER guessed. Missing dates become None.
    - Soft skills are NEVER inferred from text.
    - confidence_score floor is 0.10 regardless of how many fields are missing.
    """
    # Normalise source_type to enum
    if isinstance(source_type, str):
        try:
            source_type = SourceType(source_type)
        except ValueError:
            raise ValueError(
                f"Unknown source_type '{source_type}'. "
                f"Must be one of: {[s.value for s in SourceType]}"
            )

    normalizer = _NORMALIZERS.get(source_type)
    if normalizer is None:
        raise ValueError(f"No normalizer registered for source_type '{source_type}'")

    item = normalizer(raw_input)

    # Stamp timestamps
    now = datetime.now(timezone.utc)
    item.created_at = now
    item.updated_at = now

    return item
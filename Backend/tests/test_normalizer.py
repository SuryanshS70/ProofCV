"""
test_normalizer.py
------------------
Pytest test suite for normalize_to_evidence().

Location: Backend/tests/test_normalizer.py

Run from the Backend/ directory:
    pytest tests/test_normalizer.py -v

Or from the project root:
    pytest Backend/tests/test_normalizer.py -v

Path resolution is handled by Backend/conftest.py.
"""

from datetime import date
import pytest

from models import ProofType, SourceType
from normalizer import IngestionError, normalize_to_evidence


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def github_raw():
    return {
        "user_id":    "usr-001",
        "name":       "companies-house-matcher",
        "description": "Fuzzy matching tool for Companies House records against internal client data",
        "url":        "https://github.com/ali/companies-house-matcher",
        "language":   "Python",
        "topics":     ["python", "fuzzy-matching", "data-cleaning", "companies-house"],
        "created_at": "2024-03-12",
        "pushed_at":  "2024-07-04",
        "readme": (
            "## Companies House Matcher\n\n"
            "A CLI tool that reconciles internal client records against the Companies House "
            "API using fuzzy string matching. Built with `rapidfuzz` and `pandas`. "
            "Outputs a scored match report as CSV.\n\n"
            "## Usage\n\n"
            "Run `python match.py --input data.csv` to begin reconciliation."
        ),
    }


@pytest.fixture
def linkedin_raw():
    return {
        "user_id":   "usr-001",
        "title":     "Technology Intern",
        "company":   "Sopher + Co LLP",
        "start_date": "2024-06-01",
        "end_date":   "2024-08-31",
        "bullets": [
            "Built a Python and SQLite data extraction pipeline to automate reconciliation "
            "of client financial records.",
            "Delivered a Streamlit dashboard used in live client engagements.",
            "Saved approximately 10 hours of analyst effort per client.",
        ],
        "profile_url": "https://linkedin.com/in/ali-example",
        "profile_skills": [
            "Python", "SQL", "Excel", "Streamlit", "Data Analysis",
            "Communication", "Teamwork",   # these must be excluded
        ],
    }


@pytest.fixture
def manual_raw():
    return {
        "user_id":    "usr-001",
        "title":      "Led clinical data extraction pipeline for NHS MDT hackathon dataset",
        "description": (
            "Built a regex-based extractor with optional Groq LLM gap-filling to parse "
            "structured fields from 50 unstructured NHS MDT patient records. "
            "Achieved 100% accuracy on the final evaluation dataset. "
            "Worked independently under a 24-hour time constraint."
        ),
        "date_start":  "2024-11-15",
        "date_end":    "2024-11-16",
        "impact":      "100% accuracy on a 50-patient NHS evaluation dataset.",
        "skills":      ["Python", "Regex", "NLP", "LLM Integration", "Clinical Data"],
        "tags":        ["hackathon", "nhs", "nlp", "python", "clinical-ai"],
        "proof_type":  "None",
        "proof_notes": "Internal hackathon — results verified by organisers but no public artefact.",
    }


# ---------------------------------------------------------------------------
# GitHub tests
# ---------------------------------------------------------------------------

class TestNormalizeGitHub:

    def test_source_type(self, github_raw):
        item = normalize_to_evidence(github_raw, SourceType.GITHUB)
        assert item.source_type == SourceType.GITHUB

    def test_title_formatted_from_repo_name(self, github_raw):
        item = normalize_to_evidence(github_raw, SourceType.GITHUB)
        assert item.title == "Companies House Matcher"

    def test_description_taken_from_readme(self, github_raw):
        item = normalize_to_evidence(github_raw, SourceType.GITHUB)
        assert "CLI tool" in item.description

    def test_skills_inferred(self, github_raw):
        item = normalize_to_evidence(github_raw, SourceType.GITHUB)
        assert len(item.skills) > 0

    def test_python_in_inferred_skills(self, github_raw):
        item = normalize_to_evidence(github_raw, SourceType.GITHUB)
        assert any(s.name == "Python" for s in item.skills)

    def test_impact_is_none(self, github_raw):
        """impact is BLOCKED for GitHub — must always be None."""
        item = normalize_to_evidence(github_raw, SourceType.GITHUB)
        assert item.impact is None

    def test_impact_none_even_when_readme_has_metrics(self, github_raw):
        """Impact must not be set even if the README contains metric-like language."""
        github_raw["readme"] = (
            "## My Tool\n\n"
            "This tool saved 200 hours and reduced errors by 90%. "
            "Used by 500 clients across 3 continents."
        )
        item = normalize_to_evidence(github_raw, SourceType.GITHUB)
        assert item.impact is None

    def test_date_start_parsed(self, github_raw):
        item = normalize_to_evidence(github_raw, SourceType.GITHUB)
        assert item.date_start == date(2024, 3, 12)

    def test_date_end_parsed(self, github_raw):
        item = normalize_to_evidence(github_raw, SourceType.GITHUB)
        assert item.date_end == date(2024, 7, 4)

    def test_source_url_present(self, github_raw):
        item = normalize_to_evidence(github_raw, SourceType.GITHUB)
        assert item.source_url == "https://github.com/ali/companies-house-matcher"

    def test_proof_type_is_link(self, github_raw):
        item = normalize_to_evidence(github_raw, SourceType.GITHUB)
        assert item.proof_type == ProofType.LINK

    def test_confidence_in_valid_range(self, github_raw):
        item = normalize_to_evidence(github_raw, SourceType.GITHUB)
        assert 0.10 <= item.confidence_score <= 1.0

    def test_confidence_penalised_for_inferred_fields(self, github_raw):
        item = normalize_to_evidence(github_raw, SourceType.GITHUB)
        assert item.confidence_score < 1.0

    def test_private_repo_penalises_confidence(self, github_raw):
        public_item  = normalize_to_evidence(github_raw, SourceType.GITHUB)
        private_raw  = {**github_raw, "visibility": "private"}
        private_item = normalize_to_evidence(private_raw, SourceType.GITHUB)
        assert private_item.confidence_score < public_item.confidence_score

    def test_missing_name_raises_ingestion_error(self):
        with pytest.raises(IngestionError) as exc_info:
            normalize_to_evidence({"readme": "some content"}, SourceType.GITHUB)
        assert len(exc_info.value.failures) > 0

    def test_missing_readme_and_description_raises_ingestion_error(self):
        with pytest.raises(IngestionError):
            normalize_to_evidence({"name": "my-repo"}, SourceType.GITHUB)

    def test_string_source_type_accepted(self, github_raw):
        """Source type may be passed as a plain string."""
        item = normalize_to_evidence(github_raw, "GitHub")
        assert item.source_type == SourceType.GITHUB


# ---------------------------------------------------------------------------
# LinkedIn tests
# ---------------------------------------------------------------------------

class TestNormalizeLinkedIn:

    def test_source_type(self, linkedin_raw):
        item = normalize_to_evidence(linkedin_raw, SourceType.LINKEDIN)
        assert item.source_type == SourceType.LINKEDIN

    def test_title_includes_company(self, linkedin_raw):
        item = normalize_to_evidence(linkedin_raw, SourceType.LINKEDIN)
        assert "Sopher + Co LLP" in item.title

    def test_description_joined_from_bullets(self, linkedin_raw):
        item = normalize_to_evidence(linkedin_raw, SourceType.LINKEDIN)
        assert "SQLite" in item.description

    def test_impact_extracted_verbatim(self, linkedin_raw):
        item = normalize_to_evidence(linkedin_raw, SourceType.LINKEDIN)
        assert item.impact is not None

    def test_impact_contains_metric(self, linkedin_raw):
        item = normalize_to_evidence(linkedin_raw, SourceType.LINKEDIN)
        assert "10 hour" in item.impact.lower()

    def test_impact_none_when_no_metric_present(self):
        """No impact signal in description → impact must be None."""
        raw = {
            "title":   "Intern",
            "company": "Acme Corp",
            "bullets": ["Assisted with various tasks.", "Attended meetings."],
        }
        item = normalize_to_evidence(raw, SourceType.LINKEDIN)
        assert item.impact is None

    def test_soft_skills_excluded(self, linkedin_raw):
        item = normalize_to_evidence(linkedin_raw, SourceType.LINKEDIN)
        skill_names = {s.name for s in item.skills}
        assert "Communication" not in skill_names
        assert "Teamwork"      not in skill_names

    def test_technical_skills_included(self, linkedin_raw):
        item = normalize_to_evidence(linkedin_raw, SourceType.LINKEDIN)
        skill_names = {s.name for s in item.skills}
        assert "Python" in skill_names

    def test_date_start_parsed(self, linkedin_raw):
        item = normalize_to_evidence(linkedin_raw, SourceType.LINKEDIN)
        assert item.date_start == date(2024, 6, 1)

    def test_date_end_parsed(self, linkedin_raw):
        item = normalize_to_evidence(linkedin_raw, SourceType.LINKEDIN)
        assert item.date_end == date(2024, 8, 31)

    def test_date_end_none_for_present(self, linkedin_raw):
        linkedin_raw.pop("end_date")
        item = normalize_to_evidence(linkedin_raw, SourceType.LINKEDIN)
        assert item.date_end is None

    def test_source_url_present(self, linkedin_raw):
        item = normalize_to_evidence(linkedin_raw, SourceType.LINKEDIN)
        assert item.source_url == "https://linkedin.com/in/ali-example"

    def test_proof_type_is_link(self, linkedin_raw):
        item = normalize_to_evidence(linkedin_raw, SourceType.LINKEDIN)
        assert item.proof_type == ProofType.LINK

    def test_confidence_in_valid_range(self, linkedin_raw):
        item = normalize_to_evidence(linkedin_raw, SourceType.LINKEDIN)
        assert 0.10 <= item.confidence_score <= 1.0

    def test_confidence_penalised(self, linkedin_raw):
        item = normalize_to_evidence(linkedin_raw, SourceType.LINKEDIN)
        assert item.confidence_score < 1.0

    def test_missing_title_raises_ingestion_error(self):
        with pytest.raises(IngestionError):
            normalize_to_evidence(
                {"company": "Acme", "bullets": ["Did things"]},
                SourceType.LINKEDIN,
            )

    def test_missing_company_raises_ingestion_error(self):
        with pytest.raises(IngestionError):
            normalize_to_evidence(
                {"title": "Intern", "bullets": ["Did things"]},
                SourceType.LINKEDIN,
            )

    def test_missing_description_raises_ingestion_error(self):
        with pytest.raises(IngestionError):
            normalize_to_evidence(
                {"title": "Intern", "company": "Acme"},
                SourceType.LINKEDIN,
            )


# ---------------------------------------------------------------------------
# Manual tests
# ---------------------------------------------------------------------------

class TestNormalizeManual:

    def test_source_type(self, manual_raw):
        item = normalize_to_evidence(manual_raw, SourceType.MANUAL)
        assert item.source_type == SourceType.MANUAL

    def test_title_taken_verbatim(self, manual_raw):
        item = normalize_to_evidence(manual_raw, SourceType.MANUAL)
        assert item.title == manual_raw["title"]

    def test_description_taken_verbatim(self, manual_raw):
        item = normalize_to_evidence(manual_raw, SourceType.MANUAL)
        assert "regex" in item.description.lower()

    def test_impact_taken_verbatim(self, manual_raw):
        item = normalize_to_evidence(manual_raw, SourceType.MANUAL)
        assert item.impact == manual_raw["impact"]

    def test_impact_not_modified(self, manual_raw):
        """The exact string provided must be stored — no rewrites."""
        item = normalize_to_evidence(manual_raw, SourceType.MANUAL)
        assert item.impact == "100% accuracy on a 50-patient NHS evaluation dataset."

    def test_skills_sourced_from_user(self, manual_raw):
        item = normalize_to_evidence(manual_raw, SourceType.MANUAL)
        assert {s.name for s in item.skills} == {
            "Python", "Regex", "NLP", "LLM Integration", "Clinical Data"
        }

    def test_tags_sourced_from_user(self, manual_raw):
        item = normalize_to_evidence(manual_raw, SourceType.MANUAL)
        assert "hackathon" in item.tags

    def test_skills_inferred_when_not_provided(self):
        """When skills are absent, they are inferred from description with a penalty."""
        raw = {
            "title":       "Built a Python NLP pipeline",
            "description": (
                "Developed a Python-based NLP pipeline using regex and LLM integration "
                "to extract structured data from unstructured text documents. "
                "Processed over 1000 records with high accuracy in a single afternoon session."
            ),
        }
        item = normalize_to_evidence(raw, SourceType.MANUAL)
        skill_names = {s.name for s in item.skills}
        assert "Python" in skill_names
        assert item.confidence_score < 1.0

    def test_date_start_parsed(self, manual_raw):
        item = normalize_to_evidence(manual_raw, SourceType.MANUAL)
        assert item.date_start == date(2024, 11, 15)

    def test_date_end_parsed(self, manual_raw):
        item = normalize_to_evidence(manual_raw, SourceType.MANUAL)
        assert item.date_end == date(2024, 11, 16)

    def test_date_start_none_when_not_provided(self):
        raw = {
            "title":       "Some project",
            "description": "A well-described project with enough words to avoid the short-description penalty.",
        }
        item = normalize_to_evidence(raw, SourceType.MANUAL)
        assert item.date_start is None

    def test_proof_notes_preserved(self, manual_raw):
        item = normalize_to_evidence(manual_raw, SourceType.MANUAL)
        assert item.proof_notes is not None

    def test_confidence_in_valid_range(self, manual_raw):
        item = normalize_to_evidence(manual_raw, SourceType.MANUAL)
        assert 0.10 <= item.confidence_score <= 1.0

    def test_confidence_high_for_complete_entry(self, manual_raw):
        item = normalize_to_evidence(manual_raw, SourceType.MANUAL)
        assert item.confidence_score >= 0.75

    def test_missing_title_raises_ingestion_error(self):
        with pytest.raises(IngestionError):
            normalize_to_evidence({"description": "Some work"}, SourceType.MANUAL)

    def test_missing_description_raises_ingestion_error(self):
        with pytest.raises(IngestionError):
            normalize_to_evidence({"title": "Some project"}, SourceType.MANUAL)


# ---------------------------------------------------------------------------
# Shared integrity tests
# ---------------------------------------------------------------------------

class TestBugFixes:
    """
    Regression tests for the three identified bugs.

    1. pushed_at silent None → must populate ingestion_warnings and penalise confidence
    2. Impact regex false positives → sentences without a real outcome must not trigger
    3. Skill substring collisions → short keywords must not match inside longer words
    """

    # ------------------------------------------------------------------
    # Bug 1 — pushed_at validation
    # ------------------------------------------------------------------

    def test_pushed_at_missing_sets_date_end_none(self, github_raw):
        github_raw.pop("pushed_at", None)
        item = normalize_to_evidence(github_raw, SourceType.GITHUB)
        assert item.date_end is None

    def test_pushed_at_missing_populates_ingestion_warning(self, github_raw):
        github_raw.pop("pushed_at", None)
        item = normalize_to_evidence(github_raw, SourceType.GITHUB)
        assert len(item.ingestion_warnings) > 0
        assert any("pushed_at" in w for w in item.ingestion_warnings)

    def test_pushed_at_missing_penalises_confidence_more_than_present(self, github_raw):
        item_with    = normalize_to_evidence(github_raw, SourceType.GITHUB)
        no_push_raw  = {**github_raw}
        no_push_raw.pop("pushed_at", None)
        item_without = normalize_to_evidence(no_push_raw, SourceType.GITHUB)
        assert item_without.confidence_score < item_with.confidence_score

    def test_pushed_at_unparseable_sets_date_end_none(self, github_raw):
        github_raw["pushed_at"] = "not-a-date"
        item = normalize_to_evidence(github_raw, SourceType.GITHUB)
        assert item.date_end is None

    def test_pushed_at_unparseable_populates_ingestion_warning(self, github_raw):
        github_raw["pushed_at"] = "not-a-date"
        item = normalize_to_evidence(github_raw, SourceType.GITHUB)
        assert any("pushed_at" in w for w in item.ingestion_warnings)

    def test_pushed_at_valid_has_no_ingestion_warning(self, github_raw):
        item = normalize_to_evidence(github_raw, SourceType.GITHUB)
        assert not any("pushed_at" in w for w in item.ingestion_warnings)

    def test_normal_items_have_empty_ingestion_warnings(self, linkedin_raw):
        item = normalize_to_evidence(linkedin_raw, SourceType.LINKEDIN)
        assert item.ingestion_warnings == []

    # ------------------------------------------------------------------
    # Bug 2 — Impact regex false positives
    # ------------------------------------------------------------------

    def test_impact_not_extracted_from_assignment_sentence(self):
        """'assigned to 5 teams' has a number + count noun but no outcome verb → not impact."""
        raw = {
            "title":   "Project Lead",
            "company": "Acme",
            "bullets": ["Assigned to 5 teams across the organisation."],
        }
        item = normalize_to_evidence(raw, SourceType.LINKEDIN)
        assert item.impact is None

    def test_impact_not_extracted_from_bare_verb_no_quantity(self):
        """'reduced complexity' has an outcome verb but no quantity → not impact."""
        raw = {
            "title":   "Engineer",
            "company": "Acme",
            "bullets": ["Reduced complexity of the legacy codebase significantly."],
        }
        item = normalize_to_evidence(raw, SourceType.LINKEDIN)
        assert item.impact is None

    def test_impact_not_extracted_from_bare_accuracy_mention(self):
        """'checked for accuracy' contains the word accuracy but is not an outcome."""
        raw = {
            "title":   "Analyst",
            "company": "Acme",
            "bullets": ["Reviewed data entries for accuracy and completeness."],
        }
        item = normalize_to_evidence(raw, SourceType.LINKEDIN)
        assert item.impact is None

    def test_impact_not_extracted_from_improved_without_quantity(self):
        """'improved performance' alone is not an outcome — no metric attached."""
        raw = {
            "title":   "Dev",
            "company": "Acme",
            "bullets": ["Improved performance of the authentication service."],
        }
        item = normalize_to_evidence(raw, SourceType.LINKEDIN)
        assert item.impact is None

    def test_impact_extracted_for_percentage(self):
        """Percentage is a tier-1 signal and sufficient alone."""
        raw = {
            "title":   "Engineer",
            "company": "Acme",
            "bullets": ["Refactored the pipeline and reduced build times by 40%."],
        }
        item = normalize_to_evidence(raw, SourceType.LINKEDIN)
        assert item.impact is not None
        assert "40%" in item.impact

    def test_impact_extracted_for_multiplier(self):
        """'3x' is a tier-1 signal and sufficient alone."""
        raw = {
            "title":   "Engineer",
            "company": "Acme",
            "bullets": ["Optimised the query layer, achieving 3x throughput improvement."],
        }
        item = normalize_to_evidence(raw, SourceType.LINKEDIN)
        assert item.impact is not None

    def test_impact_extracted_for_zero_defect(self):
        """'zero errors' is a tier-1 signal."""
        raw = {
            "title":   "QA",
            "company": "Acme",
            "bullets": ["Released the module with zero errors in production."],
        }
        item = normalize_to_evidence(raw, SourceType.LINKEDIN)
        assert item.impact is not None

    def test_impact_extracted_for_outcome_verb_plus_quantity(self):
        """Outcome verb + concrete quantity satisfies tier-2."""
        raw = {
            "title":   "Intern",
            "company": "Acme",
            "bullets": ["Automated the reporting pipeline, saving 8 hours of analyst work per week."],
        }
        item = normalize_to_evidence(raw, SourceType.LINKEDIN)
        assert item.impact is not None
        assert "8 hour" in item.impact.lower()

    # ------------------------------------------------------------------
    # Bug 3 — Skill word-boundary enforcement
    # ------------------------------------------------------------------

    def test_go_not_matched_inside_django(self):
        raw = {
            "title":       "Django Developer",
            "description": "Built web applications using Django and MongoDB.",
        }
        item = normalize_to_evidence(raw, SourceType.MANUAL)
        skill_names = {s.name for s in item.skills}
        assert "Go" not in skill_names

    def test_go_not_matched_inside_mongo(self):
        raw = {
            "title":       "Backend Dev",
            "description": "Worked with MongoDB for data storage.",
        }
        item = normalize_to_evidence(raw, SourceType.MANUAL)
        skill_names = {s.name for s in item.skills}
        assert "Go" not in skill_names

    def test_go_matched_as_standalone_word(self):
        raw = {
            "title":       "Systems Engineer",
            "description": "Wrote backend services in Go for a high-throughput API.",
        }
        item = normalize_to_evidence(raw, SourceType.MANUAL)
        skill_names = {s.name for s in item.skills}
        assert "Go" in skill_names

    def test_java_not_matched_inside_javascript(self):
        raw = {
            "title":       "Frontend Developer",
            "description": "Built interactive UIs using JavaScript and TypeScript.",
        }
        item = normalize_to_evidence(raw, SourceType.MANUAL)
        skill_names = {s.name for s in item.skills}
        assert "Java" not in skill_names

    def test_java_matched_as_standalone_word(self):
        raw = {
            "title":       "Backend Dev",
            "description": "Implemented REST APIs in Java using Spring Boot.",
        }
        item = normalize_to_evidence(raw, SourceType.MANUAL)
        skill_names = {s.name for s in item.skills}
        assert "Java" in skill_names

    def test_rust_not_matched_inside_trusted(self):
        raw = {
            "title":       "Engineer",
            "description": "Built a trusted, robust deployment pipeline.",
        }
        item = normalize_to_evidence(raw, SourceType.MANUAL)
        skill_names = {s.name for s in item.skills}
        assert "Rust" not in skill_names

    def test_rust_matched_as_standalone_word(self):
        raw = {
            "title":       "Systems Programmer",
            "description": "Wrote a memory-safe networking library in Rust.",
        }
        item = normalize_to_evidence(raw, SourceType.MANUAL)
        skill_names = {s.name for s in item.skills}
        assert "Rust" in skill_names

    def test_git_not_matched_inside_digital(self):
        raw = {
            "title":       "Analyst",
            "description": "Led a digital transformation initiative for a legitimate enterprise client.",
        }
        item = normalize_to_evidence(raw, SourceType.MANUAL)
        skill_names = {s.name for s in item.skills}
        assert "Git" not in skill_names

    def test_node_not_matched_inside_knowledge(self):
        raw = {
            "title":       "Consultant",
            "description": "Applied domain knowledge to model the business problem.",
        }
        item = normalize_to_evidence(raw, SourceType.MANUAL)
        skill_names = {s.name for s in item.skills}
        assert "Node.js" not in skill_names

    def test_sql_not_matched_inside_postgresql_duplicate(self):
        """If PostgreSQL is matched, SQL should not also appear as a separate skill."""
        raw = {
            "title":       "Data Engineer",
            "description": "Designed and optimised PostgreSQL schemas for a reporting pipeline.",
        }
        item = normalize_to_evidence(raw, SourceType.MANUAL)
        skill_names = {s.name for s in item.skills}
        # PostgreSQL should match; SQL may also match as a standalone substring
        # in "PostgreSQL" only if word boundaries are not enforced — verify it doesn't
        assert "PostgreSQL" in skill_names
        # "SQL" as \bSQL\b should NOT match inside "PostgreSQL" because
        # "S" in "PostgreSQL" is not at a word boundary
        assert "SQL" not in skill_names

    def test_confidence_floor_never_breached(self):
        """Even a maximally sparse entry must not score below 0.10."""
        raw = {"title": "Helped with project", "description": "Did some work."}
        item = normalize_to_evidence(raw, SourceType.MANUAL)
        assert item.confidence_score >= 0.10

    def test_sparse_entry_still_returns_evidence_item(self):
        raw = {"title": "Helped with project", "description": "Did some work."}
        item = normalize_to_evidence(raw, SourceType.MANUAL)
        assert item.title == "Helped with project"

    def test_unknown_source_type_raises_value_error(self):
        with pytest.raises(ValueError, match="Unknown source_type"):
            normalize_to_evidence({"title": "x"}, "Twitter")

    def test_ingestion_error_carries_failure_list(self):
        with pytest.raises(IngestionError) as exc_info:
            normalize_to_evidence({}, SourceType.GITHUB)
        assert isinstance(exc_info.value.failures, list)
        assert len(exc_info.value.failures) > 0

    def test_created_at_and_updated_at_stamped(self, github_raw):
        item = normalize_to_evidence(github_raw, SourceType.GITHUB)
        assert item.created_at is not None
        assert item.updated_at is not None
        assert item.created_at == item.updated_at

    def test_id_assigned_as_uuid_string(self, manual_raw):
        item = normalize_to_evidence(manual_raw, SourceType.MANUAL)
        assert isinstance(item.id, str)
        assert len(item.id) == 36  # standard UUID format

    @pytest.mark.parametrize("source_type", [
        SourceType.GITHUB, SourceType.LINKEDIN, SourceType.MANUAL
    ])
    def test_confidence_always_in_range(self, source_type, github_raw, linkedin_raw, manual_raw):
        raw_map = {
            SourceType.GITHUB:   github_raw,
            SourceType.LINKEDIN: linkedin_raw,
            SourceType.MANUAL:   manual_raw,
        }
        item = normalize_to_evidence(raw_map[source_type], source_type)
        assert 0.10 <= item.confidence_score <= 1.0
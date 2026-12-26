from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any, cast

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.database.repositories.resume_builder_repository import ResumeBuilderRepository
from app.domain.errors import ValidationRequestError
from app.schemas.resume_builder_schema import (
    DEFAULT_SECTION_ORDER,
    BuilderModel,
    CombinedSection,
    CustomSection,
    EducationEntry,
    EntryRef,
    InstructionItem,
    LinkItem,
    OriginalContent,
    PersonalInfo,
    ResumePreferences,
    ResumeSnapshot,
    ResumeUpdateRequest,
    SectionConfiguration,
)
from app.services.resume_builder_history import (
    ELIGIBLE_INPUT_FIELDS,
    extract_resume_history_values,
    validate_field_key,
)
from app.services.resume_builder_sections import (
    known_section_ids,
    normalize_section_configuration,
    section_entry_ids,
    validate_ready_for_generation,
)
from app.services.resume_builder_versions import (
    build_snapshot,
    should_create_snapshot,
)


def _content(**overrides: Any) -> OriginalContent:
    data: dict[str, Any] = {
        "education": [
            {"id": "edu-1", "institution": "University A", "degree": "B.S."},
            {"id": "edu-2", "institution": "University B"},
        ],
        "experience": [{"id": "exp-1", "company": "Acme", "job_title": "Engineer"}],
        "projects": [{"id": "proj-1", "name": "Project", "technologies": ["Python"]}],
        "custom_sections": [
            {
                "id": "custom_awards",
                "heading": "Awards",
                "entries": [{"id": "award-1", "organization": "Org"}],
            }
        ],
    }
    data.update(overrides)
    return OriginalContent.model_validate(data)


def _fields(error: ValidationRequestError) -> dict[str, str]:
    assert error.details is not None
    fields = error.details["fields"]
    assert isinstance(fields, dict)
    return fields


# ---- schema -------------------------------------------------------------
def test_preferences_defaults_and_validation() -> None:
    preferences = ResumePreferences()
    assert preferences.page_count == 1
    assert preferences.page_size == "A4"
    assert preferences.orientation == "portrait"
    assert preferences.layout == "single_column"
    assert preferences.font == "Inter"
    assert preferences.colors.palette == "professional_blue"
    assert preferences.colors.primary == "#1E3A5F"
    assert preferences.resume_purpose == "general_professional"

    for payload, message in (
        ({"font": "Comic Sans"}, "Input should be"),
        ({"page_count": 4}, "Input should be"),
        ({"orientation": "diagonal"}, "Input should be"),
        (
            {"resume_purpose": "other", "custom_purpose": ""},
            "Describe the custom resume purpose.",
        ),
        ({"colors": {"primary": "123456"}}, "HEX"),
        ({"job_description": "x" * 50_001}, "at most 50000"),
    ):
        with pytest.raises(Exception) as exc_info:
            ResumePreferences.model_validate(payload)
        assert message in str(exc_info.value)
    assert (
        ResumePreferences.model_validate(
            {
                "colors": {"primary": "#abcdef"},
                "resume_purpose": "other",
                "custom_purpose": "Design",
            }
        ).colors.primary
        == "#ABCDEF"
    )


def test_schema_field_validation_messages() -> None:
    with pytest.raises(Exception, match="valid email"):
        PersonalInfo.model_validate({"email": "ada@invalid"})
    with pytest.raises(Exception, match="valid URL"):
        PersonalInfo.model_validate({"linkedin_url": "ftp://example.com/ada"})
    with pytest.raises(Exception, match="valid URL"):
        LinkItem.model_validate({"id": "link-1", "label": "Site", "url": "not a url"})
    assert PersonalInfo.model_validate({}).full_name == ""

    with pytest.raises(Exception, match="YYYY-MM"):
        EducationEntry.model_validate({"id": "e1", "start_date": "2024-13"})
    with pytest.raises(Exception, match="End date"):
        EducationEntry.model_validate({"id": "e1", "start_date": "2024-06", "end_date": "2024-05"})
    with pytest.raises(Exception, match="currently pursuing"):
        EducationEntry.model_validate(
            {"id": "e1", "end_date": "2024-05", "currently_pursuing": True}
        )

    with pytest.raises(ValidationError):
        CustomSection.model_validate({"id": "custom_1", "heading": "   "})
    with pytest.raises(ValidationError):
        CustomSection.model_validate({"id": "wrong_prefix", "heading": "Awards"})
    with pytest.raises(Exception, match="duplicate id"):
        CustomSection.model_validate(
            {
                "id": "custom_1",
                "heading": "Awards",
                "entries": [{"id": "e1"}, {"id": "e1"}],
            }
        )
    assert CustomSection.model_validate({"id": "custom_1", "heading": "Awards"}).heading == "Awards"

    with pytest.raises(ValidationError):
        ResumeSnapshot.model_validate({"resume_name": "", "status": "draft"})
    with pytest.raises(Exception, match="only once"):
        SectionConfiguration.model_validate({"section_order": ["summary", "summary"]})
    with pytest.raises(Exception, match="only once"):
        SectionConfiguration.model_validate({"hidden_sections": ["summary", "summary"]})
    with pytest.raises(Exception, match="same section twice"):
        CombinedSection.model_validate(
            {
                "id": "combo_1",
                "heading": "Combined",
                "section_ids": ["education", "education"],
            }
        )
    with pytest.raises(Exception, match="same entry twice"):
        CombinedSection.model_validate(
            {
                "id": "combo_1",
                "heading": "Combined",
                "section_ids": ["education", "projects"],
                "entry_order": [
                    {"section_id": "education", "entry_id": "edu-1"},
                    {"section_id": "education", "entry_id": "edu-1"},
                ],
            }
        )
    with pytest.raises(Exception, match="duplicate id"):
        OriginalContent.model_validate(
            {
                "education": [{"id": "same"}, {"id": "same"}],
            }
        )
    with pytest.raises(ValidationError):
        BuilderModel.model_validate({"anything": 1})


def test_snapshot_round_trip() -> None:
    content = _content()
    preferences = ResumePreferences(target_role="Backend Engineer")
    configuration = normalize_section_configuration(
        SectionConfiguration(section_order=list(DEFAULT_SECTION_ORDER)), content
    )
    snapshot = build_snapshot(
        resume_name="Resume",
        status="draft",
        preferences=preferences,
        instructions=[InstructionItem(id="i-1", text="Keep it concise")],
        content=content,
        section_configuration=configuration,
    )
    restored = ResumeSnapshot.model_validate(snapshot.model_dump(mode="json"))
    assert restored == snapshot
    assert restored.original_content.education[0].id == "edu-1"
    assert restored.preferences.target_role == "Backend Engineer"


def test_update_request_optional_fields() -> None:
    empty = ResumeUpdateRequest.model_validate({})
    assert empty.resume_name is None
    assert empty.expected_revision_number is None
    assert empty.create_version is False
    update = ResumeUpdateRequest.model_validate(
        {"resume_name": " Renamed ", "expected_revision_number": 3, "create_version": True}
    )
    assert update.resume_name == "Renamed"
    assert update.expected_revision_number == 3
    assert update.create_version is True
    with pytest.raises(ValidationError):
        ResumeUpdateRequest.model_validate({"expected_revision_number": 0})
    with pytest.raises(Exception, match="duplicate id"):
        ResumeUpdateRequest.model_validate(
            {
                "instructions": [
                    {"id": "dup", "text": "A"},
                    {"id": "dup", "text": "B"},
                ]
            }
        )


# ---- section normalization ---------------------------------------------
def test_section_helpers_identify_sections_and_entries() -> None:
    content = _content()
    assert section_entry_ids(content, "education") == ["edu-1", "edu-2"]
    assert section_entry_ids(content, "experience") == ["exp-1"]
    assert section_entry_ids(content, "custom_awards") == ["award-1"]
    assert section_entry_ids(content, "summary") == []
    assert "custom_awards" in known_section_ids(content)
    assert "personal_info" in known_section_ids(content)


def test_normalize_configuration_appends_missing_sections_and_entries() -> None:
    content = _content()
    configuration = normalize_section_configuration(
        SectionConfiguration(
            section_order=["summary", "personal_info"],
            hidden_sections=["summary", "combo_1"],
            custom_headings={"education": "Academic Background", "custom_awards": "Honors"},
            combined_sections=[
                CombinedSection(
                    id="combo_1",
                    heading="Highlights",
                    section_ids=["education", "projects", "custom_awards"],
                    entry_order=[
                        EntryRef(section_id="projects", entry_id="proj-1"),
                        EntryRef(section_id="education", entry_id="edu-2"),
                    ],
                )
            ],
        ),
        content,
    )
    assert configuration.section_order[:2] == ["summary", "personal_info"]
    assert configuration.section_order[-1] == "custom_awards"
    for section_id in DEFAULT_SECTION_ORDER:
        assert section_id in configuration.section_order
    assert configuration.combined_sections[0].entry_order == [
        EntryRef(section_id="projects", entry_id="proj-1"),
        EntryRef(section_id="education", entry_id="edu-2"),
        EntryRef(section_id="education", entry_id="edu-1"),
        EntryRef(section_id="custom_awards", entry_id="award-1"),
    ]
    assert configuration.hidden_sections == ["summary", "combo_1"]
    assert configuration.custom_headings["education"] == "Academic Background"

    # Entries added later are appended so no entry is dropped from the combined view.
    content.education.append(EducationEntry(id="edu-3"))
    renormalized = normalize_section_configuration(configuration, content)
    assert renormalized.combined_sections[0].entry_order[-1] == EntryRef(
        section_id="education", entry_id="edu-3"
    )


def test_normalize_configuration_reports_field_specific_errors() -> None:
    content = _content()

    with pytest.raises(ValidationRequestError) as exc_info:
        normalize_section_configuration(
            SectionConfiguration(section_order=["personal_info", "bogus"]), content
        )
    assert _fields(exc_info.value) == {
        "section_configuration.section_order.1": "Unknown section identifier: bogus."
    }

    with pytest.raises(ValidationRequestError) as exc_info:
        normalize_section_configuration(
            SectionConfiguration(custom_headings={"bogus": "Title"}), content
        )
    assert (
        "unknown section" in _fields(exc_info.value)["section_configuration.custom_headings.bogus"]
    )

    with pytest.raises(ValidationRequestError) as exc_info:
        normalize_section_configuration(
            SectionConfiguration(hidden_sections=["skills", "bogus"]), content
        )
    assert _fields(exc_info.value) == {
        "section_configuration.hidden_sections.1": "Unknown section identifier: bogus."
    }

    with pytest.raises(ValidationRequestError) as exc_info:
        normalize_section_configuration(
            SectionConfiguration(
                combined_sections=[
                    CombinedSection(
                        id="combo_1",
                        heading="Bad",
                        section_ids=["skills", "summary"],
                    )
                ]
            ),
            content,
        )
    fields = _fields(exc_info.value)
    assert fields["section_configuration.combined_sections.0.section_ids.0"] == (
        "The skills section cannot be combined."
    )
    assert fields["section_configuration.combined_sections.0.section_ids.1"] == (
        "The summary section cannot be combined."
    )

    with pytest.raises(ValidationRequestError) as exc_info:
        normalize_section_configuration(
            SectionConfiguration(
                combined_sections=[
                    CombinedSection(
                        id="combo_1",
                        heading="Bad Ref",
                        section_ids=["education", "projects"],
                        entry_order=[
                            EntryRef(section_id="education", entry_id="missing"),
                            EntryRef(section_id="experience", entry_id="exp-1"),
                        ],
                    )
                ]
            ),
            content,
        )
    fields = _fields(exc_info.value)
    assert "no longer exists" in fields["section_configuration.combined_sections.0.entry_order.0"]
    assert (
        "not part of this combination"
        in fields["section_configuration.combined_sections.0.entry_order.1"]
    )

    with pytest.raises(ValidationRequestError) as exc_info:
        normalize_section_configuration(
            SectionConfiguration(
                combined_sections=[
                    CombinedSection(
                        id="combo_1",
                        heading="One",
                        section_ids=["education", "projects"],
                    ),
                    CombinedSection(
                        id="combo_2",
                        heading="Two",
                        section_ids=["education", "projects"],
                    ),
                ]
            ),
            content,
        )
    fields = _fields(exc_info.value)
    assert (
        "already part of another combined section"
        in fields["section_configuration.combined_sections.1.section_ids.0"]
    )
    assert (
        "already part of another combined section"
        in fields["section_configuration.combined_sections.1.section_ids.1"]
    )


def test_ready_for_generation_validation() -> None:
    with pytest.raises(ValidationRequestError) as exc_info:
        validate_ready_for_generation(OriginalContent())
    fields = _fields(exc_info.value)
    assert fields["original_content.personal_info.full_name"]
    assert fields["original_content.personal_info.email"]

    validate_ready_for_generation(
        OriginalContent.model_validate(
            {"personal_info": {"full_name": "Ada", "phone": "+1 555 0100"}}
        )
    )
    validate_ready_for_generation(
        OriginalContent.model_validate(
            {"personal_info": {"full_name": "Ada", "email": "ada@example.com"}}
        )
    )


# ---- snapshot policy ----------------------------------------------------
class _VersionStub:
    def __init__(self, created_at: datetime) -> None:
        self.created_at = created_at


def _repo_with_latest(latest: Any) -> ResumeBuilderRepository:
    repo = SimpleNamespace(get_latest_version=lambda _resume_id: latest)
    return cast(ResumeBuilderRepository, repo)


def test_snapshot_policy_force_every_n_and_interval() -> None:
    settings = Settings(resume_snapshot_every_revisions=10, resume_snapshot_interval_minutes=5)
    now = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)
    fresh_repo = _repo_with_latest(_VersionStub(now - timedelta(minutes=1)))

    assert (
        should_create_snapshot(
            repo=fresh_repo,
            resume_id="r",
            new_revision=3,
            now=now,
            settings=settings,
            force=True,
        )
        is True
    )
    assert (
        should_create_snapshot(
            repo=fresh_repo, resume_id="r", new_revision=3, now=now, settings=settings
        )
        is False
    )
    assert (
        should_create_snapshot(
            repo=fresh_repo, resume_id="r", new_revision=10, now=now, settings=settings
        )
        is True
    )
    assert (
        should_create_snapshot(
            repo=_repo_with_latest(None),
            resume_id="r",
            new_revision=2,
            now=now,
            settings=settings,
        )
        is True
    )

    # SQLite-style naive timestamps are treated as UTC.
    old_naive = (now - timedelta(minutes=6)).replace(tzinfo=None)
    assert (
        should_create_snapshot(
            repo=_repo_with_latest(_VersionStub(old_naive)),
            resume_id="r",
            new_revision=2,
            now=now,
            settings=settings,
        )
        is True
    )
    at_boundary = now - timedelta(minutes=5)
    assert (
        should_create_snapshot(
            repo=_repo_with_latest(_VersionStub(at_boundary)),
            resume_id="r",
            new_revision=2,
            now=now,
            settings=settings,
        )
        is True
    )
    just_inside = now - timedelta(minutes=4, seconds=59)
    assert (
        should_create_snapshot(
            repo=_repo_with_latest(_VersionStub(just_inside)),
            resume_id="r",
            new_revision=2,
            now=now,
            settings=settings,
        )
        is False
    )


# ---- input history ------------------------------------------------------
def test_eligible_field_allowlist_excludes_sensitive_fields() -> None:
    assert "preferences.target_role" in ELIGIBLE_INPUT_FIELDS
    assert "projects.technologies" in ELIGIBLE_INPUT_FIELDS
    assert "custom_sections.organization" in ELIGIBLE_INPUT_FIELDS
    for sensitive in (
        "personal_info.email",
        "personal_info.phone",
        "personal_info.linkedin_url",
        "personal_info.github_url",
        "personal_info.portfolio_url",
        "personal_info.website_url",
        "personal_info.other_links",
        "references.contact_details",
        "references.name",
        "preferences.job_description",
    ):
        assert sensitive not in ELIGIBLE_INPUT_FIELDS
        with pytest.raises(ValidationRequestError) as exc_info:
            validate_field_key(sensitive)
        assert "field_key" in _fields(exc_info.value)
    assert validate_field_key("languages.language") == "languages.language"


def test_extract_resume_history_values_uses_only_eligible_fields() -> None:
    content = OriginalContent.model_validate(
        {
            "personal_info": {
                "full_name": "Ada Lovelace",
                "email": "ada@example.com",
                "phone": "+1 555 0100",
                "location": "London",
                "linkedin_url": "https://linkedin.com/in/ada",
                "other_links": [{"id": "l1", "label": "Site", "url": "https://ada.example.com"}],
            },
            "education": [
                {
                    "id": "edu-1",
                    "institution": "University of London",
                    "degree": "B.S. Computer Science",
                    "specialization": "Distributed Systems",
                    "location": "London",
                }
            ],
            "experience": [
                {
                    "id": "exp-1",
                    "company": "Analytical Engines",
                    "job_title": "Software Engineer",
                    "employment_type": "Full-time",
                    "location": "Remote",
                }
            ],
            "internships": [{"id": "int-1", "organization": "Difference Labs", "role": "Intern"}],
            "projects": [
                {
                    "id": "proj-1",
                    "name": "ResumeAI",
                    "technologies": ["Python", "React"],
                }
            ],
            "certifications": [
                {"id": "cert-1", "name": "AWS", "organization": "Amazon Web Services"}
            ],
            "achievements": [
                {"id": "ach-1", "title": "Winner", "organization": "Example Hackathon"}
            ],
            "leadership": [
                {"id": "lead-1", "organization": "Computing Society", "position": "President"}
            ],
            "publications": [{"id": "pub-1", "title": "Paper", "journal": "Journal of Systems"}],
            "volunteer_experience": [
                {"id": "vol-1", "organization": "Code Club", "role": "Mentor"}
            ],
            "languages": [{"id": "lang-1", "language": "English"}],
            "custom_sections": [
                {
                    "id": "custom_1",
                    "heading": "Community",
                    "entries": [{"id": "ce-1", "title": "Speaker", "organization": "PyLondon"}],
                }
            ],
        }
    )
    preferences = ResumePreferences(
        target_role="Backend Engineer",
        target_company="Acme",
        target_industry="SaaS",
        job_description="Private job description text",
    )
    pairs = extract_resume_history_values(content=content, preferences=preferences)
    field_keys = {field_key for field_key, _value in pairs}
    assert field_keys <= ELIGIBLE_INPUT_FIELDS
    values = dict(pairs)
    assert values["preferences.target_role"] == "Backend Engineer"
    assert values["personal_info.location"] == "London"
    assert values["education.institution"] == "University of London"
    assert values["experience.company"] == "Analytical Engines"
    assert values["internships.organization"] == "Difference Labs"
    assert values["projects.technologies"] == "React"
    assert values["certifications.organization"] == "Amazon Web Services"
    assert values["achievements.organization"] == "Example Hackathon"
    assert values["leadership.position"] == "President"
    assert values["publications.journal"] == "Journal of Systems"
    assert values["volunteer.organization"] == "Code Club"
    assert values["languages.language"] == "English"
    assert values["custom_sections.organization"] == "PyLondon"
    serialized = " ".join(value for _key, value in pairs)
    for sensitive in (
        "ada@example.com",
        "+1 555 0100",
        "linkedin.com",
        "ada.example.com",
        "Ada Lovelace",
        "Private job description",
    ):
        assert sensitive not in serialized

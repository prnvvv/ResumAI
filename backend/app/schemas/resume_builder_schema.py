from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import urlparse

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
CUSTOM_SECTION_ID_RE = re.compile(r"^custom_[A-Za-z0-9_-]+$")
COMBINED_SECTION_ID_RE = re.compile(r"^combo_[A-Za-z0-9_-]+$")

SUPPORTED_FONTS = (
    "Inter",
    "Arial",
    "Helvetica",
    "Lato",
    "Roboto",
    "Times New Roman",
    "Source Sans Pro",
    "Garamond",
)
SupportedFont = Literal[
    "Inter",
    "Arial",
    "Helvetica",
    "Lato",
    "Roboto",
    "Times New Roman",
    "Source Sans Pro",
    "Garamond",
]

PAGE_COUNTS = (1, 2, 3, "flexible")
PageCount = Literal[1, 2, 3, "flexible"]

RESUME_PURPOSES = (
    "general_professional",
    "software_engineering",
    "it_technology",
    "data_science_analytics",
    "business_management",
    "academic_research",
    "internship",
    "fresher_entry_level",
    "career_transition",
    "creative_design",
    "other",
)
ResumePurpose = Literal[
    "general_professional",
    "software_engineering",
    "it_technology",
    "data_science_analytics",
    "business_management",
    "academic_research",
    "internship",
    "fresher_entry_level",
    "career_transition",
    "creative_design",
    "other",
]

COLOR_PALETTES = (
    "black_white",
    "navy_blue",
    "dark_grey",
    "forest_green",
    "burgundy",
    "professional_blue",
    "custom",
)
ColorPalette = Literal[
    "black_white",
    "navy_blue",
    "dark_grey",
    "forest_green",
    "burgundy",
    "professional_blue",
    "custom",
]

RESUME_STATUSES = ("draft", "ready_for_generation", "archived")
ResumeStatus = Literal["draft", "ready_for_generation", "archived"]

# Sections that contain a list of identifiable entries and can be combined.
COMBINABLE_SECTION_IDS = (
    "education",
    "experience",
    "internships",
    "projects",
    "certifications",
    "achievements",
    "leadership",
    "publications",
    "volunteer",
    "languages",
    "interests",
    "references",
)

DEFAULT_SECTION_ORDER = (
    "personal_info",
    "summary",
    "education",
    "experience",
    "internships",
    "projects",
    "skills",
    "certifications",
    "achievements",
    "leadership",
    "publications",
    "volunteer",
    "languages",
    "interests",
    "references",
)


def _is_http_url(value: str) -> bool:
    if any(char.isspace() for char in value):
        return False
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _require_http_url(value: str, *, message: str = "Enter a valid URL.") -> str:
    if value and not _is_http_url(value):
        raise ValueError(message)
    return value


def _require_email(value: str) -> str:
    if value and (len(value) > 254 or not EMAIL_RE.match(value)):
        raise ValueError("Enter a valid email address.")
    return value


def _require_month(value: str, *, label: str = "Date") -> str:
    if value and not MONTH_RE.match(value):
        raise ValueError(f"{label} must use the YYYY-MM format.")
    return value


def _require_hex(value: str) -> str:
    if not HEX_COLOR_RE.match(value):
        raise ValueError("Enter a colour as a 6-digit HEX value such as #1E3A5F.")
    return value.upper()


def _check_date_range(start_date: str, end_date: str) -> None:
    if start_date and end_date and end_date < start_date:
        raise ValueError("End date must be on or after the start date.")


IdStr = Annotated[
    str,
    StringConstraints(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$"),
]
HeadingStr = Annotated[str, StringConstraints(min_length=1, max_length=100)]


class BuilderModel(BaseModel):
    """Base model for resume builder payloads: strict fields and trimmed strings."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Bullet(BuilderModel):
    id: IdStr
    text: str = Field(default="", max_length=1000)


class LinkItem(BuilderModel):
    id: IdStr
    label: str = Field(default="", max_length=100)
    url: str = Field(default="", max_length=500)

    @field_validator("url")
    @classmethod
    def _valid_url(cls, value: str) -> str:
        return _require_http_url(value)


class ColorPreferences(BuilderModel):
    palette: ColorPalette = "professional_blue"
    primary: str = "#1E3A5F"
    heading: str = "#222222"
    body: str = "#333333"
    sidebar_background: str = "#EEF2F7"

    @field_validator("primary", "heading", "body", "sidebar_background")
    @classmethod
    def _hex_colors(cls, value: str) -> str:
        return _require_hex(value)


class ResumePreferences(BuilderModel):
    page_count: PageCount = 1
    page_size: Literal["A4", "US_Letter"] = "A4"
    orientation: Literal["portrait", "landscape"] = "portrait"
    layout: Literal["single_column", "double_column"] = "single_column"
    sidebar_enabled: bool = False
    density: Literal["compact", "normal", "spacious"] = "normal"
    margin: Literal["narrow", "normal", "wide"] = "normal"
    font: SupportedFont = "Inter"
    font_size: Literal["compact", "standard", "large"] = "standard"
    heading_style: Literal["bold", "uppercase", "minimal"] = "bold"
    name_display_style: Literal["large", "medium", "small"] = "large"
    colors: ColorPreferences = Field(default_factory=ColorPreferences)
    resume_purpose: ResumePurpose = "general_professional"
    custom_purpose: str = Field(default="", max_length=100)
    target_role: str = Field(default="", max_length=200)
    target_industry: str = Field(default="", max_length=200)
    target_company: str = Field(default="", max_length=200)
    job_description: str = Field(default="", max_length=50_000)

    @model_validator(mode="after")
    def _custom_purpose_required(self) -> ResumePreferences:
        if self.resume_purpose == "other" and not self.custom_purpose:
            raise ValueError("Describe the custom resume purpose.")
        return self


class InstructionItem(BuilderModel):
    id: IdStr
    text: Annotated[str, StringConstraints(min_length=1, max_length=1000)]


class PersonalInfo(BuilderModel):
    full_name: str = Field(default="", max_length=150)
    professional_title: str = Field(default="", max_length=150)
    email: str = Field(default="", max_length=254)
    phone: str = Field(default="", max_length=50)
    location: str = Field(default="", max_length=150)
    linkedin_url: str = Field(default="", max_length=500)
    github_url: str = Field(default="", max_length=500)
    portfolio_url: str = Field(default="", max_length=500)
    website_url: str = Field(default="", max_length=500)
    other_links: list[LinkItem] = Field(default_factory=list, max_length=20)

    @field_validator("email")
    @classmethod
    def _valid_email(cls, value: str) -> str:
        return _require_email(value)

    @field_validator("linkedin_url", "github_url", "portfolio_url", "website_url")
    @classmethod
    def _valid_urls(cls, value: str) -> str:
        return _require_http_url(value)

    @model_validator(mode="after")
    def _unique_other_links(self) -> PersonalInfo:
        _ensure_unique_ids(self.other_links, "personal_info.other_links")
        return self


class SummaryContent(BuilderModel):
    summary: str = Field(default="", max_length=5000)
    additional_context: str = Field(default="", max_length=2000)


class EducationEntry(BuilderModel):
    id: IdStr
    institution: str = Field(default="", max_length=200)
    degree: str = Field(default="", max_length=150)
    specialization: str = Field(default="", max_length=150)
    start_date: str = Field(default="", max_length=7)
    end_date: str = Field(default="", max_length=7)
    currently_pursuing: bool = False
    grade: str = Field(default="", max_length=100)
    location: str = Field(default="", max_length=150)
    relevant_coursework: str = Field(default="", max_length=2000)
    additional_details: str = Field(default="", max_length=2000)

    @field_validator("start_date", "end_date")
    @classmethod
    def _valid_dates(cls, value: str) -> str:
        return _require_month(value)

    @model_validator(mode="after")
    def _valid_range(self) -> EducationEntry:
        if self.currently_pursuing and self.end_date:
            raise ValueError("Clear the end date when currently pursuing.")
        _check_date_range(self.start_date, self.end_date)
        return self


class ExperienceEntry(BuilderModel):
    id: IdStr
    company: str = Field(default="", max_length=200)
    job_title: str = Field(default="", max_length=150)
    employment_type: str = Field(default="", max_length=100)
    location: str = Field(default="", max_length=150)
    start_date: str = Field(default="", max_length=7)
    end_date: str = Field(default="", max_length=7)
    currently_working: bool = False
    description: list[Bullet] = Field(default_factory=list, max_length=100)
    achievements: list[Bullet] = Field(default_factory=list, max_length=100)
    technologies: list[str] = Field(default_factory=list, max_length=50)

    @field_validator("start_date", "end_date")
    @classmethod
    def _valid_dates(cls, value: str) -> str:
        return _require_month(value)

    @field_validator("technologies")
    @classmethod
    def _clean_technologies(cls, value: list[str]) -> list[str]:
        return _clean_string_list(value, field_label="technologies", max_item_length=100)

    @model_validator(mode="after")
    def _valid_range(self) -> ExperienceEntry:
        if self.currently_working and self.end_date:
            raise ValueError("Clear the end date when currently working.")
        _check_date_range(self.start_date, self.end_date)
        _ensure_unique_ids(self.description, "experience.description")
        _ensure_unique_ids(self.achievements, "experience.achievements")
        return self


class InternshipEntry(BuilderModel):
    id: IdStr
    organization: str = Field(default="", max_length=200)
    role: str = Field(default="", max_length=150)
    duration: str = Field(default="", max_length=100)
    start_date: str = Field(default="", max_length=7)
    end_date: str = Field(default="", max_length=7)
    description: list[Bullet] = Field(default_factory=list, max_length=100)
    achievements: list[Bullet] = Field(default_factory=list, max_length=100)
    technologies: list[str] = Field(default_factory=list, max_length=50)

    @field_validator("start_date", "end_date")
    @classmethod
    def _valid_dates(cls, value: str) -> str:
        return _require_month(value)

    @field_validator("technologies")
    @classmethod
    def _clean_technologies(cls, value: list[str]) -> list[str]:
        return _clean_string_list(value, field_label="technologies", max_item_length=100)

    @model_validator(mode="after")
    def _valid_range(self) -> InternshipEntry:
        _check_date_range(self.start_date, self.end_date)
        _ensure_unique_ids(self.description, "internships.description")
        _ensure_unique_ids(self.achievements, "internships.achievements")
        return self


class ProjectEntry(BuilderModel):
    id: IdStr
    name: str = Field(default="", max_length=200)
    description: list[Bullet] = Field(default_factory=list, max_length=100)
    technologies: list[str] = Field(default_factory=list, max_length=50)
    project_url: str = Field(default="", max_length=500)
    github_url: str = Field(default="", max_length=500)
    start_date: str = Field(default="", max_length=7)
    end_date: str = Field(default="", max_length=7)
    contributions: list[Bullet] = Field(default_factory=list, max_length=100)
    achievements: list[Bullet] = Field(default_factory=list, max_length=100)

    @field_validator("start_date", "end_date")
    @classmethod
    def _valid_dates(cls, value: str) -> str:
        return _require_month(value)

    @field_validator("project_url", "github_url")
    @classmethod
    def _valid_urls(cls, value: str) -> str:
        return _require_http_url(value)

    @field_validator("technologies")
    @classmethod
    def _clean_technologies(cls, value: list[str]) -> list[str]:
        return _clean_string_list(value, field_label="technologies", max_item_length=100)

    @model_validator(mode="after")
    def _valid_range(self) -> ProjectEntry:
        _check_date_range(self.start_date, self.end_date)
        _ensure_unique_ids(self.description, "projects.description")
        _ensure_unique_ids(self.contributions, "projects.contributions")
        _ensure_unique_ids(self.achievements, "projects.achievements")
        return self


class SkillItem(BuilderModel):
    id: IdStr
    name: str = Field(default="", max_length=100)
    proficiency: Literal["", "beginner", "intermediate", "advanced", "expert"] = ""


class SkillCategory(BuilderModel):
    id: IdStr
    name: str = Field(default="", max_length=100)
    skills: list[SkillItem] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def _unique_skills(self) -> SkillCategory:
        _ensure_unique_ids(self.skills, "skills.skills")
        return self


class CertificationEntry(BuilderModel):
    id: IdStr
    name: str = Field(default="", max_length=200)
    organization: str = Field(default="", max_length=200)
    issue_date: str = Field(default="", max_length=7)
    expiration_date: str = Field(default="", max_length=7)
    credential_id: str = Field(default="", max_length=150)
    credential_url: str = Field(default="", max_length=500)

    @field_validator("issue_date", "expiration_date")
    @classmethod
    def _valid_dates(cls, value: str) -> str:
        return _require_month(value, label="Date")

    @field_validator("credential_url")
    @classmethod
    def _valid_url(cls, value: str) -> str:
        return _require_http_url(value)

    @model_validator(mode="after")
    def _valid_range(self) -> CertificationEntry:
        _check_date_range(self.issue_date, self.expiration_date)
        return self


class AchievementEntry(BuilderModel):
    id: IdStr
    title: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=2000)
    organization: str = Field(default="", max_length=200)
    date: str = Field(default="", max_length=7)
    additional_details: str = Field(default="", max_length=2000)

    @field_validator("date")
    @classmethod
    def _valid_date(cls, value: str) -> str:
        return _require_month(value, label="Date")


class LeadershipEntry(BuilderModel):
    id: IdStr
    organization: str = Field(default="", max_length=200)
    position: str = Field(default="", max_length=150)
    start_date: str = Field(default="", max_length=7)
    end_date: str = Field(default="", max_length=7)
    currently_active: bool = False
    description: list[Bullet] = Field(default_factory=list, max_length=100)
    contributions: list[Bullet] = Field(default_factory=list, max_length=100)
    achievements: list[Bullet] = Field(default_factory=list, max_length=100)

    @field_validator("start_date", "end_date")
    @classmethod
    def _valid_dates(cls, value: str) -> str:
        return _require_month(value)

    @model_validator(mode="after")
    def _valid_range(self) -> LeadershipEntry:
        if self.currently_active and self.end_date:
            raise ValueError("Clear the end date when currently active.")
        _check_date_range(self.start_date, self.end_date)
        _ensure_unique_ids(self.description, "leadership.description")
        _ensure_unique_ids(self.contributions, "leadership.contributions")
        _ensure_unique_ids(self.achievements, "leadership.achievements")
        return self


class PublicationEntry(BuilderModel):
    id: IdStr
    title: str = Field(default="", max_length=300)
    authors: str = Field(default="", max_length=500)
    journal: str = Field(default="", max_length=200)
    publication_date: str = Field(default="", max_length=7)
    doi_url: str = Field(default="", max_length=500)
    description: str = Field(default="", max_length=3000)

    @field_validator("publication_date")
    @classmethod
    def _valid_date(cls, value: str) -> str:
        return _require_month(value, label="Publication date")

    @field_validator("doi_url")
    @classmethod
    def _valid_doi_or_url(cls, value: str) -> str:
        if value and not (DOI_RE.match(value) or _is_http_url(value)):
            raise ValueError("Enter a DOI (10.xxxx/...) or a valid http(s) URL.")
        return value


class VolunteerEntry(BuilderModel):
    id: IdStr
    organization: str = Field(default="", max_length=200)
    role: str = Field(default="", max_length=150)
    duration: str = Field(default="", max_length=100)
    start_date: str = Field(default="", max_length=7)
    end_date: str = Field(default="", max_length=7)
    description: list[Bullet] = Field(default_factory=list, max_length=100)
    contributions: list[Bullet] = Field(default_factory=list, max_length=100)

    @field_validator("start_date", "end_date")
    @classmethod
    def _valid_dates(cls, value: str) -> str:
        return _require_month(value)

    @model_validator(mode="after")
    def _valid_range(self) -> VolunteerEntry:
        _check_date_range(self.start_date, self.end_date)
        _ensure_unique_ids(self.description, "volunteer.description")
        _ensure_unique_ids(self.contributions, "volunteer.contributions")
        return self


class LanguageEntry(BuilderModel):
    id: IdStr
    language: str = Field(default="", max_length=100)
    proficiency: str = Field(default="", max_length=50)


class InterestEntry(BuilderModel):
    id: IdStr
    name: str = Field(default="", max_length=100)


class ReferenceEntry(BuilderModel):
    id: IdStr
    name: str = Field(default="", max_length=150)
    designation: str = Field(default="", max_length=150)
    organization: str = Field(default="", max_length=200)
    contact_details: str = Field(default="", max_length=300)


class CustomSectionEntry(BuilderModel):
    id: IdStr
    title: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=3000)
    organization: str = Field(default="", max_length=200)
    start_date: str = Field(default="", max_length=7)
    end_date: str = Field(default="", max_length=7)
    links: list[LinkItem] = Field(default_factory=list, max_length=20)
    bullets: list[Bullet] = Field(default_factory=list, max_length=100)

    @field_validator("start_date", "end_date")
    @classmethod
    def _valid_dates(cls, value: str) -> str:
        return _require_month(value)

    @model_validator(mode="after")
    def _valid_range(self) -> CustomSectionEntry:
        _check_date_range(self.start_date, self.end_date)
        _ensure_unique_ids(self.links, "custom_section.entry.links")
        _ensure_unique_ids(self.bullets, "custom_section.entry.bullets")
        return self


class CustomSection(BuilderModel):
    id: Annotated[
        str,
        StringConstraints(min_length=1, max_length=64, pattern=CUSTOM_SECTION_ID_RE.pattern),
    ]
    heading: HeadingStr
    description: str = Field(default="", max_length=1000)
    entries: list[CustomSectionEntry] = Field(default_factory=list, max_length=50)

    @model_validator(mode="after")
    def _unique_entries(self) -> CustomSection:
        _ensure_unique_ids(self.entries, "custom_section.entries")
        return self


class OriginalContent(BuilderModel):
    personal_info: PersonalInfo = Field(default_factory=PersonalInfo)
    summary: SummaryContent = Field(default_factory=SummaryContent)
    education: list[EducationEntry] = Field(default_factory=list, max_length=100)
    experience: list[ExperienceEntry] = Field(default_factory=list, max_length=100)
    internships: list[InternshipEntry] = Field(default_factory=list, max_length=100)
    projects: list[ProjectEntry] = Field(default_factory=list, max_length=100)
    skills: list[SkillCategory] = Field(default_factory=list, max_length=100)
    certifications: list[CertificationEntry] = Field(default_factory=list, max_length=100)
    achievements: list[AchievementEntry] = Field(default_factory=list, max_length=100)
    leadership: list[LeadershipEntry] = Field(default_factory=list, max_length=100)
    publications: list[PublicationEntry] = Field(default_factory=list, max_length=100)
    volunteer_experience: list[VolunteerEntry] = Field(default_factory=list, max_length=100)
    languages: list[LanguageEntry] = Field(default_factory=list, max_length=100)
    interests: list[InterestEntry] = Field(default_factory=list, max_length=100)
    references: list[ReferenceEntry] = Field(default_factory=list, max_length=100)
    custom_sections: list[CustomSection] = Field(default_factory=list, max_length=50)

    @model_validator(mode="after")
    def _unique_section_ids(self) -> OriginalContent:
        for name, entries in (
            ("education", self.education),
            ("experience", self.experience),
            ("internships", self.internships),
            ("projects", self.projects),
            ("skills", self.skills),
            ("certifications", self.certifications),
            ("achievements", self.achievements),
            ("leadership", self.leadership),
            ("publications", self.publications),
            ("volunteer_experience", self.volunteer_experience),
            ("languages", self.languages),
            ("interests", self.interests),
            ("references", self.references),
            ("custom_sections", self.custom_sections),
        ):
            _ensure_unique_ids(entries, name)
        return self


class EntryRef(BuilderModel):
    section_id: IdStr
    entry_id: IdStr


class CombinedSection(BuilderModel):
    id: Annotated[
        str,
        StringConstraints(min_length=1, max_length=64, pattern=COMBINED_SECTION_ID_RE.pattern),
    ]
    heading: HeadingStr
    section_ids: list[IdStr] = Field(min_length=2, max_length=20)
    entry_order: list[EntryRef] = Field(default_factory=list, max_length=500)

    @model_validator(mode="after")
    def _unique_members_and_refs(self) -> CombinedSection:
        if len(set(self.section_ids)) != len(self.section_ids):
            raise ValueError("A combined section cannot include the same section twice.")
        seen: set[tuple[str, str]] = set()
        for ref in self.entry_order:
            key = (ref.section_id, ref.entry_id)
            if key in seen:
                raise ValueError("A combined section cannot list the same entry twice.")
            seen.add(key)
        return self


class SectionConfiguration(BuilderModel):
    section_order: list[IdStr] = Field(default_factory=list, max_length=100)
    hidden_sections: list[IdStr] = Field(default_factory=list, max_length=100)
    custom_headings: dict[IdStr, HeadingStr] = Field(default_factory=dict)
    combined_sections: list[CombinedSection] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def _unique_lists(self) -> SectionConfiguration:
        if len(set(self.section_order)) != len(self.section_order):
            raise ValueError("Each section may appear only once in the section order.")
        if len(set(self.hidden_sections)) != len(self.hidden_sections):
            raise ValueError("A section may appear only once in hidden sections.")
        combo_ids = [combo.id for combo in self.combined_sections]
        if len(set(combo_ids)) != len(combo_ids):
            raise ValueError("Combined section IDs must be unique.")
        return self


class ResumeSnapshot(BuilderModel):
    """Full restorable state stored in a version snapshot."""

    resume_name: str = Field(min_length=1, max_length=200)
    status: ResumeStatus
    preferences: ResumePreferences = Field(default_factory=ResumePreferences)
    instructions: list[InstructionItem] = Field(default_factory=list, max_length=100)
    original_content: OriginalContent = Field(default_factory=OriginalContent)
    section_configuration: SectionConfiguration = Field(default_factory=SectionConfiguration)


def default_section_configuration() -> SectionConfiguration:
    return SectionConfiguration(section_order=list(DEFAULT_SECTION_ORDER))


class ResumeCreateRequest(BuilderModel):
    resume_name: str = Field(min_length=1, max_length=200)
    status: Literal["draft", "ready_for_generation"] = "draft"
    preferences: ResumePreferences = Field(default_factory=ResumePreferences)
    instructions: list[InstructionItem] = Field(default_factory=list, max_length=100)
    original_content: OriginalContent = Field(default_factory=OriginalContent)
    section_configuration: SectionConfiguration = Field(
        default_factory=default_section_configuration
    )

    @model_validator(mode="after")
    def _unique_instruction_ids(self) -> ResumeCreateRequest:
        _ensure_unique_ids(self.instructions, "instructions")
        return self


class ResumeUpdateRequest(BuilderModel):
    resume_name: str | None = Field(default=None, min_length=1, max_length=200)
    status: ResumeStatus | None = None
    preferences: ResumePreferences | None = None
    instructions: list[InstructionItem] | None = Field(default=None, max_length=100)
    original_content: OriginalContent | None = None
    section_configuration: SectionConfiguration | None = None
    expected_revision_number: int | None = Field(default=None, ge=1)
    create_version: bool = False
    change_summary: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def _unique_instruction_ids(self) -> ResumeUpdateRequest:
        if self.instructions is not None:
            _ensure_unique_ids(self.instructions, "instructions")
        return self


class ResumeDataResponse(BuilderModel):
    resume_id: str
    resume_name: str
    status: ResumeStatus
    preferences: ResumePreferences
    instructions: list[InstructionItem]
    original_content: OriginalContent
    section_configuration: SectionConfiguration
    revision_number: int
    current_version_id: str | None = None
    current_version_number: int | None = None
    created_at: datetime
    updated_at: datetime


class ResumeListItem(BuilderModel):
    resume_id: str
    resume_name: str
    status: ResumeStatus
    revision_number: int
    current_version_number: int | None = None
    created_at: datetime
    updated_at: datetime


class ResumeListResponse(BuilderModel):
    items: list[ResumeListItem]
    total: int


class ResumeVersionItem(BuilderModel):
    version_id: str
    version_number: int
    change_summary: str | None = None
    created_at: datetime


class ResumeVersionListResponse(BuilderModel):
    items: list[ResumeVersionItem]
    total: int


class ResumeVersionDetail(ResumeVersionItem):
    snapshot: ResumeSnapshot


class DuplicateResumeRequest(BuilderModel):
    resume_name: str | None = Field(default=None, min_length=1, max_length=200)


class RestoreVersionRequest(BuilderModel):
    expected_revision_number: int | None = Field(default=None, ge=1)


class InputHistoryCreateRequest(BuilderModel):
    field_key: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    value: Annotated[str, StringConstraints(min_length=1, max_length=500)]


class InputHistorySuggestion(BuilderModel):
    id: str
    field_key: str
    value: str
    usage_count: int
    last_used_at: datetime


class InputHistoryListResponse(BuilderModel):
    field_key: str
    suggestions: list[InputHistorySuggestion]


def _clean_string_list(values: list[str], *, field_label: str, max_item_length: int) -> list[str]:
    cleaned: list[str] = []
    for item in values:
        stripped = item.strip()
        if not stripped or len(stripped) > max_item_length:
            raise ValueError(
                f"{field_label} must contain non-empty values up to {max_item_length} characters."
            )
        cleaned.append(stripped)
    if len(set(cleaned)) != len(cleaned):
        raise ValueError(f"{field_label} must not contain duplicates.")
    return cleaned


def _ensure_unique_ids(items: Sequence[object], label: str) -> None:
    seen: set[str] = set()
    for item in items:
        item_id = getattr(item, "id", None)
        if not isinstance(item_id, str):
            continue
        if item_id in seen:
            raise ValueError(f"{label} contains a duplicate id: {item_id}")
        seen.add(item_id)

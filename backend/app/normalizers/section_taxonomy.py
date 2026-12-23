from __future__ import annotations

import re
from dataclasses import dataclass


# Central, extensible resume section taxonomy. Add aliases here; the parser and
# classifier read from this single registry.
@dataclass(frozen=True, slots=True)
class SectionDefinition:
    canonical_name: str
    label: str
    entry_kind: str
    aliases: tuple[str, ...]
    common: bool = False


SECTION_DEFINITIONS: tuple[SectionDefinition, ...] = (
    SectionDefinition(
        canonical_name="professional_summary",
        label="Professional Summary",
        entry_kind="summary",
        aliases=(
            "summary",
            "professional summary",
            "profile",
            "professional profile",
            "career summary",
            "executive summary",
            "about me",
            "about",
            "objective",
            "career objective",
            "personal statement",
            "summary statement",
            "overview",
        ),
        common=True,
    ),
    SectionDefinition(
        canonical_name="contact_information",
        label="Contact Information",
        entry_kind="contact",
        aliases=(
            "contact",
            "contact information",
            "contact details",
            "personal information",
            "personal details",
            "personal info",
            "profile links",
            "links",
        ),
    ),
    SectionDefinition(
        canonical_name="work_experience",
        label="Work Experience",
        entry_kind="experience",
        aliases=(
            "work experience",
            "professional experience",
            "employment history",
            "employment experience",
            "career history",
            "experience",
            "work history",
            "industry experience",
            "relevant experience",
            "professional background",
            "professional employment",
            "employment",
            "work experience and leadership",
            "work experience leadership",
            "experience and leadership",
        ),
        common=True,
    ),
    SectionDefinition(
        canonical_name="leadership_experience",
        label="Leadership Experience",
        entry_kind="experience",
        aliases=(
            "leadership",
            "leadership experience",
            "leadership roles",
            "team leadership",
            "management experience",
            "organizational leadership",
            "community leadership",
            "leadership and management",
        ),
    ),
    SectionDefinition(
        canonical_name="education",
        label="Education",
        entry_kind="education",
        aliases=(
            "education",
            "academic background",
            "educational qualifications",
            "academic qualifications",
            "academic history",
            "education and coursework",
            "education background",
            "academics",
            "academic credentials",
        ),
        common=True,
    ),
    SectionDefinition(
        canonical_name="coursework",
        label="Coursework",
        entry_kind="coursework",
        aliases=(
            "coursework",
            "relevant coursework",
            "academic coursework",
            "courses",
            "courses taken",
            "key courses",
            "selected coursework",
        ),
    ),
    SectionDefinition(
        canonical_name="achievements",
        label="Achievements",
        entry_kind="achievements",
        aliases=(
            "achievements",
            "accomplishments",
            "key achievements",
            "awards",
            "honors",
            "awards and honors",
            "honors and awards",
            "awards and recognition",
            "awards recognition",
            "honors and recognition",
            "awards and achievements",
            "distinctions",
            "recognitions",
            "notable accomplishments",
            "achievements and awards",
            "achievements and certifications",
            "achievements certifications",
            "certifications and achievements",
            "awards and certifications",
        ),
        common=True,
    ),
    SectionDefinition(
        canonical_name="certifications",
        label="Certifications",
        entry_kind="certifications",
        aliases=(
            "certifications",
            "certificates",
            "certification",
            "professional certifications",
            "licenses and certifications",
            "certifications and licenses",
            "licenses certifications",
            "credentials",
            "training and certifications",
            "courses and certifications",
            "certifications and courses",
            "professional development",
        ),
        common=True,
    ),
    SectionDefinition(
        canonical_name="projects",
        label="Projects",
        entry_kind="projects",
        aliases=(
            "projects",
            "personal projects",
            "academic projects",
            "technical projects",
            "selected projects",
            "key projects",
            "research projects",
            "project experience",
            "side projects",
            "additional projects",
            "other projects",
            "more projects",
            "other notable projects",
            "additional personal projects",
            "portfolio",
            "project work",
        ),
        common=True,
    ),
    SectionDefinition(
        canonical_name="technical_skills",
        label="Technical Skills",
        entry_kind="skills",
        aliases=(
            "skills",
            "technical skills",
            "core competencies",
            "technical competencies",
            "areas of expertise",
            "programming skills",
            "tools and technologies",
            "technology stack",
            "skills and expertise",
            "skills and interests",
            "technical expertise",
            "competencies",
            "technologies",
            "technical proficiencies",
            "skills tools",
            "skills summary",
        ),
    ),
    SectionDefinition(
        canonical_name="internships",
        label="Internships",
        entry_kind="experience",
        aliases=(
            "internships",
            "internship",
            "internship experience",
            "internship and training",
            "internships and training",
            "industrial training",
        ),
    ),
    SectionDefinition(
        canonical_name="publications",
        label="Publications",
        entry_kind="generic",
        aliases=(
            "publications",
            "publication",
            "papers",
            "published works",
            "journal publications",
            "conference publications",
        ),
    ),
    SectionDefinition(
        canonical_name="research_experience",
        label="Research Experience",
        entry_kind="experience",
        aliases=(
            "research experience",
            "research",
            "research work",
            "research and development",
        ),
    ),
    SectionDefinition(
        canonical_name="patents",
        label="Patents",
        entry_kind="generic",
        aliases=("patents", "patent", "patent applications"),
    ),
    SectionDefinition(
        canonical_name="volunteering",
        label="Volunteering",
        entry_kind="experience",
        aliases=(
            "volunteering",
            "volunteer",
            "volunteer experience",
            "volunteer work",
            "community service",
            "social work",
        ),
    ),
    SectionDefinition(
        canonical_name="positions_of_responsibility",
        label="Positions of Responsibility",
        entry_kind="experience",
        aliases=(
            "positions of responsibility",
            "position of responsibility",
            "por",
            "roles and responsibilities",
            "responsibilities",
            "student leadership",
            "clubs and organizations",
            "clubs and societies",
        ),
    ),
    SectionDefinition(
        canonical_name="extracurricular_activities",
        label="Extracurricular Activities",
        entry_kind="generic",
        aliases=(
            "extracurricular activities",
            "extracurricular",
            "extracurricular activity",
            "extra curricular activities",
            "activities",
            "club activities",
            "clubs and activities",
            "clubs",
            "student clubs",
            "student organizations",
            "student organisations",
            "leadership and activities",
            "sports and activities",
            "hobbies and activities",
            "co curricular activities",
        ),
    ),
    SectionDefinition(
        canonical_name="languages",
        label="Languages",
        entry_kind="languages",
        aliases=("languages", "language", "language skills", "spoken languages"),
    ),
    SectionDefinition(
        canonical_name="professional_affiliations",
        label="Professional Affiliations",
        entry_kind="generic",
        aliases=(
            "professional affiliations",
            "affiliations",
            "memberships",
            "professional memberships",
            "professional organizations",
            "associations",
        ),
    ),
    SectionDefinition(
        canonical_name="conferences",
        label="Conferences",
        entry_kind="generic",
        aliases=(
            "conferences",
            "conference",
            "conference presentations",
            "conference talks",
            "talks",
        ),
    ),
    SectionDefinition(
        canonical_name="interests",
        label="Interests",
        entry_kind="generic",
        aliases=("interests", "interest", "hobbies", "hobbies and interests", "personal interests"),
    ),
    SectionDefinition(
        canonical_name="references",
        label="References",
        entry_kind="generic",
        aliases=("references", "reference", "referees", "recommendations"),
    ),
)

COMMON_SECTIONS: tuple[str, ...] = tuple(
    definition.canonical_name for definition in SECTION_DEFINITIONS if definition.common
)

DEFINITIONS_BY_CANONICAL: dict[str, SectionDefinition] = {
    definition.canonical_name: definition for definition in SECTION_DEFINITIONS
}


def _normalize_key(text: str) -> str:
    key = text.lower().strip()
    key = re.sub(r"^\s*(?:section\s+)?\d+(?:\s*[.)\-:]\s*|\s+)", "", key)
    key = re.sub(r"^\s*(?:section\s+)?[ivxlcdm]+\s*[.)\-:]\s+", "", key)
    key = key.replace("&", " and ")
    key = key.replace("/", " and ")
    key = re.sub(r"[^a-z0-9 ]", " ", key)
    return re.sub(r"\s+", " ", key).strip()


_ALIAS_TO_CANONICAL: dict[str, str] = {}
for _definition in SECTION_DEFINITIONS:
    for _alias in (_definition.label, *_definition.aliases):
        _ALIAS_TO_CANONICAL[_normalize_key(_alias)] = _definition.canonical_name


_LEADING_BULLET = re.compile(r"^[\s\-\u2013\u2014•*#●○▪▫]+")
_WHITESPACE = re.compile(r"\s+")
_TRAILING_PARENTHETICAL = re.compile(r"\s*[\(\[].*?[\)\]]\s*$")
_INLINE_SEPARATOR = re.compile(r"\s*(?::|\u2013|\u2014|\|)\s*|\s+-\s+")


def clean_heading_text(text: str) -> str:
    """Trim decorative bullets/whitespace while preserving heading wording and punctuation."""
    cleaned = _LEADING_BULLET.sub("", text)
    return _WHITESPACE.sub(" ", cleaned).strip()


def canonical_for_heading(text: str) -> str | None:
    """Resolve a heading string to its canonical section name."""
    cleaned = clean_heading_text(text)
    if not cleaned or len(cleaned) > 96:
        return None
    base = _TRAILING_PARENTHETICAL.sub("", cleaned)
    key = _normalize_key(base)
    if not key:
        return None
    if key in _ALIAS_TO_CANONICAL:
        return _ALIAS_TO_CANONICAL[key]
    # Allow recognizable suffix decorations such as "Education Background".
    for suffix in (" background", " details", " information", " section"):
        if key.endswith(suffix) and key[: -len(suffix)].strip() in _ALIAS_TO_CANONICAL:
            return _ALIAS_TO_CANONICAL[key[: -len(suffix)].strip()]
    return None


def definition_for(canonical_name: str) -> SectionDefinition:
    """Return the taxonomy definition for a canonical name."""
    return DEFINITIONS_BY_CANONICAL.get(
        canonical_name,
        SectionDefinition(
            canonical_name=canonical_name,
            label=canonical_name.replace("_", " ").title(),
            entry_kind="generic",
            aliases=(),
        ),
    )


def match_heading_line(text: str) -> tuple[SectionDefinition, str, str | None] | None:
    """Match a heading line, optionally splitting an inline heading and content.

    Returns (definition, heading_text, inline_content).
    """
    cleaned = clean_heading_text(text)
    if not cleaned or len(cleaned) > 120:
        return None
    direct = canonical_for_heading(cleaned)
    if direct:
        return definition_for(direct), cleaned, None
    parts = _INLINE_SEPARATOR.split(cleaned, maxsplit=1)
    if len(parts) == 2:
        prefix, remainder = parts[0].strip(), parts[1].strip()
        if prefix and remainder and len(prefix) <= 64:
            canonical = canonical_for_heading(prefix)
            if canonical:
                return definition_for(canonical), clean_heading_text(prefix), remainder
    return None


def normalized_key(text: str) -> str:
    """Expose normalized alias key for tests and diagnostics."""
    return _normalize_key(clean_heading_text(text))

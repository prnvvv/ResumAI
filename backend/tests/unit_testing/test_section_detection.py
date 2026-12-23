from __future__ import annotations

from pathlib import Path

import pytest

from app.normalizers.resume_normalizer import normalize_document
from app.normalizers.section_entries import extract_entries
from app.normalizers.section_taxonomy import (
    COMMON_SECTIONS,
    SECTION_DEFINITIONS,
    canonical_for_heading,
    match_heading_line,
    normalized_key,
)
from app.parsers.docx_parser import DocxParser
from app.parsers.pdf_parser import PdfParser
from tests.conftest import (
    make_docx,
    make_no_heading_docx,
    make_pdf,
    make_structured_resume_docx,
    make_table_pdf,
    make_two_column_pdf,
)


@pytest.mark.parametrize(
    ("heading", "canonical"),
    [
        ("1. Work Experience", "work_experience"),
        ("II) Leadership Experience", "leadership_experience"),
        ("EDUCATION:", "education"),
        ("Academic Background", "education"),
        ("Awards & Honors", "achievements"),
        ("Awards / Honors", "achievements"),
        ("Professional Certifications", "certifications"),
        ("Key Projects", "projects"),
        ("Technical Skills", "technical_skills"),
        ("Skills (Technical)", "technical_skills"),
        ("PROFESSIONAL SUMMARY", "professional_summary"),
        ("Internship Experience", "internships"),
        ("Publications", "publications"),
        ("Research Experience", "research_experience"),
        ("Volunteering", "volunteering"),
        ("Positions of Responsibility", "positions_of_responsibility"),
        ("Extracurricular Activities", "extracurricular_activities"),
        ("Languages", "languages"),
        ("Contact Information", "contact_information"),
        ("Professional Affiliations", "professional_affiliations"),
        ("Patents", "patents"),
        ("Conferences", "conferences"),
        ("Interests", "interests"),
        ("References", "references"),
    ],
)
def test_taxonomy_recognizes_required_headings_and_variants(heading: str, canonical: str) -> None:
    assert canonical_for_heading(heading) == canonical


def test_taxonomy_covers_all_required_canonical_sections() -> None:
    canonical_names = {definition.canonical_name for definition in SECTION_DEFINITIONS}
    assert {
        "professional_summary",
        "contact_information",
        "work_experience",
        "leadership_experience",
        "education",
        "achievements",
        "certifications",
        "projects",
        "technical_skills",
        "internships",
        "publications",
        "research_experience",
        "patents",
        "volunteering",
        "positions_of_responsibility",
        "extracurricular_activities",
        "languages",
        "professional_affiliations",
        "conferences",
        "interests",
        "references",
    } <= canonical_names
    assert COMMON_SECTIONS == (
        "professional_summary",
        "work_experience",
        "education",
        "achievements",
        "certifications",
        "projects",
    )


def test_heading_matching_rejects_sentences_and_handles_inline_headings() -> None:
    assert canonical_for_heading("I have experience building backend systems.") is None
    assert canonical_for_heading("This project uses Python and SQL") is None
    assert canonical_for_heading("My skills include communication") is None
    assert normalized_key("  3) Technical Skills: ") == "technical skills"
    inline = match_heading_line("Skills: Python, SQL, FastAPI")
    assert inline is not None
    definition, heading, inline_content = inline
    assert definition.canonical_name == "technical_skills"
    assert heading == "Skills"
    assert inline_content == "Python, SQL, FastAPI"


def test_normalizer_merges_multiline_headings_and_preserves_original_text(
    tmp_path: Path,
) -> None:
    path = tmp_path / "multiline.docx"
    path.write_bytes(
        make_docx(
            [
                ("Ada Lovelace", None, False, 11.0),
                ("ada@example.com", None, False, 11.0),
                ("Work", "Heading 2", False, None),
                ("Experience", "Heading 2", False, None),
                ("Software Engineer, Acme Technologies (2021 - Present)", None, False, 11.0),
                ("Built reliable ingestion pipelines.", None, False, 11.0),
                ("SKILLS: Python, SQL, FastAPI", "Heading 2", False, None),
                ("My experience spans backend systems.", None, False, 11.0),
            ]
        )
    )
    normalized = normalize_document(DocxParser().parse(path))

    assert normalized.candidate_headings == ["Work Experience", "SKILLS"]
    experience = next(
        section for section in normalized.sections if section.canonical_name == "work_experience"
    )
    assert experience.heading == "Work Experience"
    assert experience.detection_method == "heading_match"
    assert experience.raw_text == (
        "Software Engineer, Acme Technologies (2021 - Present)\nBuilt reliable ingestion pipelines."
    )
    skills = next(
        section for section in normalized.sections if section.canonical_name == "technical_skills"
    )
    assert skills.heading == "SKILLS"
    assert skills.detection_method == "inline_heading"
    assert skills.confidence == 0.92
    assert skills.page_start is None
    assert skills.page_end is None
    assert "Python" in skills.raw_text
    assert "My experience spans backend systems." in skills.raw_text
    # The sentence is not split into a new section.
    assert all(
        section.heading != "My experience spans backend systems." for section in normalized.sections
    )


def test_docx_style_and_run_metadata_drives_heading_confidence(tmp_path: Path) -> None:
    path = tmp_path / "styled.docx"
    path.write_bytes(
        make_docx(
            [
                ("EDUCATION", "Heading 2", False, None),
                ("B.S. Computer Science, University of Example (2020 - 2024)", None, False, 10.0),
                ("Skills: Docker, Git", None, True, 10.0),
                ("This line is plain body text, not a heading.", None, False, 10.0),
            ]
        )
    )
    parsed = DocxParser().parse(path)
    education_block = parsed.blocks[0]
    assert education_block.style == "Heading 2"
    normalized = normalize_document(parsed)

    education = next(
        section for section in normalized.sections if section.canonical_name == "education"
    )
    assert education.detection_method == "heading_match"
    assert education.confidence == 0.99
    tools = next(
        section for section in normalized.sections if section.canonical_name == "technical_skills"
    )
    assert tools.detection_method == "inline_heading"
    assert tools.confidence == 0.92
    assert "Docker" in tools.raw_text


def test_structured_docx_produces_typed_entries_in_order(tmp_path: Path) -> None:
    path = tmp_path / "structured.docx"
    path.write_bytes(make_structured_resume_docx())
    normalized = normalize_document(DocxParser().parse(path))

    headings = [section.heading for section in normalized.sections]
    assert headings == [
        "Header",
        "Professional Summary",
        "Work Experience",
        "Leadership",
        "Education",
        "Projects",
        "Certifications",
        "Achievements",
        "Skills",
    ]
    canonical_names = [section.canonical_name for section in normalized.sections]
    assert canonical_names == [
        "contact_information",
        "professional_summary",
        "work_experience",
        "leadership_experience",
        "education",
        "projects",
        "certifications",
        "achievements",
        "technical_skills",
    ]
    assert normalized.unclassified_content == []
    for section in normalized.sections:
        assert section.raw_text == section.content
    for section in normalized.sections:
        for entry in section.entries:
            assert entry["raw_text"]
            assert 0 < entry["confidence"] <= 1

    contact = next(s for s in normalized.sections if s.canonical_name == "contact_information")
    assert contact.detection_method == "preamble"
    assert contact.confidence == 0.85
    assert contact.entries[0]["name"] == "Ada Lovelace"
    assert contact.entries[0]["email"] == "ada@example.com"
    assert contact.entries[0]["phone"] == "+1 555 0100"
    assert contact.entries[0]["links"] == ["https://github.com/ada"]

    summary = next(s for s in normalized.sections if s.canonical_name == "professional_summary")
    assert summary.entries[0]["text"] == "Backend engineer focused on reliable data pipelines."
    assert summary.entries[0]["raw_text"] == summary.raw_text

    work = next(s for s in normalized.sections if s.canonical_name == "work_experience")
    assert len(work.entries) == 2
    first, second = work.entries
    assert first["organization"] == "Analytical Engines"
    assert first["role"] == "Software Engineer"
    assert first["location"] == "London"
    assert (first["start_date"], first["end_date"]) == ("Jan 2021", "Present")
    assert first["technologies"] == ["Python", "FastAPI", "SQL"]
    assert first["description"] == ["Built ingestion services with Python, FastAPI and SQL."]
    assert "Software Engineer | Analytical Engines | London" in first["raw_text"]
    assert second["organization"] == "Difference Labs"
    assert second["role"] == "Software Engineering Intern"
    assert (second["start_date"], second["end_date"]) == ("Jun 2020", "Aug 2020")
    assert second["raw_text"] in work.raw_text

    leadership = next(s for s in normalized.sections if s.canonical_name == "leadership_experience")
    assert leadership.entries[0]["organization"] == "Computing Society"
    assert leadership.entries[0]["role"] == "President"
    assert (leadership.entries[0]["start_date"], leadership.entries[0]["end_date"]) == (
        "2021",
        "2022",
    )

    education = next(s for s in normalized.sections if s.canonical_name == "education")
    assert len(education.entries) == 2
    assert education.entries[0]["institution"] == "University of London"
    assert education.entries[0]["degree"] == "B.S."
    assert education.entries[0]["field_of_study"] == "Computer Science"
    assert education.entries[0]["gpa"] == "3.8"
    assert education.entries[0]["relevant_coursework"] == "Algorithms, Databases"
    assert education.entries[1]["institution"] == "Example College"
    assert education.entries[1]["degree"] == "M.S."
    assert education.entries[1]["field_of_study"] == "Data Science"

    projects = next(s for s in normalized.sections if s.canonical_name == "projects")
    assert len(projects.entries) == 2
    assert projects.entries[0]["title"] == "ResumeAI | Python, React"
    assert projects.entries[0]["url"] == "https://github.com/ada/resumeai"
    assert projects.entries[0]["technologies"] == ["Python", "React", "GitHub"]
    assert projects.entries[1]["title"] == "Data Pipeline | Python, SQL"

    certifications = next(s for s in normalized.sections if s.canonical_name == "certifications")
    assert len(certifications.entries) == 2
    assert certifications.entries[0]["name"] == "AWS Certified Developer"
    assert certifications.entries[0]["issuer"] == "Amazon Web Services"
    assert certifications.entries[0]["issue_date"] == "2022"
    assert certifications.entries[0]["credential_id"] == "ABC123456"
    assert certifications.entries[1]["issuer"] == "Cloud Native Computing Foundation"

    achievements = next(s for s in normalized.sections if s.canonical_name == "achievements")
    assert len(achievements.entries) == 2
    assert achievements.entries[0]["title"] == "Won first place at Example Hackathon"
    assert achievements.entries[0]["date"] == "2021"

    skills = next(s for s in normalized.sections if s.canonical_name == "technical_skills")
    assert len(skills.entries) == 2
    assert skills.entries[0]["category"] == "Languages"
    assert skills.entries[0]["skills"] == ["Python", "SQL", "TypeScript"]
    assert skills.entries[1]["category"] == "Tools"
    assert skills.entries[1]["skills"] == ["Docker", "Git", "FastAPI"]



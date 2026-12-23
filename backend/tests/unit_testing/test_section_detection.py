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


def test_no_heading_docx_uses_low_confidence_heuristics_and_preserves_unknown_content(
    tmp_path: Path,
) -> None:
    path = tmp_path / "no-headings.docx"
    raw_docx = make_no_heading_docx()
    path.write_bytes(raw_docx)
    normalized = normalize_document(DocxParser().parse(path))

    assert normalized.candidate_headings == []
    assert normalized.sections
    assert all(section.detection_method == "heuristic" for section in normalized.sections)
    assert all(section.confidence <= 0.68 for section in normalized.sections)
    canonical_names = [section.canonical_name for section in normalized.sections]
    assert canonical_names == [
        "contact_information",
        "work_experience",
        "education",
        "certifications",
        "projects",
        "achievements",
        "technical_skills",
    ]
    unclassified_texts = [item["raw_text"] for item in normalized.unclassified_content]
    assert "Ada Lovelace" in unclassified_texts
    assert "Some completely unknown text that fits nowhere" in unclassified_texts
    assert all(item["reason"] == "no_section_match" for item in normalized.unclassified_content)

    # Every original line remains in either a section or unclassified content.
    preserved = normalized.raw_text
    assert "Built backend APIs with Python and SQL." in preserved
    work = next(s for s in normalized.sections if s.canonical_name == "work_experience")
    assert work.entries and work.entries[0]["organization"] == "Analytical Engines"
    assert "Built backend APIs with Python and SQL." in work.raw_text


def test_two_column_pdf_preserves_reading_order_and_entries(tmp_path: Path) -> None:
    path = tmp_path / "two-column.pdf"
    path.write_bytes(make_two_column_pdf())
    parsed = PdfParser().parse(path)
    normalized = normalize_document(parsed)

    assert [section.canonical_name for section in normalized.sections] == [
        "education",
        "technical_skills",
    ]
    assert normalized.sections[0].page_start == 1
    assert normalized.sections[0].page_end == 1
    education = normalized.sections[0].entries[0]
    assert education["institution"] == "University of Example"
    assert education["degree"] == "B.S."
    assert education["field_of_study"] == "Computer Science"
    assert (education["start_date"], education["end_date"]) == ("2020", "2024")
    assert normalized.sections[1].heading == "SKILLS"
    assert "Python, SQL" in normalized.sections[1].raw_text


def test_table_pdf_preserves_table_rows_and_section_text(tmp_path: Path) -> None:
    path = tmp_path / "table.pdf"
    path.write_bytes(make_table_pdf())
    normalized = normalize_document(PdfParser().parse(path))

    assert len(normalized.tables) == 1
    assert normalized.tables[0].page_number == 1
    assert normalized.tables[0].rows == [
        ["Project", "Stack"],
        ["Resume Parser", "Python, FastAPI"],
        ["Portfolio", "React"],
    ]
    projects = next(section for section in normalized.sections if section.heading == "PROJECTS")
    assert projects.canonical_name == "projects"
    assert "Resume Parser | Python, FastAPI" in projects.raw_text
    assert "Portfolio | React" in projects.raw_text
    assert projects.entries
    assert "Python" in projects.entries[0]["technologies"]


def test_multipage_pdf_records_section_page_range_and_preserves_order(tmp_path: Path) -> None:
    path = tmp_path / "multi.pdf"
    path.write_bytes(
        make_pdf(
            [
                ["ADA LOVELACE", "SUMMARY", "Engineer building reliable systems."],
                ["More summary detail on page two.", "EDUCATION", "B.S. Computer Science"],
            ]
        )
    )
    normalized = normalize_document(PdfParser().parse(path))
    summary = next(
        section
        for section in normalized.sections
        if section.canonical_name == "professional_summary"
    )
    assert summary.heading == "SUMMARY"
    assert summary.page_start == 1
    assert summary.page_end == 2
    assert "More summary detail on page two." in summary.raw_text
    assert summary.entries[0]["text"] == (
        "Engineer building reliable systems. More summary detail on page two."
    )
    education = next(
        section for section in normalized.sections if section.canonical_name == "education"
    )
    assert education.page_start == 2
    assert education.page_end == 2
    assert list(normalized.pages[1].keys()) == ["page_number", "text"]


def test_entry_extraction_edge_cases() -> None:
    contact = extract_entries(
        "contact_information",
        ["Jane Doe", "jane@example.com", "+91 98765 43210", "2020 - 2024"],
        0.9,
    )
    assert contact[0]["name"] == "Jane Doe"
    assert contact[0]["phone"] == "+91 98765 43210"

    certifications = extract_entries(
        "certifications",
        [
            "AWS Certified Developer, Amazon Web Services (2022)",
            "Credential ID: ABC123456",
            "https://example.com/credential",
            "Expires: Dec 2025",
            "Certified Kubernetes Administrator | CNCF | 2023",
        ],
        0.9,
    )
    assert len(certifications) == 2
    assert certifications[0]["credential_id"] == "ABC123456"
    assert certifications[0]["credential_url"] == "https://example.com/credential"
    assert certifications[0]["expiry_date"] == "Dec 2025"
    assert certifications[1]["name"] == "Certified Kubernetes Administrator"

    languages = extract_entries("languages", ["English (Native), Spanish: B2"], 0.9)
    assert [(item["name"], item["proficiency"]) for item in languages] == [
        ("English", "Native"),
        ("Spanish", "B2"),
    ]

    skills = extract_entries("technical_skills", ["Languages: Python, SQL, C/C++"], 0.9)
    assert skills[0]["category"] == "Languages"
    assert skills[0]["skills"] == ["Python", "SQL", "C/C++"]

    education = extract_entries(
        "education",
        ["I want to be an engineer", "B.Tech in Computer Science, Example Institute (2019 - 2023)"],
        0.9,
    )
    degree_entries = [entry for entry in education if entry["degree"]]
    assert len(degree_entries) == 1
    assert degree_entries[0]["degree"] == "B.Tech"
    assert degree_entries[0]["field_of_study"] == "Computer Science"

from __future__ import annotations

from pathlib import Path

import pytest

from app.normalizers.resume_normalizer import (
    NormalizedSection,
    _validate_extraction,
    normalize_document,
)
from app.normalizers.section_entries import LineFeature, build_subsections, extract_entries
from app.normalizers.section_taxonomy import (
    COMMON_SECTIONS,
    SECTION_DEFINITIONS,
    canonical_for_heading,
    match_heading_line,
    normalized_key,
)
from app.parsers.base import ParsedBlock, ParsedDocument, ParsedPage
from app.parsers.docx_parser import DocxParser
from app.parsers.pdf_parser import PdfParser
from tests.conftest import (
    make_docx,
    make_layout_docx,
    make_no_heading_docx,
    make_pdf,
    make_positioned_pdf,
    make_resume_docx,
    make_structured_resume_docx,
    make_table_pdf,
    make_two_column_pdf,
    make_two_column_table_pdf,
)
from tests.fixtures.actual_resume import make_actual_like_resume_document
from tests.fixtures.two_column_profile import make_two_column_profile_document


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


def test_table_in_right_column_stays_with_its_column_section(tmp_path: Path) -> None:
    path = tmp_path / "column-table.pdf"
    path.write_bytes(make_two_column_table_pdf())
    parsed = PdfParser().parse(path)
    table_block = next(block for block in parsed.blocks if block.kind == "table")
    assert table_block.column_index == 1

    normalized = normalize_document(parsed)
    sections = {
        section.heading: (section.canonical_name, section.raw_text)
        for section in normalized.sections
    }
    assert sections == {
        "EDUCATION": ("education", "B.Tech\nUniversity ABC"),
        "SKILLS": ("technical_skills", "Python, SQL"),
        "PROJECTS": (
            "projects",
            "Project | Stack\nResume Parser | Python, FastAPI\nPortfolio | React",
        ),
    }
    assert len(normalized.tables) == 1
    assert normalized.tables[0].rows[1] == ["Resume Parser", "Python, FastAPI"]
    assert normalized.unclassified_content == []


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


def test_related_sections_remain_separate_and_preserve_displayed_headings(
    tmp_path: Path,
) -> None:
    path = tmp_path / "related.pdf"
    path.write_bytes(
        make_positioned_pdf(
            [
                [
                    (72, 72, "WORK EXPERIENCE"),
                    (72, 90, "Software Engineer Intern"),
                    (72, 108, "ABC Technologies"),
                    (72, 126, "Developed backend services."),
                    (72, 162, "LEADERSHIP"),
                    (72, 180, "Technical Lead, Coding Club"),
                    (72, 198, "Managed a team of 10 students."),
                    (72, 234, "POSITIONS OF RESPONSIBILITY"),
                    (72, 252, "Student Coordinator"),
                    (72, 270, "Organized technical events."),
                    (72, 306, "POSITIONS OF RESPONSIBILITY:"),
                    (72, 324, "Class Representative"),
                    (72, 360, "AWARDS & RECOGNITION"),
                    (72, 378, "Winner of Hackathon"),
                ]
            ]
        )
    )
    normalized = normalize_document(PdfParser().parse(path))

    actual = [
        (section.heading, section.canonical_name, section.raw_text)
        for section in normalized.sections
    ]
    assert actual == [
        (
            "WORK EXPERIENCE",
            "work_experience",
            "Software Engineer Intern\nABC Technologies\nDeveloped backend services.",
        ),
        (
            "LEADERSHIP",
            "leadership_experience",
            "Technical Lead, Coding Club\nManaged a team of 10 students.",
        ),
        (
            "POSITIONS OF RESPONSIBILITY",
            "positions_of_responsibility",
            "Student Coordinator\nOrganized technical events.",
        ),
        (
            "POSITIONS OF RESPONSIBILITY:",
            "positions_of_responsibility",
            "Class Representative",
        ),
        ("AWARDS & RECOGNITION", "achievements", "Winner of Hackathon"),
    ]
    assert normalized.unclassified_content == []
    assert normalized.candidate_headings == [
        "WORK EXPERIENCE",
        "LEADERSHIP",
        "POSITIONS OF RESPONSIBILITY",
        "POSITIONS OF RESPONSIBILITY:",
        "AWARDS & RECOGNITION",
    ]


def test_two_column_resume_extracts_each_column_section_and_header(
    tmp_path: Path,
) -> None:
    path = tmp_path / "two-column-full.pdf"
    path.write_bytes(
        make_positioned_pdf(
            [
                [
                    (72, 50, "ADA LOVELACE"),
                    (72, 68, "ada@example.com"),
                    (340, 50, "+1 555 0100"),
                    (340, 68, "github.com/ada"),
                    (72, 110, "EDUCATION"),
                    (72, 128, "B.Tech"),
                    (72, 146, "University ABC"),
                    (72, 182, "TECHNICAL SKILLS"),
                    (72, 200, "Python, Java"),
                    (72, 218, "React, FastAPI"),
                    (340, 110, "WORK EXPERIENCE"),
                    (340, 128, "Software Intern"),
                    (340, 146, "Company XYZ"),
                    (340, 182, "PROJECTS"),
                    (340, 200, "Resume Scanner"),
                    (340, 218, "Built a parsing system"),
                ]
            ]
        )
    )
    normalized = normalize_document(PdfParser().parse(path))

    sections = {
        section.heading: (section.canonical_name, section.raw_text)
        for section in normalized.sections
    }
    assert sections == {
        "Header": (
            "contact_information",
            "ADA LOVELACE\n+1 555 0100\nada@example.com\ngithub.com/ada",
        ),
        "EDUCATION": ("education", "B.Tech\nUniversity ABC"),
        "TECHNICAL SKILLS": ("technical_skills", "Python, Java\nReact, FastAPI"),
        "WORK EXPERIENCE": ("work_experience", "Software Intern\nCompany XYZ"),
        "PROJECTS": ("projects", "Resume Scanner\nBuilt a parsing system"),
    }
    assert normalized.unclassified_content == []
    assert normalized.sections[0].page_start == 1
    assert normalized.sections[0].page_end == 1


def test_preamble_content_that_is_not_identifiable_is_not_absorbed_into_header(
    tmp_path: Path,
) -> None:
    path = tmp_path / "preamble.pdf"
    path.write_bytes(
        make_positioned_pdf(
            [
                [
                    (72, 72, "ADA LOVELACE"),
                    (72, 90, "ada@example.com"),
                    (72, 108, "Backend engineer building reliable systems"),
                    (72, 144, "EXPERIENCE"),
                    (72, 162, "Software Engineer - Acme (2021 - Present)"),
                ]
            ]
        )
    )
    normalized = normalize_document(PdfParser().parse(path))

    assert [section.heading for section in normalized.sections] == ["Header", "EXPERIENCE"]
    assert normalized.sections[0].raw_text == "ADA LOVELACE\nada@example.com"
    assert normalized.sections[1].raw_text == "Software Engineer - Acme (2021 - Present)"
    assert normalized.unclassified_content == [
        {
            "raw_text": "Backend engineer building reliable systems",
            "page_number": 1,
            "reason": "no_section_match",
        }
    ]


def test_section_continuation_across_pages_preserves_page_references(tmp_path: Path) -> None:
    path = tmp_path / "continued.pdf"
    path.write_bytes(
        make_positioned_pdf(
            [
                [
                    (72, 72, "ADA LOVELACE"),
                    (72, 90, "ada@example.com"),
                    (72, 126, "WORK EXPERIENCE"),
                    (72, 144, "Software Engineer"),
                    (72, 162, "Built backend services."),
                ],
                [
                    (72, 72, "Managed a team of five engineers."),
                    (72, 108, "EDUCATION"),
                    (72, 126, "B.Tech, University ABC"),
                ],
            ]
        )
    )
    normalized = normalize_document(PdfParser().parse(path))

    work = next(
        section for section in normalized.sections if section.canonical_name == "work_experience"
    )
    assert work.heading == "WORK EXPERIENCE"
    assert work.raw_text == (
        "Software Engineer\nBuilt backend services.\nManaged a team of five engineers."
    )
    assert (work.page_start, work.page_end) == (1, 2)
    education = next(
        section for section in normalized.sections if section.canonical_name == "education"
    )
    assert (education.page_start, education.page_end) == (2, 2)


def test_single_column_right_aligned_dates_and_locations_are_not_a_column(
    tmp_path: Path,
) -> None:
    path = tmp_path / "right-aligned.pdf"
    path.write_bytes(
        make_positioned_pdf(
            [
                [
                    (72, 72, "ADA LOVELACE"),
                    (72, 90, "ada@example.com"),
                    (72, 126, "WORK EXPERIENCE"),
                    (72, 144, "Software Engineer"),
                    (400, 144, "Jan 2021 - Present"),
                    (72, 162, "Analytical Engines, London"),
                    (400, 162, "London, UK"),
                    (72, 180, "Built backend ingestion pipelines."),
                    (72, 216, "EDUCATION"),
                    (72, 234, "B.S. Computer Science"),
                    (400, 234, "2020 - 2024"),
                    (72, 252, "University of London"),
                    (400, 252, "London, UK"),
                ]
            ]
        )
    )
    parsed = PdfParser().parse(path)
    assert {block.column_index for block in parsed.blocks} == {0}

    normalized = normalize_document(parsed)
    sections = {section.heading: section.raw_text for section in normalized.sections}
    assert sections == {
        "Header": "ADA LOVELACE\nada@example.com",
        "WORK EXPERIENCE": (
            "Software Engineer\nJan 2021 - Present\nAnalytical Engines, London\n"
            "London, UK\nBuilt backend ingestion pipelines."
        ),
        "EDUCATION": "B.S. Computer Science\n2020 - 2024\nUniversity of London\nLondon, UK",
    }
    assert normalized.unclassified_content == []


def test_narrow_sidebar_sections_remain_separate_from_main_column(tmp_path: Path) -> None:
    path = tmp_path / "sidebar.pdf"
    path.write_bytes(
        make_positioned_pdf(
            [
                [
                    (36, 60, "ADA LOVELACE"),
                    (36, 78, "ada@example.com"),
                    (36, 130, "EDUCATION"),
                    (36, 148, "B.Tech"),
                    (36, 166, "University ABC"),
                    (36, 200, "SKILLS"),
                    (36, 218, "Python"),
                    (36, 236, "SQL"),
                    (200, 130, "WORK EXPERIENCE"),
                    (200, 148, "Software Engineer"),
                    (200, 166, "Company XYZ"),
                    (200, 184, "Built reliable backend services."),
                    (200, 220, "PROJECTS"),
                    (200, 238, "Resume Scanner"),
                    (200, 256, "Built a parsing system"),
                ]
            ]
        )
    )
    normalized = normalize_document(PdfParser().parse(path))

    sections = {
        section.heading: (section.canonical_name, section.raw_text)
        for section in normalized.sections
    }
    assert sections == {
        "Header": ("contact_information", "ADA LOVELACE\nada@example.com"),
        "EDUCATION": ("education", "B.Tech\nUniversity ABC"),
        "SKILLS": ("technical_skills", "Python\nSQL"),
        "WORK EXPERIENCE": (
            "work_experience",
            "Software Engineer\nCompany XYZ\nBuilt reliable backend services.",
        ),
        "PROJECTS": ("projects", "Resume Scanner\nBuilt a parsing system"),
    }
    assert normalized.unclassified_content == []


def test_two_column_section_continues_across_pages_by_column(tmp_path: Path) -> None:
    path = tmp_path / "two-column-multipage.pdf"
    path.write_bytes(
        make_positioned_pdf(
            [
                [
                    (72, 72, "ADA LOVELACE"),
                    (72, 90, "ada@example.com"),
                    (72, 126, "EDUCATION"),
                    (72, 144, "B.Tech"),
                    (72, 162, "University ABC"),
                    (340, 126, "WORK EXPERIENCE"),
                    (340, 144, "Software Engineer"),
                    (340, 162, "Company XYZ"),
                ],
                [
                    (72, 72, "TECHNICAL SKILLS"),
                    (72, 90, "Python, SQL"),
                    (340, 72, "Managed a team of five engineers."),
                    (340, 90, "Improved deployment reliability."),
                ],
            ]
        )
    )
    normalized = normalize_document(PdfParser().parse(path))

    sections = {
        section.heading: (section.raw_text, section.page_start, section.page_end)
        for section in normalized.sections
    }
    assert sections["EDUCATION"] == ("B.Tech\nUniversity ABC", 1, 1)
    assert sections["WORK EXPERIENCE"] == (
        "Software Engineer\nCompany XYZ\nManaged a team of five engineers.\n"
        "Improved deployment reliability.",
        1,
        2,
    )
    assert sections["TECHNICAL SKILLS"] == ("Python, SQL", 2, 2)
    assert normalized.unclassified_content == []


def test_docx_layout_table_is_flattened_by_column_but_data_table_stays_table(
    tmp_path: Path,
) -> None:
    layout_path = tmp_path / "layout.docx"
    layout_path.write_bytes(
        make_layout_docx(
            [
                ["EDUCATION", "WORK EXPERIENCE"],
                ["B.Tech", "Software Intern"],
                ["University ABC", "Company XYZ"],
                ["TECHNICAL SKILLS", "PROJECTS"],
                ["Python, Java", "Resume Scanner"],
                ["React, FastAPI", "Built a parsing system"],
            ]
        )
    )
    normalized = normalize_document(DocxParser().parse(layout_path))

    actual = [
        (section.heading, section.canonical_name, section.raw_text)
        for section in normalized.sections
    ]
    assert actual == [
        ("Header", "contact_information", "Ada Lovelace\nada@example.com"),
        ("EDUCATION", "education", "B.Tech\nUniversity ABC"),
        ("TECHNICAL SKILLS", "technical_skills", "Python, Java\nReact, FastAPI"),
        ("WORK EXPERIENCE", "work_experience", "Software Intern\nCompany XYZ"),
        ("PROJECTS", "projects", "Resume Scanner\nBuilt a parsing system"),
    ]
    assert normalized.tables == []
    assert normalized.unclassified_content == []

    data_path = tmp_path / "data.docx"
    data_path.write_bytes(make_resume_docx())
    data_normalized = normalize_document(DocxParser().parse(data_path))
    assert len(data_normalized.tables) == 1
    assert data_normalized.tables[0].rows == [
        ["Project", "Stack"],
        ["Resume Parser", "Python, FastAPI"],
    ]
    assert "Resume Parser | Python, FastAPI" in data_normalized.raw_text


def _synthetic_block(
    text: str,
    *,
    y: float,
    x: float = 36.0,
    x1: float = 576.0,
    font_size: float = 9.0,
    bold: bool = False,
    style: str | None = None,
) -> ParsedBlock:
    return ParsedBlock(
        text=text,
        kind="paragraph",
        page_number=1,
        style=style,
        is_bold=bold,
        font_size=font_size,
        bbox=(x, y, x1, y + font_size * 1.1),
        column_index=0,
    )


def _synthetic_document(blocks: list[ParsedBlock]) -> ParsedDocument:
    return ParsedDocument(
        format="pdf",
        pages=[ParsedPage(page_number=1, text="")],
        blocks=blocks,
        extraction_method="synthetic",
        page_count=1,
        warnings=[],
    )


def test_combined_headings_are_canonicalized_while_separate_sections_stay_distinct() -> None:
    assert canonical_for_heading("Work Experience & Leadership") == "work_experience"
    assert canonical_for_heading("Work Experience and Leadership") == "work_experience"
    assert canonical_for_heading("Leadership Experience") == "leadership_experience"
    assert canonical_for_heading("Achievements & Certifications") == "achievements"
    assert canonical_for_heading("Certifications & Achievements") == "achievements"
    assert canonical_for_heading("Certifications") == "certifications"

    document = _synthetic_document(
        [
            _synthetic_block("WORK EXPERIENCE & LEADERSHIP", y=70, font_size=12),
            _synthetic_block(
                "1. Hexaware Technologies, Chennai, India", y=90, x1=196, bold=True
            ),
            _synthetic_block("SDE Intern \u2013 2026", y=90, x=509),
            _synthetic_block("Developed enterprise AI modules.", y=102),
            _synthetic_block("ACHIEVEMENTS", y=130, font_size=12),
            _synthetic_block("- Wasak Hackathon 1st Place (2024)", y=150),
            _synthetic_block("- Patent Published (Patent No: 202541067987)", y=166),
            _synthetic_block("CERTIFICATIONS", y=194, font_size=12),
            _synthetic_block("AWS Certified Developer, Amazon Web Services (2022)", y=214),
            _synthetic_block("Credential ID: ABC123456", y=226),
            _synthetic_block("Certified Kubernetes Administrator | CNCF | 2023", y=242),
        ]
    )
    normalized = normalize_document(document)
    assert normalized.unclassified_content == []
    assert [section.heading for section in normalized.sections] == [
        "WORK EXPERIENCE & LEADERSHIP",
        "ACHIEVEMENTS",
        "CERTIFICATIONS",
    ]
    assert [section.canonical_name for section in normalized.sections] == [
        "work_experience",
        "achievements",
        "certifications",
    ]
    work = normalized.sections[0]
    assert len(work.entries) == 1
    assert work.entries[0]["organization"] == "Hexaware Technologies"
    assert work.entries[0]["role"] == "SDE Intern"
    assert work.entries[0]["end_date"] == "2026"
    achievements, certifications = normalized.sections[1], normalized.sections[2]
    assert len(achievements.entries) == 2
    assert achievements.entries[0]["date"] == "2024"
    assert achievements.entries[1]["date"] is None
    assert "202541067987" in achievements.entries[1]["description"]
    assert len(certifications.entries) == 2
    assert certifications.entries[0]["name"] == "AWS Certified Developer"
    assert certifications.entries[0]["issuer"] == "Amazon Web Services"
    assert certifications.entries[0]["issue_date"] == "2022"
    assert certifications.entries[0]["credential_id"] == "ABC123456"
    assert certifications.entries[1]["issuer"] == "CNCF"


def test_education_attaches_school_line_to_preceding_degree_entry() -> None:
    entries = extract_entries(
        "education",
        [
            "Higher Secondary Education (Class XII)",
            "Graduated May 2023",
            "P.S. Senior Secondary School",
            "Score: 97.2%",
        ],
        0.95,
    )
    assert len(entries) == 1
    entry = entries[0]
    assert entry["institution"] == "P.S. Senior Secondary School"
    assert entry["degree"] == "Higher Secondary Education"
    assert entry["end_date"] == "May 2023"
    assert entry["graduation_date"] == "May 2023"
    assert "Score: 97.2%" in entry["details"]
    assert "P.S. Senior Secondary School" in entry["details"]


def test_header_preamble_extracts_name_contact_and_bare_profile_links() -> None:
    document = _synthetic_document(
        [
            _synthetic_block("github.com/prnvvv", y=6.7, x=36, x1=107, font_size=8.97),
            _synthetic_block("+91 80722 12612", y=12.9, x=514, x1=576, font_size=8.97),
            _synthetic_block("PRANNAVAKHANTH", y=14.3, x=205, x1=407, font_size=24.79),
            _synthetic_block(
                "linkedin.com/in/prannavakhanth", y=19.6, x=36, x1=160, font_size=8.97
            ),
            _synthetic_block("Chennai, Tamil Nadu", y=25.8, x=498, x1=576, font_size=8.97),
            _synthetic_block(
                "leetcode.com/u/peter-parker", y=32.6, x=36, x1=144, font_size=8.97
            ),
            _synthetic_block(
                "prannavakhanth12@gmail.com", y=38.8, x=458, x1=576, font_size=8.97
            ),
            _synthetic_block("Portfolio Website Link", y=45.5, x=36, x1=118, font_size=8.97),
            _synthetic_block("WORK EXPERIENCE & LEADERSHIP", y=79, font_size=12),
            _synthetic_block("Developed enterprise projects.", y=100),
        ]
    )
    normalized = normalize_document(document)
    assert normalized.unclassified_content == []
    header = normalized.sections[0]
    assert header.heading == "Header"
    assert header.canonical_name == "contact_information"
    entry = header.entries[0]
    assert entry["name"] == "PRANNAVAKHANTH"
    assert entry["email"] == "prannavakhanth12@gmail.com"
    assert entry["phone"] == "+91 80722 12612"
    assert entry["links"] == [
        "github.com/prnvvv",
        "linkedin.com/in/prannavakhanth",
        "leetcode.com/u/peter-parker",
    ]
    assert normalized.sections[1].canonical_name == "work_experience"


def test_projects_are_independent_entries_with_awards_dates_urls_and_optional_description() -> None:
    lines = [
        "1. POLARIS \u2013 Agentic RAG Platform",
        "Engineered a platform with LangGraph, Groq, and ChromaDB.",
        "2. KRED \u2013 AI-Powered Financial Platform",
        "Vashisht Hackathon \u2013 1st Place",
        "Designed financial risk tooling.",
        "3. Portfolio \u2013 Personal Site https://example.com (2024)",
        "4. Zeta \u2013 Empty Project",
    ]
    features = [
        LineFeature(text=line) for line in lines
    ]
    # Side award shares the visual row with the KRED title.
    features[2] = LineFeature(text=lines[2], page_number=1, bbox=(36, 30, 240, 40))
    features[3] = LineFeature(text=lines[3], page_number=1, bbox=(458, 30, 576, 40))
    features[0] = LineFeature(text=lines[0], page_number=1, bbox=(36, 10, 240, 20), is_bold=True)
    features[1] = LineFeature(text=lines[1], page_number=1, bbox=(36, 20, 576, 30))
    entries = extract_entries("projects", lines, 0.95, features=features)
    assert [entry["title"] for entry in entries] == [
        "POLARIS \u2013 Agentic RAG Platform",
        "KRED \u2013 AI-Powered Financial Platform",
        "Portfolio \u2013 Personal Site",
        "Zeta \u2013 Empty Project",
    ]
    assert entries[0]["description"] == ["Engineered a platform with LangGraph, Groq, and ChromaDB."]
    assert entries[0]["technologies"] == ["LangGraph", "Groq", "ChromaDB"]
    assert entries[1]["description"] == ["Designed financial risk tooling."]
    assert entries[1]["achievements"] == ["Vashisht Hackathon \u2013 1st Place"]
    assert entries[1]["responsibilities"] == ["Designed financial risk tooling."]
    assert entries[2]["url"] == "https://example.com"
    assert entries[2]["end_date"] == "2024"
    assert entries[3]["description"] == []
    assert entries[3]["responsibilities"] == []


def test_skills_languages_is_a_subsection_while_top_level_languages_stays_separate() -> None:
    document = _synthetic_document(
        [
            _synthetic_block("SKILLS", y=70, font_size=12),
            _synthetic_block("Languages", y=90, x=36, x1=90, bold=True),
            _synthetic_block("Python, Java", y=90, x=150, x1=330),
            _synthetic_block("Web Technologies", y=108, x=36, x1=150, bold=True),
            _synthetic_block("React, CSS", y=108, x=150, x1=330),
            _synthetic_block("LANGUAGES", y=150, font_size=12),
            _synthetic_block("English (Native), Hindi (Fluent)", y=170),
        ]
    )
    normalized = normalize_document(document)
    assert normalized.unclassified_content == []
    assert [section.canonical_name for section in normalized.sections] == [
        "technical_skills",
        "languages",
    ]
    skills, languages = normalized.sections
    assert skills.heading == "SKILLS"
    assert skills.subsections == [
        {"title": "Languages", "items": ["Python", "Java"]},
        {"title": "Web Technologies", "items": ["React", "CSS"]},
    ]
    assert languages.heading == "LANGUAGES"
    assert [(item["name"], item["proficiency"]) for item in languages.entries] == [
        ("English", "Native"),
        ("Hindi", "Fluent"),
    ]
    skills_entries = extract_entries(
        "technical_skills", ["Languages", "Python, SQL", "Tools", "Docker, Git"], 0.9
    )
    assert build_subsections("technical_skills", skills_entries) == [
        {"title": "Languages", "items": ["Python", "SQL"]},
        {"title": "Tools", "items": ["Docker", "Git"]},
    ]


def test_combined_achievements_certifications_splits_nested_certifications() -> None:
    lines = [
        "1. Hackathons & Competitions: 1st Place at HackHub\u201925 (IEEE & GitHub), Vashisht Hackathon 3.0. Special Recognition at Pitchathon\u201924.",
        "2. Patent Published (Patent No: 202541067987)",
        (
            "3. Certifications: Supervised ML: Regression & Classification (Stanford), "
            "Advanced ML Algorithms (Stanford), Machine Learning with Python (IBM), "
            "Introduction to Generative AI (Google), AWS ML Foundations (AWS)."
        ),
    ]
    entries = extract_entries("achievements", lines, 0.95)
    assert len(entries) == 7
    assert entries[0]["title"] == "Hackathons & Competitions"
    assert entries[0]["date"] == "2025"
    assert "HackHub\u201925" in entries[0]["description"]
    assert entries[1]["title"] == "Patent Published"
    assert entries[1]["date"] is None
    assert "Patent No: 202541067987" in entries[1]["description"]
    assert "Patent No: 202541067987" in entries[1]["raw_text"]
    assert [entry["name"] for entry in entries[2:]] == [
        "Supervised ML: Regression & Classification",
        "Advanced ML Algorithms",
        "Machine Learning with Python",
        "Introduction to Generative AI",
        "AWS ML Foundations",
    ]
    assert [entry["issuer"] for entry in entries[2:]] == [
        "Stanford",
        "Stanford",
        "IBM",
        "Google",
        "AWS",
    ]
    assert all(entry["entry_type"] == "certification" for entry in entries[2:])
    assert all(entry["raw_text"] for entry in entries)


def test_actual_like_resume_fixture_extracts_all_sections_entries_and_subsections() -> None:
    normalized = normalize_document(make_actual_like_resume_document())

    assert normalized.unclassified_content == []
    assert normalized.candidate_headings == [
        "WORK EXPERIENCE & LEADERSHIP",
        "EDUCATION",
        "PROJECTS",
        "SKILLS",
        "ACHIEVEMENTS & CERTIFICATIONS",
    ]
    assert [(section.heading, section.canonical_name) for section in normalized.sections] == [
        ("Header", "contact_information"),
        ("WORK EXPERIENCE & LEADERSHIP", "work_experience"),
        ("EDUCATION", "education"),
        ("PROJECTS", "projects"),
        ("SKILLS", "technical_skills"),
        ("ACHIEVEMENTS & CERTIFICATIONS", "achievements"),
    ]

    header = normalized.sections[0].entries[0]
    assert header["name"] == "AARAV MEHTA"
    assert header["email"] == "aarav.mehta@example.com"
    assert header["phone"] == "+91 90000 00000"
    assert header["links"] == [
        "github.com/aaravmehta",
        "linkedin.com/in/aaravmehta",
        "leetcode.com/u/aarav-mehta",
    ]

    work_entries = normalized.sections[1].entries
    assert len(work_entries) == 5
    assert work_entries[0]["organization"] == "Example Technologies"
    assert work_entries[0]["role"] == "SDE Intern"
    assert work_entries[0]["location"] == "Pune, India"
    assert work_entries[0]["end_date"] == "2026"
    assert work_entries[0]["entry_type"] == "internship"
    assert (work_entries[2]["start_date"], work_entries[2]["end_date"]) == ("2025", "2026")
    assert (work_entries[3]["role"], work_entries[3]["organization"]) == (
        "Data Science Lead",
        "Robotics Society",
    )
    assert [entry["entry_type"] for entry in work_entries] == [
        "internship",
        "internship",
        "leadership",
        "leadership",
        "leadership",
    ]

    education_entries = normalized.sections[2].entries
    assert len(education_entries) == 2
    assert education_entries[0]["institution"] == "Example Institute of Technology (EIT)"
    assert education_entries[0]["degree"] == "Bachelor of Technology"
    assert education_entries[0]["field_of_study"] == "Computer Science & Engineering"
    assert education_entries[0]["gpa"] == "9.08/10"
    assert education_entries[1]["institution"] == "P.S. Example Secondary School"
    assert education_entries[1]["degree"] == "Higher Secondary Education"
    assert education_entries[1]["graduation_date"] == "May 2023"

    project_entries = normalized.sections[3].entries
    assert [entry["title"] for entry in project_entries] == [
        "POLARIS \u2013 Agentic RAG Platform",
        "KRED \u2013 Financial Intelligence Platform",
        "AgroNome \u2013 Smart Agriculture Platform",
        "AutCore",
        "LLM-based SRE agent",
    ]
    assert [entry["group_title"] for entry in project_entries] == [
        None,
        None,
        None,
        "Additional Projects",
        "Additional Projects",
    ]
    assert project_entries[0]["technologies"] == ["LangGraph", "Groq", "ChromaDB"]
    assert project_entries[1]["metadata"] == ["Vashisht Hackathon \u2013 1st Place"]
    assert project_entries[1]["achievements"] == ["Vashisht Hackathon \u2013 1st Place"]
    assert project_entries[2]["metadata"] == ["Award: 6 Lakhs"]
    assert project_entries[2]["achievements"] == ["Award: 6 Lakhs"]
    assert all(
        "Vashisht Hackathon" not in line and "Award:" not in line
        for entry in project_entries[1:3]
        for line in entry["description"]
    )
    assert "Additional Projects" in project_entries[3]["raw_text"]
    assert all(entry["description"] for entry in project_entries)

    skills_section = normalized.sections[4]
    assert [subsection["title"] for subsection in skills_section.subsections] == [
        "Languages",
        "Web Technologies",
        "Core CS",
        "AI & ML",
        "Frameworks & Tools",
        "Databases & Cloud",
    ]
    assert skills_section.subsections[0]["items"] == [
        "Python",
        "Java",
        "JavaScript",
        "TypeScript",
        "C/C++",
        "SQL",
    ]
    assert "REST APIs" in skills_section.subsections[2]["items"]
    assert len(skills_section.entries) == 6

    achievement_entries = normalized.sections[5].entries
    assert len(achievement_entries) == 7
    assert achievement_entries[0]["title"] == "Hackathons & Competitions"
    assert achievement_entries[0]["entry_type"] == "award"
    assert achievement_entries[0]["date"] == "2025"
    assert "HackHub\u201925" in achievement_entries[0]["description"]
    assert "Pitchathon\u201924" in achievement_entries[0]["description"]
    assert achievement_entries[1]["title"] == "Patent Published"
    assert achievement_entries[1]["entry_type"] == "patent"
    assert achievement_entries[1]["identifier"] == "202541067987"
    assert achievement_entries[1]["patent_number"] == "202541067987"
    assert achievement_entries[1]["date"] is None
    assert "Patent No: 202541067987" in achievement_entries[1]["description"]
    certifications = achievement_entries[2:]
    assert all(entry["entry_type"] == "certification" for entry in certifications)
    assert all(entry["group_title"] == "Certifications" for entry in certifications)
    assert [(entry["name"], entry["issuer"]) for entry in certifications] == [
        ("Supervised ML: Regression & Classification", "Stanford"),
        ("Advanced ML Algorithms", "Stanford"),
        ("Machine Learning with Python", "IBM"),
        ("Introduction to Generative AI", "Google"),
        ("AWS ML Foundations", "AWS"),
    ]
    assert all(entry["raw_text"] for entry in certifications)
    assert [subsection["title"] for subsection in normalized.sections[5].subsections] == [
        "Achievements",
        "Certifications",
    ]
    assert normalized.sections[5].subsections[0]["items"] == [
        "Hackathons & Competitions",
        "Patent Published",
    ]
    assert len(normalized.sections[5].subsections[1]["entries"]) == 5
    validation = normalized.validation
    assert validation["passed"] is True
    assert validation["content_preservation"]["preservation_ratio"] == 1.0
    assert validation["content_preservation"]["missing_lines"] == []
    assert validation["content_preservation"]["duplicate_lines"] == []
    assert validation["classification"]["incorrect_section_assignments"] == []
    assert validation["classification"]["accidental_merges"] == []


def test_two_column_profile_fixture_extracts_nested_sections_and_metadata() -> None:
    normalized = normalize_document(make_two_column_profile_document())

    assert [item["raw_text"] for item in normalized.unclassified_content] == [
        "Computer Science undergraduate focused on app development and automation.",
        "Demonstrated leadership through event organization and data analysis.",
    ]
    assert normalized.candidate_headings == [
        "EDUCATION",
        "COURSEWORK",
        "SKILLS",
        "CLUB ACTIVITIES",
        "EXPERIENCE",
        "PROJECTS",
    ]
    sections = {section.canonical_name: section for section in normalized.sections}
    assert set(sections) == {
        "contact_information",
        "education",
        "coursework",
        "technical_skills",
        "extracurricular_activities",
        "work_experience",
        "projects",
    }
    header = sections["contact_information"].entries[0]
    assert header["name"] == "MAYA KRISHNAN"
    assert header["email"] == "maya.k@example.com"
    assert header["phone"] == "+91 90000 11111"
    assert header["links"] == [
        "github.com/maya-dev",
        "linkedin.com/in/maya-dev",
    ]

    education = sections["education"].entries
    assert [(entry["institution"], entry["degree"]) for entry in education] == [
        ("NORTHFIELD INSTITUTE OF TECHNOLOGY", "B.Tech"),
        ("SECOND INSTITUTE OF SCIENCE", "BS"),
        ("CITY PUBLIC SCHOOL", None),
    ]
    assert education[0]["field_of_study"] == "Computer Science"
    assert education[0]["location"] == "Example City, India"
    assert education[0]["gpa"] == "9.32 / 10.0"
    assert (education[0]["start_date"], education[0]["end_date"]) == (None, "May 2027")
    assert education[1]["field_of_study"] == "Data Science"
    assert education[1]["gpa"] == "8.75 / 10.0"
    assert education[2]["location"] == "Example City, India"
    assert education[2]["graduation_date"] == "May 2023"

    assert [entry["title"] for entry in sections["coursework"].entries] == [
        "Computer Networks",
        "Design and Analysis of Algorithms",
        "Computer Architecture",
        "Compiler Design",
        "Cloud Computing",
        "Operating Systems",
        "Tools of Data Science",
        "Prompt Engineering",
    ]

    skills = sections["technical_skills"]
    assert [subsection["title"] for subsection in skills.subsections] == [
        "Programming",
        "Soft Skills",
    ]
    assert skills.entries[0]["skills"] == [
        "Python",
        "Java",
        "SQL",
        "React",
        "Node.js",
    ]
    assert skills.entries[1]["skills"] == ["Communication", "Teamwork"]

    clubs = sections["extracurricular_activities"].entries
    assert [(entry["organization"], entry["role"]) for entry in clubs] == [
        ("Open Source Programming Club", "Cyber Security Lead"),
        ("Linux Club", "Technical Team Member"),
        ("Mathematics Club", "Content Lead"),
    ]
    assert all(entry["entry_type"] == "leadership" for entry in clubs)

    experience = sections["work_experience"].entries
    assert len(experience) == 2
    assert experience[0]["organization"] == "Northwind Systems"
    assert experience[0]["role"] == "Software Engineering Intern"
    assert experience[0]["location"] == "Example City, India"
    assert (experience[0]["start_date"], experience[0]["end_date"]) == (
        "May 2025",
        "July 2025",
    )
    assert experience[0]["entry_type"] == "internship"
    assert experience[0]["description"] == [
        "Developed Python automation scripts for reporting.",
        "Integrated APIs to reduce manual errors.",
    ]
    assert experience[1]["organization"] == "Cobalt Labs"
    assert experience[1]["role"] == "AI-Cloud Intern"
    assert experience[1]["location"] == "Remote"
    assert (experience[1]["start_date"], experience[1]["end_date"]) == (
        "May 2024",
        "Aug 2024",
    )

    projects = sections["projects"].entries
    assert [entry["title"] for entry in projects] == [
        "ORBIT | Group Discussion Game App",
        "LEDGER | Legal Assistant Bot",
        "PATCHWORK | Security Research Tool",
        "STOCKROOM | Inventory Website",
        "GARDEN | Commerce Platform",
    ]
    assert projects[0]["metadata"] == ["Tech stack: Flutter, Firebase, custom models"]
    assert projects[0]["description"] == [
        "Built a real-time discussion app with argument scoring.",
        "Evaluated responses with custom ML models.",
    ]
    assert "Tech stack:" not in " ".join(projects[0]["description"])
    assert projects[3]["metadata"] == ["Tech stack: Next.js, Firebase, Figma"]
    assert projects[4]["description"] == ["Designed product catalog and checkout flows."]

    validation = normalized.validation
    assert validation["passed"] is True
    assert validation["content_preservation"]["source_line_count"] == 64
    assert validation["content_preservation"]["preserved_line_count"] == 64
    assert validation["content_preservation"]["preservation_ratio"] == 1.0
    assert validation["content_preservation"]["missing_lines"] == []
    assert validation["content_preservation"]["duplicate_lines"] == []
    assert validation["classification"]["unclassified_line_count"] == 2
    assert validation["classification"]["incorrect_section_assignments"] == []
    assert validation["classification"]["accidental_merges"] == []


def test_plain_titlecase_aliases_are_headings_while_body_lines_are_not() -> None:
    document = _synthetic_document(
        [
            _synthetic_block("SUMMARY", y=70, font_size=12),
            _synthetic_block("Engineer focused on backend systems.", y=88),
            _synthetic_block("Skills", y=110, font_size=9, bold=False),
            _synthetic_block("Python, SQL, FastAPI", y=128),
            _synthetic_block("research.", y=146),
        ]
    )
    normalized = normalize_document(document)
    assert [section.heading for section in normalized.sections] == ["SUMMARY", "Skills"]
    assert [section.canonical_name for section in normalized.sections] == [
        "professional_summary",
        "technical_skills",
    ]
    assert normalized.unclassified_content == []
    assert normalized.sections[1].raw_text == "Python, SQL, FastAPI\nresearch."
    assert normalized.sections[1].entries[0]["skills"] == [
        "Python",
        "SQL",
        "FastAPI",
        "research",
    ]
    assert normalized.sections[1].entries[0]["raw_text"] == (
        "Python, SQL, FastAPI\nresearch."
    )
    assert normalized.validation["passed"] is True


def test_additional_projects_prose_stays_grouped_without_clear_boundaries() -> None:
    entries = extract_entries(
        "projects",
        [
            "4. Additional Projects",
            "Led the development of AutCore, an AI-driven screening system with",
            "wrapped continuation and published pkstruct, a Python DSA library.",
        ],
        0.9,
    )
    assert len(entries) == 1
    assert entries[0]["title"] == "Additional Projects"
    assert entries[0]["group_title"] is None
    assert entries[0]["description"] == [
        "Led the development of AutCore, an AI-driven screening system with",
        "wrapped continuation and published pkstruct, a Python DSA library.",
    ]
    assert entries[0]["raw_text"].startswith("4. Additional Projects")


def test_validation_reports_content_preservation_separately_from_classification() -> None:
    document = _synthetic_document(
        [
            _synthetic_block("EXPERIENCE", y=20, font_size=12),
            _synthetic_block("Built API services", y=40),
            _synthetic_block("Managed team delivery", y=52),
            _synthetic_block("Stray note", y=64),
        ]
    )
    complete = NormalizedSection(
        heading="EXPERIENCE",
        content="Built API services\nManaged team delivery",
        page_number=1,
        canonical_name="work_experience",
        raw_text="Built API services\nManaged team delivery",
    )
    clean = _validate_extraction(
        document,
        [complete],
        [{"raw_text": "Stray note", "page_number": 1, "reason": "no_section_match"}],
        [],
        ["EXPERIENCE"],
    )
    assert clean["content_preservation"]["source_line_count"] == 4
    assert clean["content_preservation"]["preserved_line_count"] == 4
    assert clean["content_preservation"]["preservation_ratio"] == 1.0
    assert clean["content_preservation"]["passed"] is True
    assert clean["classification"]["classified_line_count"] == 2
    assert clean["classification"]["unclassified_line_count"] == 1
    assert clean["classification"]["passed"] is True

    missing = _validate_extraction(document, [complete], [], [], ["EXPERIENCE"])
    assert missing["content_preservation"]["passed"] is False
    assert missing["content_preservation"]["missing_lines"] == ["Stray note"]
    assert missing["classification"]["passed"] is True

    partial = NormalizedSection(
        heading="EXPERIENCE",
        content="Built API services",
        page_number=1,
        canonical_name="work_experience",
        raw_text="Built API services",
    )
    partial_result = _validate_extraction(document, [partial], [], [], ["EXPERIENCE"])
    assert partial_result["content_preservation"]["passed"] is False
    assert partial_result["content_preservation"]["missing_lines"] == [
        "Managed team delivery",
        "Stray note",
    ]
    assert partial_result["content_preservation"]["preservation_ratio"] == 0.5

    duplicate = _validate_extraction(
        _synthetic_document([_synthetic_block("Built API services", y=40)]),
        [
            NormalizedSection(
                heading="EXPERIENCE",
                content="Built API services",
                page_number=1,
                canonical_name="work_experience",
                raw_text="Built API services\nBuilt API services",
            )
        ],
        [],
        [],
        ["EXPERIENCE"],
    )
    assert duplicate["content_preservation"]["passed"] is False
    assert duplicate["content_preservation"]["duplicate_lines"] == ["Built API services"]


def test_validation_detects_accidental_merges_and_incorrect_assignments() -> None:
    merged_document = _synthetic_document(
        [
            _synthetic_block("EXPERIENCE", y=20, font_size=12),
            _synthetic_block("1. Alpha Corp", y=40, bold=True),
            _synthetic_block("Software Intern", y=52),
            _synthetic_block("2. Beta Corp", y=64, bold=True),
            _synthetic_block("Data Intern", y=76),
        ]
    )
    merged_section = NormalizedSection(
        heading="EXPERIENCE",
        content="1. Alpha Corp\nSoftware Intern\n2. Beta Corp\nData Intern",
        page_number=1,
        canonical_name="work_experience",
        raw_text="1. Alpha Corp\nSoftware Intern\n2. Beta Corp\nData Intern",
        entries=[
            {
                "organization": "Alpha Corp",
                "title": "Alpha Corp",
                "raw_text": "1. Alpha Corp\nSoftware Intern\n2. Beta Corp\nData Intern",
            }
        ],
    )
    merged = _validate_extraction(
        merged_document, [merged_section], [], [], ["EXPERIENCE"]
    )
    assert merged["content_preservation"]["passed"] is True
    assert merged["classification"]["passed"] is False
    assert merged["classification"]["accidental_merges"] == [
        {
            "section": "work_experience",
            "entry": "Alpha Corp",
            "reason": "multiple_numbered_entry_markers",
            "markers": ["Alpha Corp", "Beta Corp"],
        }
    ]

    assignment_document = _synthetic_document(
        [
            _synthetic_block("SKILLS", y=20, font_size=12),
            _synthetic_block("Python", y=40),
        ]
    )
    wrong_section = NormalizedSection(
        heading="SKILLS",
        content="Python",
        page_number=1,
        canonical_name="education",
        raw_text="Python",
    )
    wrong = _validate_extraction(
        assignment_document, [wrong_section], [], [], ["SKILLS"]
    )
    assert wrong["content_preservation"]["passed"] is True
    assert wrong["classification"]["passed"] is False
    assert wrong["classification"]["incorrect_section_assignments"] == [
        {
            "section": "education",
            "heading": "SKILLS",
            "reason": "heading_taxonomy_mismatch",
            "expected": "technical_skills",
        }
    ]

    outside_entry = NormalizedSection(
        heading="SKILLS",
        content="Python",
        page_number=1,
        canonical_name="technical_skills",
        raw_text="Python",
        entries=[{"title": "Python", "raw_text": "Invented bullet"}],
    )
    outside = _validate_extraction(
        assignment_document, [outside_entry], [], [], ["SKILLS"]
    )
    assert outside["content_preservation"]["passed"] is True
    assert outside["classification"]["passed"] is False
    assert outside["classification"]["incorrect_section_assignments"] == [
        {
            "section": "technical_skills",
            "entry": "Python",
            "line": "Invented bullet",
            "reason": "entry_content_outside_section",
        }
    ]

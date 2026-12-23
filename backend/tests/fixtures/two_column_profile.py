from __future__ import annotations

from app.parsers.base import ParsedBlock, ParsedDocument, ParsedPage

# Synthetic two-column resume fixture modeled on common sidebar/left-column
# layouts: scattered header, unheaded summary, multi-entry education with
# score/location metadata, coursework, side-by-side skill categories, clubs,
# experience with annotation metadata, and projects with metadata rows. All
# names and details are fabricated for regression tests.
Rows = tuple[float, float, float, float, float, bool, int, str]


def _row(
    y: float,
    x: float,
    x1: float,
    text: str,
    *,
    column: int,
    font_size: float = 9.0,
    bold: bool = False,
) -> tuple[float, float, float, float, float, bool, int, str]:
    return (y, x, x1, y + font_size * 1.1, font_size, bold, column, text)


ROWS: tuple[Rows, ...] = (
    # Header (left column followed by right column).
    _row(16, 110, 330, "MAYA KRISHNAN", column=0, font_size=24.0),
    _row(42, 36, 160, "github.com/maya-dev", column=0),
    _row(42, 450, 576, "+91 90000 11111", column=1),
    _row(54, 36, 190, "linkedin.com/in/maya-dev", column=0),
    _row(54, 460, 576, "maya.k@example.com", column=1),
    _row(48, 320, 420, "Example City, India", column=0),
    # Unheaded summary above the first heading.
    _row(
        82,
        36,
        540,
        "Computer Science undergraduate focused on app development and automation.",
        column=0,
    ),
    _row(
        94,
        36,
        540,
        "Demonstrated leadership through event organization and data analysis.",
        column=0,
    ),
    # Left column sections.
    _row(115, 36, 145, "EDUCATION", column=0, font_size=15.5),
    _row(135, 36, 260, "NORTHFIELD INSTITUTE OF TECHNOLOGY", column=0, font_size=12, bold=True),
    _row(148, 36, 220, "B.Tech in Computer Science", column=0, font_size=10),
    _row(160, 36, 235, "May 2027 | Example City, India", column=0),
    _row(170, 36, 150, "CGPA: 9.32 / 10.0", column=0),
    _row(188, 36, 245, "SECOND INSTITUTE OF SCIENCE", column=0, font_size=12, bold=True),
    _row(201, 36, 190, "BS in Data Science", column=0, font_size=10),
    _row(213, 36, 70, "2027", column=0),
    _row(223, 36, 150, "CGPA: 8.75 / 10.0", column=0),
    _row(241, 36, 175, "CITY PUBLIC SCHOOL", column=0, font_size=12, bold=True),
    _row(253, 36, 280, "Grad. May 2023 | Example City, India", column=0),
    _row(285, 36, 150, "COURSEWORK", column=0, font_size=15.5),
    _row(304, 36, 200, "- Computer Networks", column=0),
    _row(316, 36, 255, "- Design and Analysis of Algorithms", column=0),
    _row(328, 36, 220, "- Computer Architecture", column=0),
    _row(340, 36, 190, "- Compiler Design", column=0),
    _row(352, 36, 180, "- Cloud Computing", column=0),
    _row(364, 36, 190, "- Operating Systems", column=0),
    _row(376, 36, 205, "- Tools of Data Science", column=0),
    _row(388, 36, 195, "- Prompt Engineering", column=0),
    _row(420, 36, 130, "SKILLS", column=0, font_size=15.5),
    _row(440, 36, 120, "Programming", column=0, font_size=10, bold=True),
    _row(440, 136, 270, "Python, Java, SQL,", column=0),
    _row(450, 136, 240, "React, Node.js", column=0),
    _row(466, 36, 110, "Soft Skills", column=0, font_size=10, bold=True),
    _row(466, 136, 280, "Communication, Teamwork", column=0),
    _row(498, 36, 190, "CLUB ACTIVITIES", column=0, font_size=15.5),
    _row(518, 36, 225, "Open Source Programming Club", column=0, bold=True),
    _row(530, 36, 170, "Cyber Security Lead", column=0),
    _row(546, 36, 140, "Linux Club", column=0, bold=True),
    _row(558, 36, 190, "Technical Team Member", column=0),
    _row(574, 36, 150, "Mathematics Club", column=0, bold=True),
    _row(586, 36, 140, "Content Lead", column=0),
    # Right column sections.
    _row(115, 320, 430, "EXPERIENCE", column=1, font_size=15.5),
    _row(135, 320, 520, "Northwind Systems, Example City, India", column=1, bold=True),
    _row(148, 320, 545, "Software Engineering Intern | May 2025 \u2013 July 2025", column=1),
    _row(160, 320, 570, "- Developed Python automation scripts for reporting.", column=1),
    _row(172, 320, 570, "- Integrated APIs to reduce manual errors.", column=1),
    _row(190, 320, 440, "Cobalt Labs", column=1, bold=True),
    _row(203, 320, 555, "AI-Cloud Intern | May 2024 \u2013 Aug 2024 | Remote", column=1),
    _row(215, 320, 560, "- Built dashboards with SQL and React.", column=1),
    _row(245, 320, 420, "PROJECTS", column=1, font_size=15.5),
    _row(265, 320, 540, "1. ORBIT | Group Discussion Game App", column=1, font_size=10),
    _row(277, 320, 520, "Tech stack: Flutter, Firebase, custom models", column=1),
    _row(289, 320, 570, "- Built a real-time discussion app with argument scoring.", column=1),
    _row(301, 320, 570, "- Evaluated responses with custom ML models.", column=1),
    _row(317, 320, 505, "2. LEDGER | Legal Assistant Bot", column=1, font_size=10),
    _row(329, 320, 565, "Built a document assistant using Python and Dialogflow.", column=1),
    _row(345, 320, 525, "3. PATCHWORK | Security Research Tool", column=1, font_size=10),
    _row(357, 320, 545, "Researched wireless protocol vulnerabilities.", column=1),
    _row(373, 320, 520, "4. STOCKROOM | Inventory Website", column=1, font_size=10),
    _row(385, 320, 520, "Tech stack: Next.js, Firebase, Figma", column=1),
    _row(397, 320, 570, "- Built inventory tracking with real-time sync.", column=1),
    _row(413, 320, 500, "5. GARDEN | Commerce Platform", column=1, font_size=10),
    _row(425, 320, 520, "Tech stack: Flutter, Dart, Firebase", column=1),
    _row(437, 320, 560, "- Designed product catalog and checkout flows.", column=1),
)


def make_two_column_profile_document() -> ParsedDocument:
    blocks = [
        ParsedBlock(
            text=text,
            kind="paragraph",
            page_number=1,
            style=None,
            is_bold=bold,
            font_size=font_size,
            bbox=(x, y, x1, bottom),
            column_index=column,
        )
        for y, x, x1, bottom, font_size, bold, column, text in ROWS
    ]
    return ParsedDocument(
        format="pdf",
        pages=[ParsedPage(page_number=1, text="")],
        blocks=blocks,
        extraction_method="synthetic",
        page_count=1,
        warnings=[],
    )

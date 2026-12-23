from __future__ import annotations

import contextlib
import io
import zipfile
from collections.abc import Callable, Iterator
from pathlib import Path

import pymupdf
import pytest
from docx import Document as DocxDocument
from docx.shared import Pt
from fastapi.testclient import TestClient

from app.core.auth import AuthenticatedUser, get_optional_user
from app.core.config import Settings, get_settings
from app.database.session import reset_database_state
from app.main import create_app


def make_pdf(pages: list[list[str]] | None = None, *, encrypt_password: str | None = None) -> bytes:
    """Build a synthetic PDF in memory with text drawn on each page."""
    page_contents = pages if pages is not None else [["Ada Lovelace", "ada@example.com"]]
    document = pymupdf.open()
    for lines in page_contents:
        page = document.new_page()
        y = 72.0
        for line in lines:
            page.insert_text((72, y), line, fontsize=11, fontname="helv")
            y += 18.0
    if encrypt_password is not None:
        raw = document.tobytes(
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            owner_pw="owner-secret",
            user_pw=encrypt_password,
        )
    else:
        raw = document.tobytes()
    document.close()
    return raw


def make_positioned_pdf(
    pages: list[list[tuple[float, float, str]]],
) -> bytes:
    """Build a synthetic PDF by placing lines at explicit page coordinates."""
    document = pymupdf.open()
    for items in pages:
        page = document.new_page()
        for x, y, text in items:
            page.insert_text((x, y), text, fontsize=11, fontname="helv")
    raw = document.tobytes()
    document.close()
    return raw


def make_layout_docx(cells: list[list[str]]) -> bytes:
    """Build a synthetic DOCX whose body includes a multi-column layout table."""
    document = DocxDocument()
    document.add_paragraph("Ada Lovelace")
    document.add_paragraph("ada@example.com")
    table = document.add_table(rows=len(cells), cols=len(cells[0]))
    for row_index, row in enumerate(cells):
        for column_index, value in enumerate(row):
            table.cell(row_index, column_index).text = value
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def make_docx(
    paragraphs: list[tuple[str, str | None, bool, float | None]],
) -> bytes:
    """Build a synthetic DOCX with optional heading styles, bold and font sizes."""
    document = DocxDocument()
    for text, style_name, is_bold, font_size in paragraphs:
        paragraph = document.add_paragraph()
        if style_name:
            with contextlib.suppress(KeyError):
                paragraph.style = document.styles[style_name]
        run = paragraph.add_run(text)
        if is_bold:
            run.bold = True
        if font_size is not None:
            run.font.size = Pt(font_size)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def make_structured_resume_docx() -> bytes:
    """Build a complete multi-section synthetic DOCX resume."""
    document = DocxDocument()
    preamble = [
        "Ada Lovelace",
        "ada@example.com | +1 555 0100",
        "https://github.com/ada",
    ]
    for line in preamble:
        document.add_paragraph(line)

    def heading(text: str) -> None:
        document.add_heading(text, level=1)

    def paragraph(text: str) -> None:
        document.add_paragraph(text)

    heading("Professional Summary")
    paragraph("Backend engineer focused on reliable data pipelines.")

    heading("Work Experience")
    paragraph("Software Engineer | Analytical Engines | London | Jan 2021 - Present")
    paragraph("Built ingestion services with Python, FastAPI and SQL.")
    paragraph("Software Engineering Intern | Difference Labs | Jun 2020 - Aug 2020")
    paragraph("Built internal tooling with Python.")

    heading("Leadership")
    paragraph("President | Computing Society | 2021 - 2022")
    paragraph("Organized events and led a team of 20 volunteers.")

    heading("Education")
    paragraph("B.S. Computer Science | University of London | 2020 - 2024")
    paragraph("GPA: 3.8")
    paragraph("Relevant Coursework: Algorithms, Databases")
    paragraph("M.S. Data Science | Example College | 2024 - 2026")

    heading("Projects")
    paragraph("ResumeAI | Python, React | https://github.com/ada/resumeai")
    paragraph("- Built resume parser with React and Python.")
    paragraph("Data Pipeline | Python, SQL")
    paragraph("- Implemented ingestion pipeline with SQL.")

    heading("Certifications")
    paragraph("AWS Certified Developer | Amazon Web Services | 2022")
    paragraph("Credential ID: ABC123456")
    paragraph("Certified Kubernetes Administrator | Cloud Native Computing Foundation | 2023")

    heading("Achievements")
    paragraph("- Won first place at Example Hackathon (2021)")
    paragraph("- Published paper on distributed systems (2022)")

    heading("Skills")
    paragraph("Languages: Python, SQL, TypeScript")
    paragraph("Tools: Docker, Git, FastAPI")

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def make_no_heading_docx() -> bytes:
    """Build a synthetic resume with no explicit section headings."""
    document = DocxDocument()
    for line in [
        "Ada Lovelace",
        "ada@example.com | +1 555 0100",
        "https://github.com/ada",
        "Software Engineer at Analytical Engines (2021 - Present)",
        "Built backend APIs with Python and SQL.",
        "B.S. Computer Science, University of Example (2020 - 2024)",
        "AWS Certified Developer, Amazon Web Services (2022)",
        "ResumeAI project built with Python and React",
        "Won first place at Example Hackathon (2021)",
        "Skills: Python, SQL, FastAPI",
        "Some completely unknown text that fits nowhere",
    ]:
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def make_table_pdf() -> bytes:
    """Build a synthetic PDF containing a real ruled table under a heading."""
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "PROJECTS", fontsize=11, fontname="helv")
    rows = [
        ["Project", "Stack"],
        ["Resume Parser", "Python, FastAPI"],
        ["Portfolio", "React"],
    ]
    x0, y0, col_width, row_height = 72.0, 100.0, 150.0, 24.0
    for row_index, row in enumerate(rows):
        for column_index, cell in enumerate(row):
            page.insert_text(
                (x0 + column_index * col_width + 4, y0 + row_index * row_height + 16),
                cell,
                fontsize=11,
                fontname="helv",
            )
    for row_index in range(len(rows) + 1):
        page.draw_line(
            (x0, y0 + row_index * row_height),
            (x0 + 2 * col_width, y0 + row_index * row_height),
        )
    for column_index in range(3):
        page.draw_line(
            (x0 + column_index * col_width, y0),
            (x0 + column_index * col_width, y0 + len(rows) * row_height),
        )
    raw = document.tobytes()
    document.close()
    return raw


def make_two_column_table_pdf() -> bytes:
    """Build a two-column PDF where the right column contains a ruled table."""
    document = pymupdf.open()
    page = document.new_page()
    left_lines = [
        "EDUCATION",
        "B.Tech",
        "University ABC",
        "SKILLS",
        "Python, SQL",
    ]
    for index, line in enumerate(left_lines):
        page.insert_text((72, 110 + index * 20), line, fontsize=11, fontname="helv")
    page.insert_text((340, 110), "PROJECTS", fontsize=11, fontname="helv")
    rows = [
        ["Project", "Stack"],
        ["Resume Parser", "Python, FastAPI"],
        ["Portfolio", "React"],
    ]
    x0, y0, col_width, row_height = 340.0, 126.0, 90.0, 22.0
    for row_index, row in enumerate(rows):
        for column_index, cell in enumerate(row):
            page.insert_text(
                (x0 + column_index * col_width + 3, y0 + row_index * row_height + 14),
                cell,
                fontsize=9,
                fontname="helv",
            )
    for row_index in range(len(rows) + 1):
        page.draw_line(
            (x0, y0 + row_index * row_height),
            (x0 + 2 * col_width, y0 + row_index * row_height),
        )
    for column_index in range(3):
        page.draw_line(
            (x0 + column_index * col_width, y0),
            (x0 + column_index * col_width, y0 + len(rows) * row_height),
        )
    raw = document.tobytes()
    document.close()
    return raw


def make_two_column_pdf() -> bytes:
    """Build a synthetic two-column PDF with education left and skills right."""
    document = pymupdf.open()
    page = document.new_page()
    left_lines = [
        "EDUCATION",
        "B.S. Computer Science,",
        "University of Example",
        "(2020 - 2024)",
    ]
    right_lines = [
        "SKILLS",
        "Python, SQL",
        "FastAPI, Docker",
    ]
    for index, line in enumerate(left_lines):
        page.insert_text((72, 72 + index * 18), line, fontsize=11, fontname="helv")
    for index, line in enumerate(right_lines):
        page.insert_text((340, 72 + index * 18), line, fontsize=11, fontname="helv")
    raw = document.tobytes()
    document.close()
    return raw


def make_resume_pdf() -> bytes:
    return make_pdf(
        [
            [
                "ADA LOVELACE",
                "ada@example.com | +1 555 0100",
                "Summary",
                "Backend engineer focused on reliable data pipelines.",
                "Experience",
                "Software Engineer, Analytical Engines (2021 - Present)",
                "Built ingestion services and improved throughput by 30%.",
                "Education",
                "B.S. Computer Science, University of London",
                "Skills",
                "Python, SQL, FastAPI, Docker",
            ]
        ]
    )


def make_resume_docx(*, include_table: bool = True) -> bytes:
    document = DocxDocument()
    document.add_heading("Ada Lovelace", level=0)
    document.add_paragraph("ada@example.com | +1 555 0100")
    document.add_heading("Summary", level=1)
    document.add_paragraph("Backend engineer focused on reliable data pipelines.")
    document.add_heading("Experience", level=1)
    document.add_paragraph("Software Engineer, Analytical Engines (2021 - Present)")
    document.add_paragraph("Built ingestion services and improved throughput by 30%.")
    if include_table:
        table = document.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "Project"
        table.cell(0, 1).text = "Stack"
        table.cell(1, 0).text = "Resume Parser"
        table.cell(1, 1).text = "Python, FastAPI"
    document.add_heading("Education", level=1)
    document.add_paragraph("B.S. Computer Science, University of London")
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def make_empty_docx() -> bytes:
    document = DocxDocument()
    # Remove the default empty paragraph so the document has no content.
    body = document.element.body
    for paragraph in list(body.iterchildren()):
        if paragraph.tag.rsplit("}", 1)[-1] == "p":
            body.remove(paragraph)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def make_malformed_docx() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types></Types>")
        archive.writestr("word/document.xml", "<w:document><broken")
    return buffer.getvalue()


def make_macro_docx() -> bytes:
    base = make_resume_docx(include_table=False)
    buffer = io.BytesIO(base)
    output = io.BytesIO()
    with zipfile.ZipFile(buffer, "r") as source, zipfile.ZipFile(output, "w") as target:
        for item in source.infolist():
            target.writestr(item, source.read(item.filename))
        target.writestr("word/vbaProject.bin", b"fake-macro-payload")
    return output.getvalue()


def make_plain_zip() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("readme.txt", "not a resume")
    return buffer.getvalue()


@pytest.fixture
def settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Settings]:
    base_dir = tmp_path
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{(base_dir / 'test.db').as_posix()}")
    monkeypatch.setenv("STORAGE_DIR", str(base_dir / "storage"))
    monkeypatch.setenv("AUTO_CREATE_TABLES", "true")
    monkeypatch.setenv("MAX_UPLOAD_BYTES", str(10 * 1024 * 1024))
    monkeypatch.setenv("PARSER_TIMEOUT_SECONDS", "5")
    monkeypatch.setenv("GUEST_RETENTION_HOURS", "24")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "")
    monkeypatch.setenv("SUPABASE_URL", "")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "")
    get_settings.cache_clear()
    reset_database_state()
    yield get_settings()
    reset_database_state()
    get_settings.cache_clear()


@pytest.fixture
def app(settings: Settings):  # type: ignore[no-untyped-def]
    application = create_app()
    yield application
    application.dependency_overrides.clear()


@pytest.fixture
def client(app, settings: Settings) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    with TestClient(app) as test_client:
        yield test_client


def authenticate(app, user_id: str | None) -> None:  # type: ignore[no-untyped-def]
    """Override optional auth for API tests; None simulates a guest."""
    user = AuthenticatedUser(id=user_id) if user_id else None
    app.dependency_overrides[get_optional_user] = lambda: user


def upload_resume(
    client: TestClient,
    *,
    content: bytes,
    filename: str = "resume.pdf",
    content_type: str = "application/pdf",
    data: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
):  # type: ignore[no-untyped-def]
    return client.post(
        "/api/v1/resumes/upload",
        files={"file": (filename, content, content_type)},
        data=data or {},
        headers=headers or {},
    )


UploadHelper = Callable[..., object]

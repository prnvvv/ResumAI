from __future__ import annotations

import io
import zipfile
from collections.abc import Callable, Iterator
from pathlib import Path

import pymupdf
import pytest
from docx import Document as DocxDocument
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


def make_resume_pdf() -> bytes:
    return make_pdf(
        [
            [
                "ADA LOVELACE",
                "ada@example.com | +1 555 0100",
                "SUMMARY",
                "Backend engineer focused on reliable data pipelines.",
                "EXPERIENCE",
                "Software Engineer, Analytical Engines (2021 - Present)",
                "Built ingestion services and improved throughput by 30%.",
                "EDUCATION",
                "B.S. Computer Science, University of London",
                "SKILLS",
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

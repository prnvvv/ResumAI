from __future__ import annotations

from pathlib import Path

import pytest

from app.domain.errors import (
    CorruptedDocumentError,
    PasswordProtectedPdfError,
)
from app.domain.resume_status import ExtractionWarning
from app.normalizers.resume_normalizer import normalize_document
from app.parsers.docx_parser import DocxParser
from app.parsers.pdf_parser import PdfParser
from tests.conftest import (
    make_empty_docx,
    make_malformed_docx,
    make_pdf,
    make_resume_docx,
    make_resume_pdf,
)


def test_pdf_single_page_extracts_text_and_sections(tmp_path: Path) -> None:
    path = tmp_path / "resume.pdf"
    path.write_bytes(make_resume_pdf())
    parsed = PdfParser().parse(path)
    assert parsed.format == "pdf"
    assert parsed.page_count == 1
    assert parsed.extraction_method == "pymupdf"
    assert len(parsed.pages) == 1
    assert "ADA LOVELACE" in parsed.pages[0].text
    assert parsed.warnings == []

    normalized = normalize_document(parsed)
    headings = [section.heading for section in normalized.sections]
    assert "Header" in headings
    assert "Summary" in headings
    assert "Experience" in headings
    assert "Education" in headings
    assert "Skills" in headings
    experience = next(section for section in normalized.sections if section.heading == "Experience")
    assert "Analytical Engines" in experience.content
    assert experience.page_number == 1
    assert "ADA LOVELACE" in normalized.raw_text


def test_pdf_multi_page_preserves_page_numbers(tmp_path: Path) -> None:
    path = tmp_path / "multi.pdf"
    path.write_bytes(
        make_pdf(
            [
                ["ADA LOVELACE", "SUMMARY", "Engineer building reliable systems."],
                ["EXPERIENCE", "Software Engineer at Analytical Engines."],
                ["EDUCATION", "B.S. Computer Science"],
            ]
        )
    )
    parsed = PdfParser().parse(path)
    assert parsed.page_count == 3
    assert [page.page_number for page in parsed.pages] == [1, 2, 3]
    normalized = normalize_document(parsed)
    experience = next(
        section for section in normalized.sections if section.canonical_name == "work_experience"
    )
    assert experience.heading == "EXPERIENCE"
    assert experience.page_number == 2
    education = next(
        section for section in normalized.sections if section.canonical_name == "education"
    )
    assert education.heading == "EDUCATION"
    assert education.page_number == 3


def test_pdf_empty_page_produces_warning(tmp_path: Path) -> None:
    path = tmp_path / "mixed.pdf"
    path.write_bytes(
        make_pdf(
            [
                ["ADA LOVELACE", "SUMMARY", "Engineer building reliable systems."],
                [],
            ]
        )
    )
    parsed = PdfParser().parse(path)
    assert ExtractionWarning.EMPTY_PAGES_PRESENT.value in parsed.warnings
    assert parsed.pages[1].text == ""


def test_pdf_scanned_no_text_produces_warning(tmp_path: Path) -> None:
    path = tmp_path / "scanned.pdf"
    path.write_bytes(make_pdf([[]]))
    parsed = PdfParser().parse(path)
    assert ExtractionWarning.SCANNED_PDF_NO_TEXT.value in parsed.warnings
    assert parsed.pages[0].text == ""
    normalized = normalize_document(parsed)
    assert normalized.raw_text == ""


def test_pdf_corrupted_raises(tmp_path: Path) -> None:
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"%PDF-1.7\nnot really a pdf")
    with pytest.raises(CorruptedDocumentError):
        PdfParser().parse(path)


def test_password_protected_pdf_raises(tmp_path: Path) -> None:
    path = tmp_path / "locked.pdf"
    path.write_bytes(make_pdf([["ADA LOVELACE", "SECRET"]], encrypt_password="secret"))
    with pytest.raises(PasswordProtectedPdfError):
        PdfParser().parse(path)


def test_docx_extracts_paragraphs_headings_and_tables(tmp_path: Path) -> None:
    path = tmp_path / "resume.docx"
    path.write_bytes(make_resume_docx())
    parsed = DocxParser().parse(path)
    assert parsed.format == "docx"
    assert parsed.extraction_method == "python-docx"
    assert parsed.page_count is None
    assert parsed.pages == []
    table_blocks = [block for block in parsed.blocks if block.kind == "table"]
    assert len(table_blocks) == 1
    assert table_blocks[0].rows == [["Project", "Stack"], ["Resume Parser", "Python, FastAPI"]]

    normalized = normalize_document(parsed)
    headings = [section.heading for section in normalized.sections]
    assert "Summary" in headings
    assert "Experience" in headings
    assert "Education" in headings
    assert len(normalized.tables) == 1
    assert normalized.tables[0].rows[1][0] == "Resume Parser"
    assert "Resume Parser | Python, FastAPI" in normalized.raw_text


def test_docx_empty_document_produces_warning(tmp_path: Path) -> None:
    path = tmp_path / "empty.docx"
    path.write_bytes(make_empty_docx())
    parsed = DocxParser().parse(path)
    assert ExtractionWarning.EMPTY_DOCUMENT.value in parsed.warnings
    assert parsed.blocks == []


def test_docx_malformed_raises(tmp_path: Path) -> None:
    path = tmp_path / "malformed.docx"
    path.write_bytes(make_malformed_docx())
    with pytest.raises(CorruptedDocumentError):
        DocxParser().parse(path)

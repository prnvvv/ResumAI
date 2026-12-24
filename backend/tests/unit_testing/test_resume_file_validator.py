from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import Settings
from app.domain.errors import (
    ArchiveNotAllowedError,
    CorruptedDocumentError,
    FileTypeMismatchError,
    InvalidFileSignatureError,
    LegacyDocUnsupportedError,
    MacroEnabledDocumentError,
    UnsupportedExtensionError,
    UnsupportedMimeTypeError,
)
from app.validators.resume_file_validator import validate_received_file
from tests.conftest import (
    make_macro_docx,
    make_pdf,
    make_plain_zip,
    make_resume_docx,
)


def _validate(
    tmp_path: Path,
    settings: Settings,
    *,
    content: bytes,
    filename: str,
    mime: str | None,
):  # type: ignore[no-untyped-def]
    path = tmp_path / "upload.bin"
    path.write_bytes(content)
    return validate_received_file(
        temp_path=path,
        filename=filename,
        declared_mime=mime,
        size_bytes=len(content),
        checksum="0" * 64,
        settings=settings,
    )


def test_valid_pdf_passes(tmp_path: Path, settings: Settings) -> None:
    received = _validate(
        tmp_path, settings, content=make_pdf(), filename="resume.pdf", mime="application/pdf"
    )
    assert received.format == "pdf"
    assert received.filename == "resume.pdf"


def test_valid_docx_passes(tmp_path: Path, settings: Settings) -> None:
    received = _validate(
        tmp_path,
        settings,
        content=make_resume_docx(),
        filename="Resume.DOCX",
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    assert received.format == "docx"


def test_generic_mime_is_accepted_when_signature_matches(
    tmp_path: Path, settings: Settings
) -> None:
    received = _validate(
        tmp_path,
        settings,
        content=make_pdf(),
        filename="resume.pdf",
        mime="application/octet-stream",
    )
    assert received.format == "pdf"


def test_unsupported_extension_rejected(tmp_path: Path, settings: Settings) -> None:
    with pytest.raises(UnsupportedExtensionError):
        _validate(tmp_path, settings, content=b"hello", filename="resume.txt", mime="text/plain")


def test_missing_extension_rejected(tmp_path: Path, settings: Settings) -> None:
    with pytest.raises(UnsupportedExtensionError):
        _validate(tmp_path, settings, content=make_pdf(), filename="resume", mime="application/pdf")


def test_wrong_signature_rejected(tmp_path: Path, settings: Settings) -> None:
    with pytest.raises(InvalidFileSignatureError):
        _validate(
            tmp_path,
            settings,
            content=b"not a real pdf",
            filename="resume.pdf",
            mime="application/pdf",
        )


def test_executable_disguised_as_pdf_rejected(tmp_path: Path, settings: Settings) -> None:
    with pytest.raises(InvalidFileSignatureError):
        _validate(
            tmp_path,
            settings,
            content=b"MZ\x90\x00fake exe",
            filename="resume.pdf",
            mime="application/pdf",
        )


def test_legacy_doc_rejected_with_clear_message(tmp_path: Path, settings: Settings) -> None:
    ole = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 64
    with pytest.raises(LegacyDocUnsupportedError) as exc_info:
        _validate(tmp_path, settings, content=ole, filename="resume.doc", mime="application/msword")
    assert "PDF or DOCX" in exc_info.value.message


def test_ole_renamed_pdf_rejected(tmp_path: Path, settings: Settings) -> None:
    ole = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 64
    with pytest.raises(InvalidFileSignatureError):
        _validate(tmp_path, settings, content=ole, filename="resume.pdf", mime="application/pdf")


def test_archive_disguised_as_docx_rejected(tmp_path: Path, settings: Settings) -> None:
    with pytest.raises(ArchiveNotAllowedError):
        _validate(
            tmp_path,
            settings,
            content=make_plain_zip(),
            filename="resume.docx",
            mime="application/octet-stream",
        )


def test_zip_disguised_as_pdf_rejected(tmp_path: Path, settings: Settings) -> None:
    with pytest.raises(InvalidFileSignatureError):
        _validate(
            tmp_path,
            settings,
            content=make_resume_docx(),
            filename="resume.pdf",
            mime="application/pdf",
        )


def test_pdf_contents_named_docx_rejected_as_mismatch(tmp_path: Path, settings: Settings) -> None:
    with pytest.raises(FileTypeMismatchError):
        _validate(
            tmp_path,
            settings,
            content=make_pdf(),
            filename="resume.docx",
            mime="application/octet-stream",
        )


def test_macro_enabled_docx_rejected(tmp_path: Path, settings: Settings) -> None:
    with pytest.raises(MacroEnabledDocumentError):
        _validate(
            tmp_path,
            settings,
            content=make_macro_docx(),
            filename="resume.docx",
            mime="application/octet-stream",
        )


def test_wrong_mime_type_rejected(tmp_path: Path, settings: Settings) -> None:
    with pytest.raises(UnsupportedMimeTypeError):
        _validate(tmp_path, settings, content=make_pdf(), filename="resume.pdf", mime="text/html")


def test_empty_file_rejected(tmp_path: Path, settings: Settings) -> None:
    from app.domain.errors import EmptyFileError

    with pytest.raises(EmptyFileError):
        _validate(tmp_path, settings, content=b"", filename="resume.pdf", mime="application/pdf")


def test_oversized_file_rejected(tmp_path: Path, settings: Settings) -> None:
    settings.max_upload_bytes = 100
    from app.domain.errors import FileTooLargeError

    with pytest.raises(FileTooLargeError):
        _validate(
            tmp_path,
            settings,
            content=make_pdf(),
            filename="resume.pdf",
            mime="application/pdf",
        )


def test_corrupted_pdf_rejected_at_validation(tmp_path: Path, settings: Settings) -> None:
    with pytest.raises(CorruptedDocumentError):
        _validate(
            tmp_path,
            settings,
            content=b"%PDF-1.7\nthis is not a valid pdf body",
            filename="resume.pdf",
            mime="application/pdf",
        )


def test_zip_bomb_expansion_limit_rejected(tmp_path: Path, settings: Settings) -> None:
    settings.max_zip_uncompressed_bytes = 10
    with pytest.raises(ArchiveNotAllowedError):
        _validate(
            tmp_path,
            settings,
            content=make_resume_docx(),
            filename="resume.docx",
            mime="application/octet-stream",
        )


def test_path_traversal_filename_is_sanitized(tmp_path: Path, settings: Settings) -> None:
    received = _validate(
        tmp_path,
        settings,
        content=make_pdf(),
        filename="..\\..\\evil/resume.pdf",
        mime="application/pdf",
    )
    assert "/" not in received.filename
    assert "\\" not in received.filename
    assert received.filename == "resume.pdf"

from __future__ import annotations

import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from app.domain.errors import (
    ArchiveNotAllowedError,
    CorruptedDocumentError,
    InvalidFileSignatureError,
    LegacyDocUnsupportedError,
    MacroEnabledDocumentError,
    UnsupportedExtensionError,
)

DetectedFormat = Literal["pdf", "docx", "doc", "archive", "executable", "unknown"]

PDF_MAGIC = b"%PDF-"
ZIP_MAGICS = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")
OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
EXECUTABLE_MAGICS = (
    b"MZ",
    b"\x7fELF",
    b"\xca\xfe\xba\xbe",
    b"\xcf\xfa\xed\xfe",
    b"\xfe\xed\xfa\xcf",
)
ARCHIVE_MAGICS = (b"Rar!\x1a\x07", b"7z\xbc\xaf\x27\x1c", b"\x1f\x8b", b"BZh", b"\xfd7zXZ\x00")

ALLOWED_EXTENSIONS = {"pdf", "docx"}
ALLOWED_MIME_TYPES: dict[str, set[str]] = {
    "pdf": {"application/pdf"},
    "docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
        "application/octet-stream",
    },
}
GENERIC_MIME_TYPES = {"application/octet-stream", ""}


@dataclass(frozen=True, slots=True)
class FileDetectionResult:
    """Result of sniffing a document's actual format from its bytes."""

    detected_format: DetectedFormat
    declared_extension: str
    declared_mime: str | None
    zip_has_word_document: bool = False
    zip_has_macros: bool = False


def file_extension(filename: str | None) -> str:
    """Return the lower-case extension without the leading dot."""
    if not filename:
        return ""
    return Path(filename).suffix.lower().lstrip(".")


def read_header(file_path: Path, size: int = 1024) -> bytes:
    """Read a bounded header from the start of a file."""
    with file_path.open("rb") as handle:
        return handle.read(size)


def inspect_zip(file_path: Path, max_uncompressed_bytes: int) -> tuple[bool, bool]:
    """Inspect a ZIP container for Word document parts and macro payloads.

    Returns (has_word_document, has_macros). Raises CorruptedDocumentError for
    malformed archives and ArchiveNotAllowedError for zip bombs.
    """
    try:
        with zipfile.ZipFile(file_path) as archive:
            names = set(archive.namelist())
            if len(names) > 10_000:
                raise ArchiveNotAllowedError("The archive contains too many entries.")
            total_uncompressed = sum(info.file_size for info in archive.infolist())
            if total_uncompressed > max_uncompressed_bytes:
                raise ArchiveNotAllowedError("The archive expands beyond the allowed size limit.")
            has_word = "[Content_Types].xml" in names and "word/document.xml" in names
            has_macros = any(name.lower().endswith("vbaproject.bin") for name in names)
            return has_word, has_macros
    except zipfile.BadZipFile as exc:
        raise CorruptedDocumentError("The DOCX container is not a valid ZIP archive.") from exc


def detect_file_type(
    file_path: Path,
    *,
    filename: str | None,
    content_type: str | None,
    max_zip_uncompressed_bytes: int,
) -> FileDetectionResult:
    """Detect the real document format using signatures and container structure.

    Extension and MIME type are treated as supplementary declarations only.
    """
    extension = file_extension(filename)
    header = read_header(file_path)
    declared_mime = content_type.lower().split(";")[0].strip() if content_type else None

    if extension and extension not in ALLOWED_EXTENSIONS:
        if extension == "doc":
            raise LegacyDocUnsupportedError()
        raise UnsupportedExtensionError(
            f"Unsupported file extension '.{extension}'. Upload a PDF or DOCX resume.",
            details={"extension": extension, "allowed_extensions": sorted(ALLOWED_EXTENSIONS)},
        )
    if not extension:
        raise UnsupportedExtensionError(
            "The file has no extension. Upload a PDF or DOCX resume.",
            details={"allowed_extensions": sorted(ALLOWED_EXTENSIONS)},
        )

    if header.startswith(OLE_MAGIC):
        if extension == "doc":
            raise LegacyDocUnsupportedError()
        raise InvalidFileSignatureError(
            "The file is a legacy Office document, not a PDF or DOCX.",
            details={"detected_format": "doc"},
        )
    for magic in EXECUTABLE_MAGICS:
        if header.startswith(magic):
            raise InvalidFileSignatureError(
                "Executable files aren't accepted. Upload a PDF or DOCX resume.",
                details={"detected_format": "executable"},
            )
    if any(header.startswith(magic) for magic in ZIP_MAGICS):
        if extension == "pdf":
            raise InvalidFileSignatureError(
                "This file is a ZIP archive, not a PDF. Upload the original PDF export.",
                details={"detected_format": "archive"},
            )
        has_word, has_macros = inspect_zip(file_path, max_zip_uncompressed_bytes)
        if not has_word:
            raise ArchiveNotAllowedError()
        if has_macros:
            raise MacroEnabledDocumentError()
        return FileDetectionResult(
            detected_format="docx",
            declared_extension=extension,
            declared_mime=declared_mime,
            zip_has_word_document=has_word,
            zip_has_macros=has_macros,
        )
    if any(header.startswith(magic) for magic in ARCHIVE_MAGICS):
        raise ArchiveNotAllowedError()
    if PDF_MAGIC in header[:1024]:
        return FileDetectionResult(
            detected_format="pdf",
            declared_extension=extension,
            declared_mime=declared_mime,
        )

    if extension == "pdf":
        raise InvalidFileSignatureError(
            "The file doesn't start with a valid PDF signature.",
            details={"detected_format": "unknown"},
        )
    raise InvalidFileSignatureError(
        "The file doesn't contain a valid DOCX (Office Open XML) container.",
        details={"detected_format": "unknown"},
    )

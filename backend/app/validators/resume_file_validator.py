from __future__ import annotations

import hashlib
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from app.core.config import Settings
from app.domain.errors import (
    CorruptedDocumentError,
    EmptyFileError,
    FileTooLargeError,
    FileTypeMismatchError,
    PasswordProtectedPdfError,
    UnsupportedMimeTypeError,
)
from app.validators.file_detection import (
    ALLOWED_MIME_TYPES,
    GENERIC_MIME_TYPES,
    DetectedFormat,
    detect_file_type,
)

_UNSAFE_FILENAME = re.compile(r"[\x00-\x1f\x7f<>:\"/\\|?*]")
_CHUNK_SIZE = 1024 * 1024


@dataclass(slots=True)
class ReceivedFile:
    """A validated uploaded file staged in a temporary location."""

    temp_path: Path
    filename: str
    declared_mime: str | None
    format: DetectedFormat
    size_bytes: int
    checksum: str


def sanitize_filename(filename: str | None) -> str:
    """Return a safe display filename derived from the client-supplied name."""
    raw = (filename or "").replace("\\", "/").split("/")[-1].strip()
    cleaned = _UNSAFE_FILENAME.sub("_", raw).strip(" .")
    if not cleaned:
        cleaned = "resume"
    if len(cleaned) > 200:
        stem, dot, suffix = cleaned.rpartition(".")
        if dot and len(suffix) <= 10:
            cleaned = f"{stem[: 200 - len(suffix) - 1]}.{suffix}"
        else:
            cleaned = cleaned[:200]
    return cleaned


def stream_upload_to_temp(
    upload_file: object,
    temp_dir: Path,
    *,
    max_upload_bytes: int,
) -> tuple[Path, int, str]:
    """Stream an UploadFile to a temp path while enforcing size limits and hashing.

    Never loads the full upload into memory.
    """
    temp_dir.mkdir(parents=True, exist_ok=True)
    temp_path = temp_dir / "upload.bin"
    digest = hashlib.sha256()
    total = 0
    # Starlette 1.x UploadFile.read is async; the underlying spooled file is
    # synchronous and keeps this service usable from sync routes/threadpools.
    source = getattr(upload_file, "file", upload_file)
    read = source.read  # type: ignore[attr-defined]
    try:
        with temp_path.open("wb") as destination:
            while True:
                chunk = read(_CHUNK_SIZE)
                if not chunk:
                    break
                if not isinstance(chunk, (bytes, bytearray)):
                    raise EmptyFileError("The uploaded file could not be read.")
                total += len(chunk)
                if total > max_upload_bytes:
                    raise FileTooLargeError(
                        "The file exceeds the maximum allowed upload size.",
                        details={"max_bytes": max_upload_bytes},
                    )
                digest.update(chunk)
                destination.write(chunk)
    except (FileTooLargeError, EmptyFileError):
        temp_path.unlink(missing_ok=True)
        raise
    except OSError as exc:
        temp_path.unlink(missing_ok=True)
        raise EmptyFileError("The uploaded file could not be read.") from exc

    if total == 0:
        temp_path.unlink(missing_ok=True)
        raise EmptyFileError()
    return temp_path, total, digest.hexdigest()


def validate_mime(declared_mime: str | None, detected_format: str) -> None:
    """Reject a clearly incompatible declared MIME type."""
    if not declared_mime:
        return
    mime = declared_mime.lower().split(";")[0].strip()
    if mime in GENERIC_MIME_TYPES:
        return
    allowed = ALLOWED_MIME_TYPES.get(detected_format, set())
    if mime not in allowed:
        raise UnsupportedMimeTypeError(
            "The declared content type does not match a supported PDF or DOCX file.",
            details={"declared_mime": mime, "detected_format": detected_format},
        )


def validate_pdf_structure(temp_path: Path) -> None:
    """Inspect the PDF structure for corruption, encryption, and empty pages."""
    try:
        document = pymupdf.open(stream=temp_path.read_bytes(), filetype="pdf")
    except Exception as exc:
        raise CorruptedDocumentError("The PDF is corrupted or could not be opened.") from exc
    try:
        if document.needs_pass:
            raise PasswordProtectedPdfError()
        if document.page_count <= 0:
            raise CorruptedDocumentError("The PDF contains no readable pages.")
        for index in range(document.page_count):
            try:
                document.load_page(index)
            except Exception as exc:
                raise CorruptedDocumentError(
                    f"The PDF could not be read on page {index + 1}."
                ) from exc
    finally:
        document.close()


def validate_docx_structure(temp_path: Path, max_uncompressed_bytes: int) -> None:
    """Verify the DOCX package can be opened and contains a Word document part."""
    try:
        with zipfile.ZipFile(temp_path) as archive:
            names = set(archive.namelist())
            if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                raise CorruptedDocumentError("The DOCX package is missing required document parts.")
            total = sum(info.file_size for info in archive.infolist())
            if total > max_uncompressed_bytes:
                raise CorruptedDocumentError("The DOCX package expands beyond the allowed size.")
    except zipfile.BadZipFile as exc:
        raise CorruptedDocumentError("The DOCX container is malformed.") from exc


def validate_received_file(
    *,
    temp_path: Path,
    filename: str | None,
    declared_mime: str | None,
    size_bytes: int,
    checksum: str,
    settings: Settings,
) -> ReceivedFile:
    """Run signature, MIME, extension, and structural validation."""
    if size_bytes <= 0:
        raise EmptyFileError()
    if size_bytes > settings.max_upload_bytes:
        raise FileTooLargeError(details={"max_bytes": settings.max_upload_bytes})

    detection = detect_file_type(
        temp_path,
        filename=filename,
        content_type=declared_mime,
        max_zip_uncompressed_bytes=settings.max_zip_uncompressed_bytes,
    )
    if detection.detected_format not in {"pdf", "docx"}:
        raise FileTypeMismatchError()

    validate_mime(declared_mime, detection.detected_format)

    # Extension and actual signature must agree.
    expected_ext = detection.declared_extension
    if expected_ext != detection.detected_format:
        raise FileTypeMismatchError(
            f"The file has a .{expected_ext} extension but its contents are "
            f"{detection.detected_format.upper()}.",
            details={
                "declared_extension": expected_ext,
                "detected_format": detection.detected_format,
            },
        )

    if detection.detected_format == "pdf":
        validate_pdf_structure(temp_path)
    else:
        validate_docx_structure(temp_path, settings.max_zip_uncompressed_bytes)

    return ReceivedFile(
        temp_path=temp_path,
        filename=sanitize_filename(filename),
        declared_mime=declared_mime,
        format=detection.detected_format,
        size_bytes=size_bytes,
        checksum=checksum,
    )

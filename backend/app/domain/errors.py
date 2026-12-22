from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Base class for API errors that are safe to return to clients."""

    code: str = "internal_error"
    message: str = "Something went wrong."
    status_code: int = 500
    details: dict[str, Any] | None = None

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        status_code: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.message = message or type(self).message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        self.details = details
        super().__init__(self.message)


class AuthenticationError(AppError):
    code = "unauthorized"
    message = "Sign in to continue."
    status_code = 401


class ServiceUnavailableError(AppError):
    code = "service_unavailable"
    message = "The service is temporarily unavailable. Try again shortly."
    status_code = 503


class ResumeIngestionError(AppError):
    """Base error for resume ingestion failures."""

    code = "ingestion_error"
    message = "The resume could not be processed."
    status_code = 400


class EmptyFileError(ResumeIngestionError):
    code = "empty_file"
    message = "The selected file is empty. Choose a non-empty PDF or DOCX file."
    status_code = 400


class FileTooLargeError(ResumeIngestionError):
    code = "file_too_large"
    message = "The file is larger than the allowed upload limit."
    status_code = 413


class UnsupportedExtensionError(ResumeIngestionError):
    code = "unsupported_extension"
    message = "Unsupported file extension. Upload a PDF or DOCX resume."
    status_code = 415


class UnsupportedMimeTypeError(ResumeIngestionError):
    code = "unsupported_mime_type"
    message = "The file content type is not supported. Upload a PDF or DOCX resume."
    status_code = 415


class FileTypeMismatchError(ResumeIngestionError):
    code = "file_type_mismatch"
    message = "The file contents do not match its extension or content type."
    status_code = 415


class InvalidFileSignatureError(ResumeIngestionError):
    code = "invalid_file_signature"
    message = "The file signature is not a supported PDF or DOCX document."
    status_code = 415


class LegacyDocUnsupportedError(ResumeIngestionError):
    code = "legacy_doc_unsupported"
    message = (
        "Legacy .doc files aren't supported. Export your resume as PDF or DOCX and upload again."
    )
    status_code = 415


class MacroEnabledDocumentError(ResumeIngestionError):
    code = "macro_enabled_document"
    message = "Macro-enabled Word documents aren't accepted. Save the file as a standard .docx and upload again."
    status_code = 415


class ArchiveNotAllowedError(ResumeIngestionError):
    code = "archive_not_allowed"
    message = "Archives aren't accepted. Upload a single PDF or DOCX resume file."
    status_code = 415


class CorruptedDocumentError(ResumeIngestionError):
    code = "corrupted_document"
    message = "The document appears to be corrupted or malformed and could not be read."
    status_code = 422


class PasswordProtectedPdfError(ResumeIngestionError):
    code = "pdf_password_protected"
    message = "This PDF is password-protected. Remove the password or export an unlocked copy and upload again."
    status_code = 422


class ParserTimeoutError(ResumeIngestionError):
    code = "parser_timeout"
    message = "Processing this document took too long and was stopped. Try a smaller or simpler resume file."
    status_code = 504


class NotFoundError(ResumeIngestionError):
    code = "not_found"
    message = "Resume document was not found."
    status_code = 404


class NotReadyError(ResumeIngestionError):
    code = "not_ready"
    message = "The document is still being processed."
    status_code = 409


class DocumentFailedError(ResumeIngestionError):
    code = "document_failed"
    message = "The document could not be processed."
    status_code = 422


class StorageError(ResumeIngestionError):
    code = "storage_error"
    message = "The file could not be stored. Please try again."
    status_code = 503


class DatabaseError(ResumeIngestionError):
    code = "database_error"
    message = "The document record could not be saved. Please try again."
    status_code = 503


class ValidationRequestError(ResumeIngestionError):
    code = "validation_error"
    message = "Check the submitted values and try again."
    status_code = 422


def error_payload(
    *,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    """Build the consistent error envelope returned by the API."""
    error: dict[str, Any] = {"code": code, "message": message}
    if details:
        error["details"] = details
    if request_id:
        error["request_id"] = request_id
    return {"error": error}

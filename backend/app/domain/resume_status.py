from __future__ import annotations

from enum import StrEnum


class ProcessingStatus(StrEnum):
    """Lifecycle states for a resume ingestion request."""

    PENDING = "pending"
    VALIDATING = "validating"
    STORING = "storing"
    PARSING = "parsing"
    NORMALIZING = "normalizing"
    COMPLETED = "completed"
    FAILED = "failed"


class ProgressStage(StrEnum):
    """Human-readable processing stages exposed to clients."""

    QUEUED = "queued"
    VALIDATING = "validating"
    STORING = "storing"
    DETECTING_TYPE = "detecting_type"
    PARSING = "parsing"
    NORMALIZING = "normalizing"
    VALIDATING_OUTPUT = "validating_output"
    COMPLETED = "completed"
    FAILED = "failed"


class ExtractionWarning(StrEnum):
    """Non-fatal warnings attached to a completed extraction."""

    SCANNED_PDF_NO_TEXT = "scanned_pdf_no_extractable_text"
    EMPTY_DOCUMENT = "empty_document"
    EMPTY_PAGES_PRESENT = "empty_pages_present"
    DOCX_NO_PARAGRAPHS = "docx_no_paragraphs"


TERMINAL_STATUSES = frozenset({ProcessingStatus.COMPLETED, ProcessingStatus.FAILED})
ACTIVE_STATUSES = frozenset(
    {
        ProcessingStatus.PENDING,
        ProcessingStatus.VALIDATING,
        ProcessingStatus.STORING,
        ProcessingStatus.PARSING,
        ProcessingStatus.NORMALIZING,
    }
)

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.resume_status import ProcessingStatus

EXPERIENCE_LEVELS = (
    "student",
    "fresher",
    "entry-level",
    "mid-level",
    "senior-level",
    "other",
)


class JobContext(BaseModel):
    """Optional job information supplied with an ingestion request."""

    model_config = ConfigDict(extra="forbid")

    job_description: str | None = Field(default=None, max_length=50_000)
    target_role: str | None = Field(default=None, max_length=200)
    company_name: str | None = Field(default=None, max_length=200)
    experience_level: str | None = Field(default=None, max_length=50)
    additional_context: str | None = Field(default=None, max_length=5_000)

    @field_validator(
        "job_description",
        "target_role",
        "company_name",
        "experience_level",
        "additional_context",
        mode="before",
    )
    @classmethod
    def _strip_optional(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value


class FileMetadata(BaseModel):
    """Metadata describing the stored original document."""

    filename: str
    format: Literal["pdf", "docx"]
    mime_type: str
    size_bytes: int
    page_count: int | None = None
    checksum: str


class ExtractedPage(BaseModel):
    page_number: int
    text: str


class ExtractedSection(BaseModel):
    heading: str
    content: str
    page_number: int | None = None


class ExtractedTable(BaseModel):
    page_number: int | None = None
    rows: list[list[str]]


class Extraction(BaseModel):
    """Standardized parser output consumed by AI/ATS modules and the frontend.

    raw_text and pages preserve the original extracted text; sections and tables
    are deterministic structural grouping, not AI interpretation or verified facts.
    """

    raw_text: str
    pages: list[ExtractedPage] = Field(default_factory=list)
    sections: list[ExtractedSection] = Field(default_factory=list)
    tables: list[ExtractedTable] = Field(default_factory=list)


class ExtractionMetadata(BaseModel):
    warnings: list[str] = Field(default_factory=list)
    extraction_method: str | None = None
    processing_time_ms: int | None = None


class ResumeIngestionResponse(BaseModel):
    """Full ingestion response returned after synchronous processing."""

    document_id: str
    status: ProcessingStatus
    progress_stage: str
    file: FileMetadata
    extraction: Extraction
    job_context: JobContext
    metadata: ExtractionMetadata
    created_at: datetime
    updated_at: datetime
    deduplicated: bool = False
    guest_access_token: str | None = Field(
        default=None,
        description="One-time guest access token; send as X-Guest-Token for status, parsed data, preview, and delete.",
    )


class IngestionAcceptedResponse(BaseModel):
    """Response returned when an upload is accepted for processing."""

    document_id: str
    status: ProcessingStatus
    progress_stage: str
    guest_access_token: str | None = None
    detail: str | None = None


class IngestionErrorInfo(BaseModel):
    code: str
    message: str


class IngestionStatusResponse(BaseModel):
    document_id: str
    status: ProcessingStatus
    progress_stage: str
    error: IngestionErrorInfo | None = None
    created_at: datetime
    updated_at: datetime


class ResumeListItem(BaseModel):
    document_id: str
    filename: str
    format: Literal["pdf", "docx"]
    mime_type: str
    size_bytes: int
    page_count: int | None = None
    checksum: str
    status: ProcessingStatus
    progress_stage: str
    target_role: str | None = None
    company_name: str | None = None
    created_at: datetime
    updated_at: datetime


class ResumeListResponse(BaseModel):
    items: list[ResumeListItem]
    total: int


class IntegrationExtractionPayload(BaseModel):
    """Compact payload for the future AI/ATS module.

    This is the documented integration contract and intentionally omits
    parser-specific internals such as storage paths or parser library names.
    """

    document_id: str
    raw_text: str
    pages: list[ExtractedPage]
    sections: list[ExtractedSection]
    tables: list[ExtractedTable]
    job_context: JobContext
    metadata: dict[str, Any]

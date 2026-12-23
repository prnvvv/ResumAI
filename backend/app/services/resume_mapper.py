from __future__ import annotations

from typing import Any

from app.database.models import ResumeDocument
from app.domain.errors import NotReadyError
from app.domain.resume_status import ProcessingStatus
from app.normalizers.section_taxonomy import COMMON_SECTIONS
from app.schemas.resume_schema import (
    ExtractedPage,
    ExtractedSection,
    ExtractedTable,
    ExtractedUnclassifiedContent,
    Extraction,
    ExtractionMetadata,
    FileMetadata,
    JobContext,
    ResumeIngestionResponse,
)


def parsed_data_from_document(
    document: ResumeDocument,
) -> tuple[Extraction, ExtractionMetadata]:
    """Rehydrate the stored extraction JSON into validated response models."""
    data = document.parsed_data or {}
    metadata = document.extraction_metadata or {}
    sections = [ExtractedSection.model_validate(item) for item in data.get("sections", [])]
    extraction = Extraction(
        raw_text=document.extracted_text or "",
        pages=[ExtractedPage.model_validate(item) for item in data.get("pages", [])],
        sections=sections,
        tables=[ExtractedTable.model_validate(item) for item in data.get("tables", [])],
        unclassified_content=[
            ExtractedUnclassifiedContent.model_validate(item)
            for item in data.get("unclassified_content", [])
        ],
    )
    detected_sections = list(metadata.get("detected_sections", []))
    if not detected_sections and sections:
        seen: set[str] = set()
        for section in sections:
            canonical = section.canonical_name
            if canonical and canonical != "unclassified" and canonical not in seen:
                seen.add(canonical)
                detected_sections.append(canonical)
    detected_set = set(detected_sections)
    missing_common_sections = list(metadata.get("missing_common_sections", []))
    if "missing_common_sections" not in metadata:
        missing_common_sections = [
            canonical for canonical in COMMON_SECTIONS if canonical not in detected_set
        ]
    extraction_metadata = ExtractionMetadata(
        warnings=list(metadata.get("warnings", [])),
        extraction_method=metadata.get("extraction_method"),
        processing_time_ms=metadata.get("processing_time_ms"),
        detected_sections=detected_sections,
        missing_common_sections=missing_common_sections,
        candidate_headings=list(metadata.get("candidate_headings", [])),
    )
    return extraction, extraction_metadata


def build_response(
    document: ResumeDocument,
    *,
    guest_access_token: str | None = None,
    deduplicated: bool = False,
) -> ResumeIngestionResponse:
    """Map a persisted document to the standardized API response."""
    extraction, metadata = parsed_data_from_document(document)
    return ResumeIngestionResponse(
        document_id=document.id,
        status=ProcessingStatus(document.processing_status),
        progress_stage=document.progress_stage,
        file=FileMetadata(
            filename=document.filename,
            format=document.file_type,
            mime_type=document.mime_type,
            size_bytes=document.file_size,
            page_count=document.page_count,
            checksum=document.checksum,
        ),
        extraction=extraction,
        job_context=JobContext.model_validate(document.job_context or {}),
        metadata=metadata,
        created_at=document.created_at,
        updated_at=document.updated_at,
        deduplicated=deduplicated,
        guest_access_token=guest_access_token,
    )


def build_integration_payload(document: ResumeDocument) -> dict[str, Any]:
    """Return the documented AI/ATS integration payload for a completed document."""
    if document.processing_status != ProcessingStatus.COMPLETED.value:
        raise NotReadyError(details={"document_id": document.id})
    extraction, metadata = parsed_data_from_document(document)
    return {
        "document_id": document.id,
        "raw_text": extraction.raw_text,
        "pages": [page.model_dump() for page in extraction.pages],
        "sections": [section.model_dump() for section in extraction.sections],
        "unclassified_content": [
            item.model_dump() for item in extraction.unclassified_content
        ],
        "tables": [table.model_dump() for table in extraction.tables],
        "job_context": JobContext.model_validate(document.job_context or {}).model_dump(),
        "metadata": {
            "format": document.file_type,
            "page_count": document.page_count,
            "warnings": metadata.warnings,
            "detected_sections": metadata.detected_sections,
            "missing_common_sections": metadata.missing_common_sections,
        },
    }

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.auth import AuthenticatedUser
from app.core.config import Settings
from app.database.models import ResumeDocument
from app.database.repositories import ResumeRepository
from app.domain.errors import (
    DatabaseError,
    DocumentFailedError,
    NotFoundError,
    NotReadyError,
    ParserTimeoutError,
    ResumeIngestionError,
    StorageError,
)
from app.domain.resume_status import (
    ExtractionWarning,
    ProcessingStatus,
    ProgressStage,
)
from app.normalizers.resume_normalizer import normalize_document
from app.normalizers.section_taxonomy import COMMON_SECTIONS
from app.parsers import parser_factory
from app.parsers.base import DocumentParser, ParsedDocument
from app.schemas.resume_schema import (
    ExtractedPage,
    ExtractedSection,
    ExtractedTable,
    ExtractedUnclassifiedContent,
    Extraction,
    IngestionErrorInfo,
    IngestionStatusResponse,
    JobContext,
    ResumeIngestionResponse,
    ResumeListItem,
    ResumeListResponse,
)
from app.services.resume_mapper import (
    build_integration_payload,
    build_response,
)
from app.storage.local_storage import StorageBackend, build_storage_backend
from app.validators.resume_file_validator import (
    ReceivedFile,
    stream_upload_to_temp,
    validate_received_file,
)

logger = logging.getLogger(__name__)

_TEXT_TRUNCATED_WARNING = "text_truncated"


@dataclass(slots=True)
class IngestionOutcome:
    """Result of an upload request."""

    document: ResumeDocument
    guest_access_token: str | None
    deduplicated: bool


@dataclass(slots=True)
class PreviewFile:
    """Authorized file handle metadata for document preview streaming."""

    filename: str
    mime_type: str
    path: Path


def get_storage(settings: Settings) -> StorageBackend:
    """Build the configured storage backend."""
    return build_storage_backend(settings.storage_backend, Path(settings.storage_dir))


def hash_guest_token(token: str) -> str:
    """Hash a guest access token before storing it."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _now() -> datetime:
    return datetime.now(UTC)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _parse_with_timeout(
    parser: DocumentParser,
    file_path: Path,
    timeout_seconds: float,
) -> ParsedDocument:
    """Run a parser under a wall-clock timeout."""
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="resume-parser")
    future = executor.submit(parser.parse, file_path)
    try:
        return future.result(timeout=timeout_seconds)
    except FutureTimeoutError as exc:
        future.cancel()
        raise ParserTimeoutError() from exc
    finally:
        executor.shutdown(wait=False, cancel_futures=True)


def _safe_delete(storage: StorageBackend, storage_path: str) -> None:
    try:
        storage.delete(storage_path)
    except Exception:  # cleanup must never mask the primary error
        logger.warning("resume_ingestion.cleanup_failed", extra={"storage_path": storage_path})


def cleanup_expired_guests(
    session: Session,
    storage: StorageBackend,
    *,
    now: datetime | None = None,
) -> int:
    """Delete expired guest documents and their stored files."""
    cutoff = now or _now()
    repository = ResumeRepository(session)
    try:
        expired = repository.list_expired_guests(cutoff)
        removed = 0
        for document in expired:
            _safe_delete(storage, document.storage_path)
            removed += 1
        if removed:
            repository.delete(expired)
        return removed
    except SQLAlchemyError:
        repository.rollback()
        logger.exception("resume_ingestion.guest_cleanup_failed")
        return 0


def _mark_failed(
    repository: ResumeRepository,
    document: ResumeDocument,
    *,
    code: str,
    message: str,
) -> None:
    try:
        repository.rollback()
        persisted = repository.get(document.id)
        if persisted is not None:
            persisted.processing_status = ProcessingStatus.FAILED.value
            persisted.progress_stage = ProgressStage.FAILED.value
            persisted.error_code = code
            persisted.error_message = message[:500]
            persisted.updated_at = _now()
            repository.commit()
    except SQLAlchemyError:
        repository.rollback()
        logger.exception("resume_ingestion.mark_failed_error", extra={"document_id": document.id})


def _set_stage(
    repository: ResumeRepository,
    document: ResumeDocument,
    status: ProcessingStatus,
    stage: ProgressStage,
) -> None:
    document.processing_status = status.value
    document.progress_stage = stage.value
    document.updated_at = _now()
    try:
        repository.commit()
    except SQLAlchemyError as exc:
        repository.rollback()
        logger.exception("resume_ingestion.stage_update_failed", extra={"document_id": document.id})
        raise DatabaseError(
            "The document status could not be saved.",
            details={"document_id": document.id},
        ) from exc


def _find_duplicate(
    repository: ResumeRepository,
    *,
    user: AuthenticatedUser | None,
    checksum: str,
) -> ResumeDocument | None:
    if user is None:
        return None
    return repository.find_completed_by_checksum(user_id=user.id, checksum=checksum)


def ingest_upload(
    session: Session,
    *,
    upload_file: object,
    filename: str | None,
    content_type: str | None,
    job_context: JobContext,
    user: AuthenticatedUser | None,
    settings: Settings,
) -> IngestionOutcome:
    """Validate, store, parse, normalize, and persist one uploaded resume."""
    repository = ResumeRepository(session)
    storage = get_storage(settings)
    started = time.perf_counter()
    logger.info("resume_ingestion.upload_received guest=%s", user is None)
    cleanup_expired_guests(session, storage)

    with TemporaryDirectory(prefix="resumai_upload_") as temp_dir_name:
        temp_dir = Path(temp_dir_name)
        temp_path, size_bytes, checksum = stream_upload_to_temp(
            upload_file,
            temp_dir,
            max_upload_bytes=settings.max_upload_bytes,
        )
        received: ReceivedFile = validate_received_file(
            temp_path=temp_path,
            filename=filename,
            declared_mime=content_type,
            size_bytes=size_bytes,
            checksum=checksum,
            settings=settings,
        )
        logger.info(
            "resume_ingestion.validation_completed format=%s size_bytes=%s",
            received.format.upper(),
            received.size_bytes,
        )

        duplicate = _find_duplicate(repository, user=user, checksum=received.checksum)
        if duplicate is not None:
            logger.info("resume_ingestion.deduplicated document_id=%s", duplicate.id)
            return IngestionOutcome(document=duplicate, guest_access_token=None, deduplicated=True)

        document_id = str(uuid.uuid4())
        now = _now()
        guest_token = secrets.token_urlsafe(32) if user is None else None
        scope = f"users/{user.id}" if user is not None else "guests"
        random_name = f"{secrets.token_hex(16)}.{received.format}"
        storage_path = f"{scope}/{document_id}/{random_name}"
        mime_type = (
            "application/pdf"
            if received.format == "pdf"
            else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
        job_context_payload = job_context.model_dump()
        document = ResumeDocument(
            id=document_id,
            user_id=user.id if user is not None else None,
            filename=received.filename,
            file_type=received.format,
            mime_type=mime_type,
            file_size=received.size_bytes,
            page_count=None,
            storage_path=storage_path,
            checksum=received.checksum,
            processing_status=ProcessingStatus.VALIDATING.value,
            progress_stage=ProgressStage.VALIDATING.value,
            job_context=job_context_payload,
            guest_token_hash=hash_guest_token(guest_token) if guest_token else None,
            expires_at=(
                now + timedelta(hours=settings.guest_retention_hours) if guest_token else None
            ),
            created_at=now,
            updated_at=now,
        )
        logger.info(
            "resume_ingestion.document_received document_id=%s format=%s guest=%s",
            document_id,
            received.format.upper(),
            user is None,
        )
        try:
            repository.add(document)
        except SQLAlchemyError as exc:
            repository.rollback()
            logger.exception("resume_ingestion.create_failed", extra={"document_id": document_id})
            raise DatabaseError(details={"document_id": document_id}) from exc

        # Persist the original file only after the database row exists.
        _set_stage(repository, document, ProcessingStatus.STORING, ProgressStage.STORING)
        logger.info("resume_ingestion.storage_started document_id=%s", document_id)
        try:
            storage.save(storage_path, temp_path)
        except Exception as exc:
            logger.exception("resume_ingestion.storage_failed", extra={"document_id": document_id})
            error = StorageError(details={"document_id": document_id})
            _safe_delete(storage, storage_path)
            _mark_failed(repository, document, code=error.code, message=error.message)
            raise error from exc
        logger.info("resume_ingestion.storage_completed document_id=%s", document_id)

        _set_stage(repository, document, ProcessingStatus.PARSING, ProgressStage.PARSING)
        try:
            parser = parser_factory.get_parser(received.format)
            logger.info(
                "resume_ingestion.parser_selected document_id=%s parser=%s",
                document_id,
                type(parser).__name__,
            )
            logger.info(
                "resume_ingestion.parsing_started document_id=%s format=%s",
                document_id,
                received.format.upper(),
            )
            parsed = _parse_with_timeout(parser, temp_path, settings.parser_timeout_seconds)
            logger.info(
                "resume_ingestion.parsing_completed document_id=%s pages=%s blocks=%s method=%s",
                document_id,
                parsed.page_count if parsed.page_count is not None else len(parsed.pages),
                len(parsed.blocks),
                parsed.extraction_method,
            )
            _set_stage(
                repository, document, ProcessingStatus.NORMALIZING, ProgressStage.NORMALIZING
            )
            normalize_started = time.perf_counter()
            logger.info(
                "resume_ingestion.normalization_started document_id=%s pages=%s text_chars=%s",
                document_id,
                len(parsed.pages),
                sum(len(page.text) for page in parsed.pages),
            )
            normalized = normalize_document(parsed)
            warnings = list(parsed.warnings)
            raw_text = normalized.raw_text
            if len(raw_text) > settings.max_extracted_characters:
                raw_text = raw_text[: settings.max_extracted_characters]
                warnings.append(_TEXT_TRUNCATED_WARNING)
            if not raw_text.strip() and (
                ExtractionWarning.SCANNED_PDF_NO_TEXT.value not in warnings
                and ExtractionWarning.EMPTY_DOCUMENT.value not in warnings
            ):
                warnings.append(ExtractionWarning.EMPTY_DOCUMENT.value)
            if (
                document.file_type == "docx"
                and not raw_text.strip()
                and ExtractionWarning.EMPTY_DOCUMENT.value not in warnings
            ):
                warnings.append(ExtractionWarning.EMPTY_DOCUMENT.value)

            sections = [
                ExtractedSection(
                    heading=section.heading,
                    content=section.content,
                    page_number=section.page_number,
                    canonical_name=section.canonical_name,
                    entries=section.entries,
                    subsections=section.subsections,
                    raw_text=section.raw_text,
                    page_start=section.page_start,
                    page_end=section.page_end,
                    detection_method=section.detection_method,
                    confidence=section.confidence,
                )
                for section in normalized.sections
            ]
            unclassified = [
                ExtractedUnclassifiedContent.model_validate(item)
                for item in normalized.unclassified_content
            ]
            detected_sections: list[str] = []
            for section in sections:
                if (
                    section.canonical_name
                    and section.canonical_name != "unclassified"
                    and section.canonical_name not in detected_sections
                ):
                    detected_sections.append(section.canonical_name)
            missing_common_sections = [
                canonical
                for canonical in COMMON_SECTIONS
                if canonical not in detected_sections
            ]
            extraction = Extraction(
                raw_text=raw_text,
                pages=[ExtractedPage.model_validate(page) for page in normalized.pages],
                sections=sections,
                tables=[
                    ExtractedTable(page_number=table.page_number, rows=table.rows)
                    for table in normalized.tables
                ],
                unclassified_content=unclassified,
            )
            parsed_payload = {
                "pages": [page.model_dump() for page in extraction.pages],
                "sections": [section.model_dump() for section in extraction.sections],
                "tables": [table.model_dump() for table in extraction.tables],
                "unclassified_content": [
                    item.model_dump() for item in extraction.unclassified_content
                ],
            }
            processing_time_ms = max(int((time.perf_counter() - started) * 1000), 0)
            normalization_time_ms = max(
                int((time.perf_counter() - normalize_started) * 1000), 0
            )
            extraction_metadata = {
                "warnings": warnings,
                "extraction_method": parsed.extraction_method,
                "processing_time_ms": processing_time_ms,
                "detected_sections": detected_sections,
                "missing_common_sections": missing_common_sections,
                "candidate_headings": normalized.candidate_headings,
            }
            document.extracted_text = raw_text
            document.parsed_data = parsed_payload
            document.extraction_metadata = extraction_metadata
            document.page_count = parsed.page_count
            document.processing_status = ProcessingStatus.COMPLETED.value
            document.progress_stage = ProgressStage.COMPLETED.value
            document.updated_at = _now()
            try:
                repository.commit()
            except SQLAlchemyError as exc:
                repository.rollback()
                logger.exception(
                    "resume_ingestion.complete_failed", extra={"document_id": document_id}
                )
                _safe_delete(storage, storage_path)
                raise DatabaseError(details={"document_id": document_id}) from exc
            logger.info(
                "resume_ingestion.section_detection_completed document_id=%s pages=%s "
                "text_chars=%s candidate_headings=%s detected_sections=%s "
                "unclassified_blocks=%s tables=%s duration_ms=%s",
                document_id,
                len(extraction.pages),
                len(raw_text),
                len(normalized.candidate_headings),
                len(detected_sections),
                len(unclassified),
                len(normalized.tables),
                normalization_time_ms,
            )
            for section in sections:
                logger.info(
                    "resume_ingestion.section_detected document_id=%s canonical=%s "
                    "heading=%s entries=%s method=%s confidence=%.2f pages=%s-%s",
                    document_id,
                    section.canonical_name,
                    section.heading,
                    len(section.entries),
                    section.detection_method,
                    section.confidence,
                    section.page_start,
                    section.page_end,
                )
            logger.info(
                "resume_ingestion.normalization_completed document_id=%s sections=%s tables=%s "
                "unclassified=%s characters=%s warnings=%s",
                document_id,
                len(normalized.sections),
                len(normalized.tables),
                len(unclassified),
                len(raw_text),
                len(warnings),
            )
            logger.info(
                "resume_ingestion.completed document_id=%s guest=%s format=%s size_bytes=%s "
                "duration_ms=%s",
                document_id,
                user is None,
                received.format.upper(),
                received.size_bytes,
                processing_time_ms,
            )
            return IngestionOutcome(
                document=document, guest_access_token=guest_token, deduplicated=False
            )
        except ResumeIngestionError as exc:
            logger.warning(
                "resume_ingestion.processing_failed document_id=%s error_code=%s",
                document_id,
                exc.code,
            )
            _safe_delete(storage, storage_path)
            _mark_failed(repository, document, code=exc.code, message=exc.message)
            exc.details = {**(exc.details or {}), "document_id": document_id}
            raise
        except Exception as exc:
            logger.exception("resume_ingestion.unexpected_failure document_id=%s", document_id)
            _safe_delete(storage, storage_path)
            _mark_failed(
                repository,
                document,
                code="processing_error",
                message="The document could not be processed due to an unexpected error.",
            )
            raise ResumeIngestionError(
                "The document could not be processed due to an unexpected error.",
                code="processing_error",
                status_code=500,
                details={"document_id": document_id},
            ) from exc


def _authorize(
    document: ResumeDocument, user: AuthenticatedUser | None, guest_token: str | None
) -> None:
    """Enforce object-level ownership; hide existence from unauthorized callers."""
    if document.user_id is not None:
        if user is None or user.id != document.user_id:
            raise NotFoundError()
        return
    if document.expires_at is not None and _as_utc(document.expires_at) < _now():
        raise NotFoundError()
    if not guest_token or not document.guest_token_hash:
        raise NotFoundError()
    if not hmac.compare_digest(hash_guest_token(guest_token), document.guest_token_hash):
        raise NotFoundError()


def get_authorized_document(
    session: Session,
    *,
    document_id: str,
    user: AuthenticatedUser | None,
    guest_token: str | None,
) -> ResumeDocument:
    """Load a document and verify the caller may access it."""
    document = ResumeRepository(session).get(document_id)
    if document is None:
        raise NotFoundError()
    _authorize(document, user, guest_token)
    return document


def get_status(
    session: Session,
    *,
    document_id: str,
    user: AuthenticatedUser | None,
    guest_token: str | None,
) -> IngestionStatusResponse:
    """Return processing status for an authorized document."""
    document = get_authorized_document(
        session, document_id=document_id, user=user, guest_token=guest_token
    )
    error = (
        IngestionErrorInfo(
            code=document.error_code or "processing_error",
            message=document.error_message or "The document could not be processed.",
        )
        if document.error_code
        else None
    )
    return IngestionStatusResponse(
        document_id=document.id,
        status=ProcessingStatus(document.processing_status),
        progress_stage=document.progress_stage,
        error=error,
        created_at=document.created_at,
        updated_at=document.updated_at,
    )


def get_parsed_resume(
    session: Session,
    *,
    document_id: str,
    user: AuthenticatedUser | None,
    guest_token: str | None,
) -> ResumeIngestionResponse:
    """Return the standardized extraction for an authorized, completed document."""
    document = get_authorized_document(
        session, document_id=document_id, user=user, guest_token=guest_token
    )
    if document.processing_status == ProcessingStatus.FAILED.value:
        raise DocumentFailedError(
            document.error_message or "The document could not be processed.",
            code=document.error_code or "document_failed",
            details={"document_id": document.id},
        )
    if document.processing_status != ProcessingStatus.COMPLETED.value:
        raise NotReadyError(
            details={"document_id": document.id, "status": document.processing_status}
        )
    return build_response(document)


def list_resumes(
    session: Session,
    *,
    user: AuthenticatedUser,
    limit: int,
    offset: int,
) -> ResumeListResponse:
    """List previously uploaded resumes owned by the authenticated user."""
    documents, total = ResumeRepository(session).list_for_user(
        user_id=user.id, limit=limit, offset=offset
    )
    items: list[ResumeListItem] = []
    for document in documents:
        context = document.job_context or {}
        items.append(
            ResumeListItem(
                document_id=document.id,
                filename=document.filename,
                format=document.file_type,
                mime_type=document.mime_type,
                size_bytes=document.file_size,
                page_count=document.page_count,
                checksum=document.checksum,
                status=ProcessingStatus(document.processing_status),
                progress_stage=document.progress_stage,
                target_role=context.get("target_role"),
                company_name=context.get("company_name"),
                created_at=document.created_at,
                updated_at=document.updated_at,
            )
        )
    return ResumeListResponse(items=items, total=total)


def get_preview_file(
    session: Session,
    *,
    document_id: str,
    user: AuthenticatedUser | None,
    guest_token: str | None,
    settings: Settings,
) -> PreviewFile:
    """Return an authorized local path for streaming a stored document."""
    document = get_authorized_document(
        session, document_id=document_id, user=user, guest_token=guest_token
    )
    storage = get_storage(settings)
    path = storage.resolve_path(document.storage_path)
    return PreviewFile(filename=document.filename, mime_type=document.mime_type, path=path)


def delete_resume(
    session: Session,
    *,
    document_id: str,
    user: AuthenticatedUser | None,
    guest_token: str | None,
    settings: Settings,
) -> None:
    """Delete an authorized document and its stored original."""
    repository = ResumeRepository(session)
    document = get_authorized_document(
        session, document_id=document_id, user=user, guest_token=guest_token
    )
    storage = get_storage(settings)
    storage.delete(document.storage_path)
    try:
        repository.delete([document])
    except SQLAlchemyError as exc:
        repository.rollback()
        logger.exception("resume_ingestion.delete_failed", extra={"document_id": document_id})
        raise DatabaseError(details={"document_id": document_id}) from exc


def get_integration_payload(document: ResumeDocument) -> dict[str, Any]:
    """Return the documented AI/ATS integration payload for a completed document."""
    return build_integration_payload(document)

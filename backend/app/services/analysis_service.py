from __future__ import annotations

import hashlib
import json
import logging
import uuid
from typing import Any

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ai.groq_client import GroqClient
from app.core.auth import AuthenticatedUser
from app.core.config import Settings
from app.database.models.resume_analysis import ResumeAnalysis
from app.database.repositories import ResumeAnalysisRepository
from app.domain.analysis_errors import EvaluationUnavailableError
from app.domain.errors import DatabaseError, NotFoundError
from app.schemas.analysis_schema import (
    DimensionName,
    DimensionStatus,
    EvaluationContext,
    EvaluationListItem,
    EvaluationListResponse,
    EvaluationReport,
    EvaluationRequest,
    EvaluationResponse,
    report_to_dict,
)
from app.services.analysis.report_builder import build_evaluation_report
from app.services.analysis.rubric import DETERMINISTIC_VERSION, load_rubric
from app.services.resume_mapper import build_integration_payload
from app.services.resume_service import get_authorized_document

logger = logging.getLogger(__name__)


def _input_hash(
    payload: dict[str, Any],
    context: EvaluationContext,
    rubric_weights: dict[DimensionName, dict[str, float]],
    settings: Settings,
) -> str:
    """Hash every input that can affect the report, so cache hits are exact."""
    canonical = {
        "document_id": payload.get("document_id"),
        "raw_text": payload.get("raw_text"),
        "sections": payload.get("sections"),
        "pages": payload.get("pages"),
        "tables": payload.get("tables"),
        "metadata": payload.get("metadata"),
        "stored_job_context": payload.get("job_context"),
        "context": context.model_dump(mode="json"),
        "weights": {key.value: entries for key, entries in rubric_weights.items()},
        "rubric_version": settings.analysis_rubric_version,
        "prompt_version": settings.analysis_prompt_version,
        "model": settings.groq_model,
        "deterministic_version": DETERMINISTIC_VERSION,
    }
    serialized = json.dumps(canonical, sort_keys=True, ensure_ascii=True, default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _resolve_context(payload: dict[str, Any], request: EvaluationRequest) -> EvaluationContext:
    stored = payload.get("job_context") or {}
    if not isinstance(stored, dict):
        stored = {}
    use_stored = request.use_stored_job_context
    return EvaluationContext(
        job_description=request.job_description
        or (stored.get("job_description") if use_stored else None),
        target_role=request.target_role or (stored.get("target_role") if use_stored else None),
        company_name=request.company_name or (stored.get("company_name") if use_stored else None),
        experience_level=request.experience_level
        or (stored.get("experience_level") if use_stored else None),
        additional_context=request.additional_context
        or (stored.get("additional_context") if use_stored else None),
    )


def _status_for(report: EvaluationReport) -> str:
    statuses = [
        report.resume_quality.status,
        report.job_compatibility.status,
        report.ats_compatibility.status,
    ]
    if any(status == DimensionStatus.LOW_CONFIDENCE for status in statuses):
        return DimensionStatus.LOW_CONFIDENCE.value
    if all(status == DimensionStatus.NOT_EVALUATED for status in statuses):
        return DimensionStatus.NOT_EVALUATED.value
    return DimensionStatus.EVALUATED.value


def to_response(record: ResumeAnalysis, *, cached: bool = False) -> EvaluationResponse:
    return EvaluationResponse(
        analysis_id=record.id,
        cached=cached,
        report=EvaluationReport.model_validate(record.report),
    )


def evaluate_document(
    session: Session,
    *,
    document_id: str,
    user: AuthenticatedUser | None,
    guest_token: str | None,
    settings: Settings,
    request: EvaluationRequest,
    client: GroqClient | None = None,
) -> EvaluationResponse:
    """Authorize, cache-check, run, and persist one evaluation for a document."""
    document = get_authorized_document(
        session, document_id=document_id, user=user, guest_token=guest_token
    )
    payload = build_integration_payload(document)
    try:
        rubric = load_rubric(settings)
    except ValueError as exc:
        raise EvaluationUnavailableError(details={"reason": str(exc)}) from exc
    context = _resolve_context(payload, request)
    input_hash = _input_hash(payload, context, rubric.weights, settings)
    repository = ResumeAnalysisRepository(session)

    if settings.analysis_cache_enabled:
        cached_record = repository.find_cached(document_id=document_id, input_hash=input_hash)
        if cached_record is not None:
            logger.info("evaluation.cache_hit document_id=%s", document_id)
            return to_response(cached_record, cached=True)

    owns_client = client is None
    groq_client = client or GroqClient(settings)
    try:
        report = build_evaluation_report(
            payload,
            context,
            settings=settings,
            rubric=rubric,
            client=groq_client,
            use_stored_job_context=request.use_stored_job_context,
        )
    finally:
        if owns_client:
            groq_client.close()

    record = ResumeAnalysis(
        id=str(uuid.uuid4()),
        document_id=document.id,
        user_id=document.user_id,
        status=_status_for(report),
        resume_quality_score=report.resume_quality.score,
        job_compatibility_score=report.job_compatibility.score,
        ats_compatibility_score=report.ats_compatibility.score,
        report=report_to_dict(report),
        input_hash=input_hash,
        rubric_version=report.versions.rubric_version,
        prompt_version=report.versions.prompt_version,
        model=report.versions.model,
        cacheable=report.cacheable,
        created_at=report.created_at,
    )
    try:
        repository.add(record)
    except SQLAlchemyError as exc:
        repository.rollback()
        logger.exception("evaluation.persist_failed document_id=%s", document.id)
        raise DatabaseError(details={"document_id": document.id}) from exc
    return to_response(record, cached=False)


def _get_authorized_analysis(
    session: Session,
    *,
    document_id: str,
    analysis_id: str | None,
    user: AuthenticatedUser | None,
    guest_token: str | None,
) -> ResumeAnalysis:
    get_authorized_document(session, document_id=document_id, user=user, guest_token=guest_token)
    repository = ResumeAnalysisRepository(session)
    record = (
        repository.latest_for_document(document_id)
        if analysis_id is None
        else repository.get(analysis_id)
    )
    if record is None or record.document_id != document_id:
        raise NotFoundError()
    return record


def get_latest_analysis(
    session: Session,
    *,
    document_id: str,
    user: AuthenticatedUser | None,
    guest_token: str | None,
) -> EvaluationResponse:
    record = _get_authorized_analysis(
        session, document_id=document_id, analysis_id=None, user=user, guest_token=guest_token
    )
    return to_response(record, cached=False)


def get_analysis(
    session: Session,
    *,
    document_id: str,
    analysis_id: str,
    user: AuthenticatedUser | None,
    guest_token: str | None,
) -> EvaluationResponse:
    record = _get_authorized_analysis(
        session,
        document_id=document_id,
        analysis_id=analysis_id,
        user=user,
        guest_token=guest_token,
    )
    return to_response(record, cached=False)


def list_analyses(
    session: Session,
    *,
    document_id: str,
    user: AuthenticatedUser | None,
    guest_token: str | None,
    limit: int,
    offset: int,
) -> EvaluationListResponse:
    get_authorized_document(session, document_id=document_id, user=user, guest_token=guest_token)
    records, total = ResumeAnalysisRepository(session).list_for_document(
        document_id=document_id, limit=limit, offset=offset
    )
    items = [
        EvaluationListItem(
            analysis_id=record.id,
            document_id=record.document_id,
            status=record.status,
            resume_quality_score=record.resume_quality_score,
            job_compatibility_score=record.job_compatibility_score,
            ats_compatibility_score=record.ats_compatibility_score,
            rubric_version=record.rubric_version,
            prompt_version=record.prompt_version,
            model=record.model,
            created_at=record.created_at,
        )
        for record in records
    ]
    return EvaluationListResponse(items=items, total=total)

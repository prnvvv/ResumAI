from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from app.ai.groq_client import GroqClient
from app.core.config import Settings
from app.domain.analysis_errors import InsufficientInputError
from app.schemas.analysis_schema import (
    DimensionName,
    DimensionResult,
    EvaluationContext,
    EvaluationReport,
    EvaluationVersions,
    Recommendation,
)
from app.services.analysis.deterministic_evaluator import evaluate_deterministic
from app.services.analysis.evidence import EvidenceIndex
from app.services.analysis.job_compatibility import evaluate_job_compatibility
from app.services.analysis.recommendations import build_recommendations
from app.services.analysis.requirements import (
    decompose_requirements,
    extract_jd_keywords,
)
from app.services.analysis.rubric import DETERMINISTIC_VERSION, Rubric
from app.services.analysis.scoring import no_major_changes_needed
from app.services.analysis.semantic_evaluator import (
    build_requirement_matches,
    run_semantic_evaluation,
)

logger = logging.getLogger(__name__)

_DISCLAIMERS = (
    "ATS Compatibility is a text-based parseability simulation from the existing "
    "extraction; it does not reproduce any vendor ATS score or screening decision.",
    "Recommendations require your approval before being applied; your original resume "
    "and professional profile are never modified automatically.",
    "'not_detected' means no supporting evidence was found in the supplied resume text; "
    "it does not mean you lack the skill.",
    "Scores reflect the extracted text only; visual layout and design are not assessed.",
)
_NO_TEXT_WARNINGS = frozenset({"scanned_pdf_no_extractable_text", "empty_document"})


def _attach_recommendations(
    dimensions: list[DimensionResult], recommendations: list[Recommendation]
) -> list[DimensionResult]:
    buckets: dict[DimensionName, list[Recommendation]] = {
        DimensionName.RESUME_QUALITY: [],
        DimensionName.JOB_COMPATIBILITY: [],
        DimensionName.ATS_COMPATIBILITY: [],
    }
    for rec in recommendations:
        buckets[rec.dimension].append(rec)
    return [
        dimension.model_copy(update={"recommendations": buckets[dimension.dimension]})
        for dimension in dimensions
    ]


def _summary(
    dimensions: list[DimensionResult],
    *,
    recommendations: list[Recommendation],
    strong: bool,
    has_job_context: bool,
) -> str:
    if strong:
        summary = (
            "Your resume is already strong across the evaluated dimensions; "
            "no major changes are needed. Only optional refinements are listed, "
            "and none should be applied without your approval."
        )
        if not has_job_context:
            summary += " No job description was supplied, so Job Compatibility was not evaluated."
        return summary
    parts: list[str] = []
    for dimension in dimensions:
        label = dimension.dimension.value.replace("_", " ")
        if dimension.score is None:
            parts.append(f"{label}: not evaluated (insufficient input)")
        else:
            parts.append(f"{label}: {dimension.score:.1f}/100")
    summary = "Independent evaluations — " + "; ".join(parts) + "."
    if not has_job_context:
        summary += " No job description was supplied, so Job Compatibility was not evaluated."
    top = next(
        (item for item in recommendations if item.severity.value in {"high", "medium"}),
        None,
    )
    if top is not None:
        summary += f" Highest-priority focus: {top.title.lower()}."
    return summary


def build_evaluation_report(
    payload: dict[str, object],
    context: EvaluationContext,
    *,
    settings: Settings,
    rubric: Rubric,
    client: GroqClient,
    use_stored_job_context: bool = True,
) -> EvaluationReport:
    """Run the full evidence -> checks -> semantic -> reconciliation -> report pipeline."""
    raw_text = str(payload.get("raw_text") or "")
    metadata = payload.get("metadata")
    metadata_dict: dict[str, object] = metadata if isinstance(metadata, dict) else {}
    warnings_raw = metadata_dict.get("warnings")
    stored_warnings = [str(item) for item in warnings_raw] if isinstance(warnings_raw, list) else []
    if len(raw_text.strip()) < 20 and not any(
        warning in _NO_TEXT_WARNINGS for warning in stored_warnings
    ):
        raise InsufficientInputError()

    stored_context = payload.get("job_context") or {}
    if not isinstance(stored_context, dict):
        stored_context = {}
    job_description = context.job_description or (
        stored_context.get("job_description") if use_stored_job_context else None
    )
    target_role = context.target_role or (
        stored_context.get("target_role") if use_stored_job_context else None
    )
    company_name = context.company_name or (
        stored_context.get("company_name") if use_stored_job_context else None
    )
    experience_level = context.experience_level or (
        stored_context.get("experience_level") if use_stored_job_context else None
    )
    additional_context = context.additional_context or (
        stored_context.get("additional_context") if use_stored_job_context else None
    )
    resolved = EvaluationContext(
        job_description=job_description,
        target_role=target_role,
        company_name=company_name,
        experience_level=experience_level,
        additional_context=additional_context,
    )

    features, quality, ats, input_quality = evaluate_deterministic(payload, rubric)
    requirements = decompose_requirements(
        job_description,
        target_role=target_role,
        additional_context=additional_context,
    )
    jd_keywords = extract_jd_keywords(job_description or "", requirements)
    sections_raw = payload.get("sections")
    pages_raw = payload.get("pages")
    section_dicts = [
        dict(item)
        for item in (sections_raw if isinstance(sections_raw, list) else [])
        if isinstance(item, dict)
    ]
    page_dicts = [
        dict(item)
        for item in (pages_raw if isinstance(pages_raw, list) else [])
        if isinstance(item, dict)
    ]
    index = EvidenceIndex(
        raw_text=features.raw_text,
        sections=section_dicts,
        pages=page_dicts,
        job_description=job_description,
    )
    assessment = run_semantic_evaluation(
        client,
        settings=settings,
        resume_text=features.raw_text,
        job_description=job_description,
        requirements=requirements,
        target_role=target_role,
        experience_level=experience_level,
        index=index,
    )
    matches = build_requirement_matches(
        requirements,
        features=features,
        index=index,
        reconciled=assessment.reconciled,
        input_quality=input_quality,
    )
    job = evaluate_job_compatibility(
        features=features,
        requirements=requirements,
        matches=matches,
        jd_keywords=jd_keywords,
        context=resolved,
        job_description=job_description,
        rubric=rubric,
        index=index,
        input_quality=input_quality,
        semantic_valid=assessment.semantic_valid,
        warnings=features.warnings,
    )
    dimensions = [quality, job, ats]
    recommendations = build_recommendations(
        dimensions=dimensions,
        reconciled=assessment.reconciled,
        features=features,
    )
    dimensions = _attach_recommendations(dimensions, recommendations)
    strong = no_major_changes_needed(dimensions, recommendations)
    has_job_context = bool(
        job_description or target_role or company_name or additional_context or requirements
    )
    warnings = [f"Extraction warning: {item}" for item in features.warnings]
    warnings.extend(assessment.warnings)
    if len(features.raw_text) > settings.max_evaluation_input_chars:
        warnings.append(
            "Resume text exceeded the evaluation input limit; semantic analysis used a "
            "bounded excerpt."
        )

    logger.info(
        "evaluation.completed document_id=%s rq=%s jc=%s ats=%s semantic_valid=%s "
        "api_calls=%s recommendations=%s",
        payload.get("document_id"),
        quality.score,
        job.score,
        ats.score,
        assessment.semantic_valid,
        assessment.usage.api_calls,
        len(recommendations),
    )
    return EvaluationReport(
        document_id=str(payload.get("document_id") or ""),
        resume_quality=dimensions[0],
        job_compatibility=dimensions[1],
        ats_compatibility=dimensions[2],
        no_major_changes_needed=strong,
        summary=_summary(
            dimensions,
            recommendations=recommendations,
            strong=strong,
            has_job_context=has_job_context,
        ),
        disclaimers=list(_DISCLAIMERS),
        warnings=warnings,
        versions=EvaluationVersions(
            rubric_version=rubric.version,
            prompt_version=settings.analysis_prompt_version,
            model=client.model if assessment.semantic_valid else None,
            deterministic_version=DETERMINISTIC_VERSION,
        ),
        usage=assessment.usage,
        input_context=resolved,
        created_at=datetime.now(UTC),
    )


def report_criteria_dict(report: EvaluationReport) -> dict[str, Any]:
    """Return a serializable view of criterion scores for debugging/tests."""
    return {
        dimension.dimension.value: {
            item.key: {"score": item.score, "points": item.points, "applicable": item.applicable}
            for item in dimension.criteria
        }
        for dimension in (
            report.resume_quality,
            report.job_compatibility,
            report.ats_compatibility,
        )
    }

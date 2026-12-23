from __future__ import annotations

from app.domain.resume_status import ExtractionWarning
from app.schemas.analysis_schema import (
    CriterionScore,
    DimensionResult,
    DimensionStatus,
    EvaluationCoverage,
    MatchClassification,
    Recommendation,
)

_NO_TEXT_WARNINGS = frozenset(
    {
        ExtractionWarning.SCANNED_PDF_NO_TEXT.value,
        ExtractionWarning.EMPTY_DOCUMENT.value,
    }
)
_TRUNCATED_WARNING = "text_truncated"


def clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def normalize_score(value: float, maximum: float) -> float:
    """Convert a raw measured value to a bounded 0-100 criterion score."""
    if maximum <= 0:
        return 0.0
    return round(clamp(value / maximum * 100.0), 1)


def compute_criteria_scores(
    criteria: list[CriterionScore], weights: dict[str, float]
) -> tuple[list[CriterionScore], float | None]:
    """Apply documented weights to applicable criteria, renormalizing missing ones.

    Inapplicable criteria (missing input) are excluded rather than assigned zero.
    Returns updated criterion objects with weighted points and the 0-100 dimension score.
    """
    applicable = [item for item in criteria if item.applicable and item.score is not None]
    total_weight = sum(weights.get(item.key, 0.0) for item in applicable)
    updates: dict[str, float] = {}
    for item in applicable:
        weight = weights.get(item.key, 0.0)
        effective_weight = weight / total_weight if total_weight > 0 else 0.0
        updates[item.key] = round((item.score or 0.0) * effective_weight, 2)
    updated = [item.model_copy(update={"points": updates.get(item.key, 0.0)}) for item in criteria]
    if total_weight <= 0 or not applicable:
        return updated, None
    # Whole-number dimension score avoids false precision from proxy-based weights.
    return updated, float(round(sum(updates.values())))


def compute_evaluation_coverage(
    criteria: list[CriterionScore], weights: dict[str, float]
) -> EvaluationCoverage:
    """Report applicable criteria and applicable weight share (never folded into score)."""
    applicable = [item for item in criteria if item.applicable and item.score is not None]
    total_weight = sum(weights.values())
    applied_weight = sum(weights.get(item.key, 0.0) for item in applicable)
    return EvaluationCoverage(
        applicable_criteria=len(applicable),
        total_criteria=len(criteria),
        weight_percent=round(applied_weight / total_weight * 100.0, 1) if total_weight > 0 else 0.0,
    )


def input_quality_score(warnings: list[str], text_length: int) -> float:
    """Estimate reliability of the extracted input (0.1-1.0), not candidate ability."""
    score = 1.0
    if text_length < 200:
        score *= 0.4
    elif text_length < 600:
        score *= 0.7
    if _TRUNCATED_WARNING in warnings:
        score *= 0.75
    if ExtractionWarning.EMPTY_PAGES_PRESENT.value in warnings:
        score *= 0.9
    if any(warning in _NO_TEXT_WARNINGS for warning in warnings):
        score *= 0.25
    return round(clamp(score, 0.1, 1.0), 2)


def compute_dimension_confidence(
    criteria: list[CriterionScore],
    input_quality: float,
    *,
    semantic_valid: bool = True,
    warnings: list[str] | None = None,
) -> float:
    """Confidence in the dimension's evaluation findings (0.05-1.0)."""
    warning_list = warnings or []
    applicable = [item for item in criteria if item.applicable]
    support = (
        sum(1 for item in applicable if item.score is not None) / len(applicable)
        if applicable
        else 0.0
    )
    semantic_factor = 1.0 if semantic_valid else 0.7
    confidence = (0.55 * input_quality + 0.30 * support + 0.15) * semantic_factor
    if any(warning in _NO_TEXT_WARNINGS for warning in warning_list):
        confidence = min(confidence, 0.25)
    if _TRUNCATED_WARNING in warning_list:
        confidence = min(confidence, 0.75)
    return round(clamp(confidence, 0.05, 1.0), 2)


def compute_requirement_confidence(
    classification: MatchClassification,
    *,
    verified_evidence: bool,
    input_quality: float,
    independent_evidence: int = 1,
) -> float:
    """Confidence in a requirement classification (not in the candidate's skill).

    Multiple independent, non-overlapping quotes raise confidence only; they never
    increase requirement coverage credit.
    """
    if classification == MatchClassification.EXPLICIT and verified_evidence:
        base = 0.95
    elif classification == MatchClassification.STRONG_SEMANTIC and verified_evidence:
        base = 0.80
    elif (
        classification
        in (
            MatchClassification.PARTIAL_SEMANTIC,
            MatchClassification.SEMANTIC,
        )
        and verified_evidence
    ):
        base = 0.70
    elif classification == MatchClassification.NOT_DETECTED:
        base = 0.85 if input_quality >= 0.7 else 0.55
    else:
        base = 0.35
    adjustment = min(1.0, input_quality / 0.8)
    multi_evidence_bonus = min(max(independent_evidence - 1, 0), 2) * 0.03
    return round(clamp(base * adjustment + multi_evidence_bonus, 0.1, 0.98), 2)


def finalize_dimension(
    dimension: DimensionResult,
    weights: dict[str, float],
    *,
    input_quality: float,
    semantic_valid: bool = True,
    warnings: list[str] | None = None,
    notes: list[str] | None = None,
) -> DimensionResult:
    """Compute final dimension score, confidence and status from criteria."""
    criteria, score = compute_criteria_scores(dimension.criteria, weights)
    coverage = compute_evaluation_coverage(criteria, weights)
    confidence = compute_dimension_confidence(
        criteria,
        input_quality,
        semantic_valid=semantic_valid,
        warnings=warnings,
    )
    if score is None:
        status = DimensionStatus.NOT_EVALUATED
    elif confidence < 0.5 or (warnings and any(w in _NO_TEXT_WARNINGS for w in warnings)):
        status = DimensionStatus.LOW_CONFIDENCE
    else:
        status = DimensionStatus.EVALUATED
    return dimension.model_copy(
        update={
            "criteria": criteria,
            "score": score,
            "evaluation_coverage": coverage,
            "confidence": confidence,
            "status": status,
            "notes": list(notes) if notes is not None else list(dimension.notes),
        }
    )


def no_major_changes_needed(
    dimensions: list[DimensionResult], recommendations: list[Recommendation]
) -> bool:
    """True only when every evaluated dimension is strong and there are no high-severity items."""
    evaluated = [item.score for item in dimensions if item.score is not None]
    if not evaluated or any(score < 85.0 for score in evaluated):
        return False
    return not any(item.severity.value == "high" for item in recommendations)

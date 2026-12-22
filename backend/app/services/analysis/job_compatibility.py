from __future__ import annotations

from app.schemas.analysis_schema import (
    CoverageBucket,
    CriterionScore,
    DimensionName,
    DimensionResult,
    DimensionStatus,
    EvaluationContext,
    EvidenceRef,
    EvidenceTier,
    MatchClassification,
    RequirementCoverageBreakdown,
    RequirementMatch,
    RequirementType,
)
from app.services.analysis.deterministic_evaluator import ResumeFeatures
from app.services.analysis.evidence import EvidenceIndex, keyword_hits, normalize_whitespace
from app.services.analysis.evidence_tiers import tier_credit
from app.services.analysis.requirements import (
    Requirement,
    detect_seniority,
    estimate_resume_years,
)
from app.services.analysis.rubric import Rubric
from app.services.analysis.scoring import clamp, finalize_dimension
from app.services.analysis.semantic_evaluator import requirement_weight

_CLASSIFICATION_VALUE = {
    MatchClassification.EXPLICIT: 1.0,
    MatchClassification.STRONG_SEMANTIC: 0.85,
    MatchClassification.PARTIAL_SEMANTIC: 0.60,
    MatchClassification.SEMANTIC: 0.60,  # Legacy v1 classification.
    MatchClassification.NOT_DETECTED: 0.0,
}
# Low-confidence semantic classifications must not receive full semantic credit.
_LOW_CONFIDENCE_CAP = 0.60
_VERY_LOW_CONFIDENCE_CAP = 0.30
_LEVEL_YEARS = {
    "student": 0.0,
    "fresher": 0.0,
    "intern": 0.0,
    "entry-level": 1.0,
    "junior": 1.5,
    "mid-level": 3.5,
    "senior": 6.0,
    "lead": 8.0,
    "staff": 10.0,
    "principal": 12.0,
}
_LEVEL_RANK = {key: index for index, key in enumerate(_LEVEL_YEARS)}


def _criterion(
    rubric: Rubric,
    key: str,
    *,
    score: float | None,
    applicable: bool,
    measurement: str,
    explanation: str,
    evidence: list[EvidenceRef] | None = None,
) -> CriterionScore:
    definition = rubric.definitions[DimensionName.JOB_COMPATIBILITY][key]
    return CriterionScore(
        key=key,
        label=definition.label,
        rule_id=definition.rule_id,
        weight=rubric.weights[DimensionName.JOB_COMPATIBILITY][key],
        score=None if score is None else float(round(clamp(score))),
        points=0.0,
        applicable=applicable,
        measurement=measurement,
        explanation=explanation,
        evidence=evidence or [],
    )


def _effective_credit(match: RequirementMatch) -> float:
    """Classification credit with a deterministic cap for low-confidence semantic matches."""
    credit = _CLASSIFICATION_VALUE[match.classification]
    if match.classification in (
        MatchClassification.STRONG_SEMANTIC,
        MatchClassification.PARTIAL_SEMANTIC,
        MatchClassification.SEMANTIC,
    ):
        if match.confidence < 0.6:
            credit = min(credit, _LOW_CONFIDENCE_CAP)
        if match.confidence < 0.45:
            credit = min(credit, _VERY_LOW_CONFIDENCE_CAP)
    return credit


def _classify_counts(matches: list[RequirementMatch]) -> dict[str, int]:
    return {
        "explicit": sum(
            1 for item in matches if item.classification == MatchClassification.EXPLICIT
        ),
        "strong_semantic": sum(
            1 for item in matches if item.classification == MatchClassification.STRONG_SEMANTIC
        ),
        "partial_semantic": sum(
            1
            for item in matches
            if item.classification
            in (MatchClassification.PARTIAL_SEMANTIC, MatchClassification.SEMANTIC)
        ),
        "not_detected": sum(
            1 for item in matches if item.classification == MatchClassification.NOT_DETECTED
        ),
    }


def _bucket(matches: list[RequirementMatch]) -> CoverageBucket:
    counts = _classify_counts(matches)
    return CoverageBucket(
        total=len(matches),
        **counts,
        coverage_percent=(
            round(sum(_effective_credit(item) for item in matches) / len(matches) * 100.0, 1)
            if matches
            else None
        ),
    )


def requirement_coverage_breakdown(matches: list[RequirementMatch]) -> RequirementCoverageBreakdown:
    """Report required and preferred coverage separately alongside the combined score."""
    return RequirementCoverageBreakdown(
        required=_bucket(
            [item for item in matches if item.requirement_type == RequirementType.REQUIRED]
        ),
        preferred=_bucket(
            [item for item in matches if item.requirement_type == RequirementType.PREFERRED]
        ),
    )


def _score_requirement_coverage(matches: list[RequirementMatch], rubric: Rubric) -> CriterionScore:
    if not matches:
        return _criterion(
            rubric,
            "requirement_coverage",
            score=None,
            applicable=False,
            measurement="no JD requirements decomposed",
            explanation="Requirement coverage is inapplicable without a job description.",
        )
    weights = [requirement_weight(item.requirement_type) for item in matches]
    achieved = sum(
        weight * _effective_credit(item) for item, weight in zip(matches, weights, strict=True)
    )
    total = sum(weights)
    score = normalize_value(achieved / total) if total > 0 else 0.0
    counts = _classify_counts(matches)
    return _criterion(
        rubric,
        "requirement_coverage",
        score=score,
        applicable=True,
        measurement=(
            f"{counts['explicit']} explicit, {counts['strong_semantic']} strong semantic, "
            f"{counts['partial_semantic']} partial semantic, {counts['not_detected']} not detected "
            f"across {len(matches)} requirements"
        ),
        explanation=(
            "Required requirements weigh 2x preferred. Credits: explicit 1.0, strong_semantic "
            "0.85, partial_semantic 0.60, not_detected 0. Low-confidence semantic matches are "
            "capped deterministically. 'Not detected' means no evidence in the document, not "
            "that the candidate lacks the skill."
        ),
    )


def _score_evidence_strength(matches: list[RequirementMatch], rubric: Rubric) -> CriterionScore:
    matched = [item for item in matches if item.classification != MatchClassification.NOT_DETECTED]
    if not matched:
        return _criterion(
            rubric,
            "evidence_strength",
            score=None,
            applicable=False,
            measurement="no matched requirements",
            explanation="Evidence strength is inapplicable when no requirements were matched.",
        )
    weights = [requirement_weight(item.requirement_type) for item in matched]
    credits = [tier_credit(item.evidence_tier) for item in matched]
    weighted = sum(weight * credit for weight, credit in zip(weights, credits, strict=True))
    total = sum(weights)
    score = weighted / total * 100.0 if total > 0 else 0.0
    tiers = {
        tier: sum(1 for item in matched if item.evidence_tier == tier)
        for tier in (
            EvidenceTier.DEMONSTRATED,
            EvidenceTier.SPECIFIC_LIMITED,
            EvidenceTier.MENTION_ONLY,
        )
    }
    evidence: list[EvidenceRef] = []
    for match in sorted(matched, key=lambda item: -tier_credit(item.evidence_tier)):
        if match.evidence:
            evidence.append(match.evidence[0])
            if len(evidence) >= 3:
                break
    return _criterion(
        rubric,
        "evidence_strength",
        score=score,
        applicable=True,
        measurement=(
            f"{tiers[EvidenceTier.DEMONSTRATED]} demonstrated, "
            f"{tiers[EvidenceTier.SPECIFIC_LIMITED]} specific limited, "
            f"{tiers[EvidenceTier.MENTION_ONLY]} mention-only matched requirements"
        ),
        explanation=(
            "Content-based evidence tiers from verified quotes, independent of section label: "
            "demonstrated 1.0, specific limited 0.7, mention-only 0.3, none 0. Multiple "
            "independent quotes raise confidence only; no arbitrary hard cap."
        ),
        evidence=evidence,
    )


def _score_keyword_alignment(
    jd_keywords: list[str],
    matches: list[RequirementMatch],
    features: ResumeFeatures,
    rubric: Rubric,
    index: EvidenceIndex,
) -> CriterionScore:
    consumed = " ".join(
        item.text.lower()
        for item in matches
        if item.classification != MatchClassification.NOT_DETECTED
    )
    residual = [term for term in jd_keywords if normalize_whitespace(term).lower() not in consumed]
    if not residual:
        return _criterion(
            rubric,
            "keyword_alignment",
            score=None,
            applicable=False,
            measurement="no residual JD keywords outside matched requirements",
            explanation=(
                "Residual keyword alignment is inapplicable because all tracked JD terms "
                "are already evaluated under requirement coverage (no double-counting)."
            ),
        )
    hits = keyword_hits(residual, features.raw_text)
    score = len(hits) / len(residual) * 100.0
    evidence: list[EvidenceRef] = []
    for hit in hits[:3]:
        needle = normalize_whitespace(hit).lower()
        for line in features.lines:
            if needle in normalize_whitespace(line).lower():
                ref = index.find(line[:240])
                if ref is not None and index.claim_quote(ref.quote):
                    evidence.append(ref)
                    break
    return _criterion(
        rubric,
        "keyword_alignment",
        score=score,
        applicable=True,
        measurement=f"{len(hits)}/{len(residual)} residual JD keywords found verbatim",
        explanation=(
            "Exact/normalized coverage of JD terms not already consumed by "
            "requirement-coverage matches, preventing evidence double-counting."
        ),
        evidence=evidence,
    )


def _score_seniority_alignment(
    context: EvaluationContext,
    job_description: str | None,
    features: ResumeFeatures,
    rubric: Rubric,
) -> CriterionScore:
    jd_source = job_description or context.target_role or ""
    jd_signal = detect_seniority(jd_source, source="job_description")
    resume_signal = detect_seniority(features.raw_text[:4000], source="resume")
    resume_years = estimate_resume_years(features.date_ranges)
    target_level = (context.experience_level or jd_signal.level or "").lower().strip()
    expected_years = jd_signal.min_years
    if target_level in _LEVEL_YEARS and expected_years is None:
        expected_years = _LEVEL_YEARS[target_level]

    if expected_years is None and not target_level:
        return _criterion(
            rubric,
            "seniority_alignment",
            score=None,
            applicable=False,
            measurement="no stated target seniority or experience level",
            explanation="Seniority alignment is inapplicable without a target level.",
        )
    if resume_years is None and not resume_signal.level:
        return _criterion(
            rubric,
            "seniority_alignment",
            score=50.0,
            applicable=True,
            measurement="target stated; no explicit resume seniority or date ranges detected",
            explanation=(
                "Neutral score (50) because the extraction lacks explicit seniority cues; "
                "missing data is not treated as a deficiency."
            ),
        )

    scores: list[float] = []
    if expected_years is not None and resume_years is not None:
        gap = abs(resume_years - expected_years)
        year_score = clamp(100.0 - gap * 12.0, 25.0, 100.0)
        if resume_years + 2.0 < expected_years:
            year_score = min(year_score, 55.0)
        scores.append(year_score)
    if target_level in _LEVEL_RANK and resume_signal.level in _LEVEL_RANK:
        level_gap = abs(_LEVEL_RANK[target_level] - _LEVEL_RANK[resume_signal.level])
        scores.append(clamp(100.0 - level_gap * 15.0, 25.0, 100.0))
    score = min(scores) if scores else 50.0
    return _criterion(
        rubric,
        "seniority_alignment",
        score=score,
        applicable=True,
        measurement=(
            f"target: {target_level or 'unspecified'} / "
            f"{expected_years if expected_years is not None else 'unspecified'} yrs; "
            f"resume date span: {resume_years if resume_years is not None else 'unspecified'} yrs, "
            f"seniority cue: {resume_signal.level or 'none'}"
        ),
        explanation=(
            "Conservative comparison of explicit seniority wording and date-range spans; "
            "role titles alone are not treated as proven years of experience."
        ),
    )


def normalize_value(ratio: float) -> float:
    return round(clamp(ratio * 100.0), 1)


def evaluate_job_compatibility(
    *,
    features: ResumeFeatures,
    requirements: list[Requirement],
    matches: list[RequirementMatch],
    jd_keywords: list[str],
    context: EvaluationContext,
    job_description: str | None,
    rubric: Rubric,
    index: EvidenceIndex,
    input_quality: float,
    semantic_valid: bool,
    warnings: list[str],
) -> DimensionResult:
    """Score Job Compatibility from reconciled matches and deterministic residual signals."""
    criteria = [
        _score_requirement_coverage(matches, rubric),
        _score_evidence_strength(matches, rubric),
        _score_keyword_alignment(jd_keywords, matches, features, rubric, index),
        _score_seniority_alignment(context, job_description, features, rubric),
    ]
    strengths = [
        f"{match.requirement_id}: {match.text[:140]}"
        for match in matches
        if match.classification
        in (MatchClassification.EXPLICIT, MatchClassification.STRONG_SEMANTIC)
        and match.evidence_tier in (EvidenceTier.DEMONSTRATED, EvidenceTier.SPECIFIC_LIMITED)
    ][:5]
    notes = [
        "'not_detected' means no evidence was found in the supplied resume text; "
        "it does not mean the candidate lacks the skill.",
        "Job Compatibility is not evaluated without a job description or explicit "
        "requirements; a target role alone has no verifiable requirements, and missing "
        "inputs are excluded from scoring rather than scored zero.",
    ]
    if not semantic_valid:
        notes.append(
            "Semantic classification was unavailable; matches rely on deterministic "
            "exact evidence checks and confidence is reduced."
        )
    return finalize_dimension(
        DimensionResult(
            dimension=DimensionName.JOB_COMPATIBILITY,
            status=DimensionStatus.NOT_EVALUATED,
            confidence=0.0,
            criteria=criteria,
            requirements=matches,
            requirement_coverage_breakdown=requirement_coverage_breakdown(matches),
            strengths=strengths,
        ),
        rubric.weights[DimensionName.JOB_COMPATIBILITY],
        input_quality=input_quality,
        semantic_valid=semantic_valid,
        warnings=warnings,
        notes=notes,
    )

from __future__ import annotations

from app.schemas.analysis_schema import (
    CriterionScore,
    DimensionName,
    DimensionResult,
    DimensionStatus,
    EvaluationContext,
    EvidenceRef,
    MatchClassification,
    RequirementMatch,
)
from app.services.analysis.deterministic_evaluator import ResumeFeatures
from app.services.analysis.evidence import EvidenceIndex, keyword_hits, normalize_whitespace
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
    MatchClassification.SEMANTIC: 0.55,
    MatchClassification.NOT_DETECTED: 0.0,
}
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
        score=None if score is None else round(clamp(score), 1),
        points=0.0,
        applicable=applicable,
        measurement=measurement,
        explanation=explanation,
        evidence=evidence or [],
    )


def _demonstrated_in_work(match: RequirementMatch, features: ResumeFeatures) -> bool:
    work_text = normalize_whitespace(features.evidence_content).lower()
    for ref in match.evidence:
        quote = normalize_whitespace(ref.quote).lower()
        if quote in work_text:
            return True
    return any(normalize_whitespace(hit).lower() in work_text for hit in match.keyword_hits)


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
        weight * _CLASSIFICATION_VALUE[item.classification]
        for item, weight in zip(matches, weights, strict=True)
    )
    total = sum(weights)
    score = normalize_value(achieved / total) if total > 0 else 0.0
    explicit = sum(1 for item in matches if item.classification == MatchClassification.EXPLICIT)
    semantic = sum(1 for item in matches if item.classification == MatchClassification.SEMANTIC)
    not_detected = sum(
        1 for item in matches if item.classification == MatchClassification.NOT_DETECTED
    )
    return _criterion(
        rubric,
        "requirement_coverage",
        score=score,
        applicable=True,
        measurement=(
            f"{explicit} explicit, {semantic} semantic, {not_detected} not detected "
            f"across {len(matches)} requirements"
        ),
        explanation=(
            "Required requirements weigh 2x preferred. Explicit matches count fully, "
            "semantic matches count 0.55, and not-detected counts zero. 'Not detected' "
            "means no evidence in the document, not that the candidate lacks the skill."
        ),
    )


def _score_evidence_strength(
    matches: list[RequirementMatch], features: ResumeFeatures, rubric: Rubric
) -> CriterionScore:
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
    demonstrated = [_demonstrated_in_work(item, features) for item in matched]
    weighted = sum(
        weight * (1.0 if shown else 0.3)
        for weight, shown in zip(weights, demonstrated, strict=True)
    )
    total = sum(weights)
    score = weighted / total * 100.0 if total > 0 else 0.0
    mention_only_ratio = sum(1 for shown in demonstrated if not shown) / len(demonstrated)
    if mention_only_ratio > 0.5:
        score = min(score, 60.0)
    evidence: list[EvidenceRef] = []
    for match, shown in zip(matched, demonstrated, strict=True):
        if shown and match.evidence:
            evidence.append(match.evidence[0])
            if len(evidence) >= 3:
                break
    return _criterion(
        rubric,
        "evidence_strength",
        score=score,
        applicable=True,
        measurement=(
            f"{sum(demonstrated)}/{len(matched)} matched requirements demonstrated in "
            "experience/projects/research"
        ),
        explanation=(
            "Evidence found only in Skills/Header is mention-only (0.3 credit); "
            "when most matches are mention-only, this criterion is capped at 60."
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
        _score_evidence_strength(matches, features, rubric),
        _score_keyword_alignment(jd_keywords, matches, features, rubric, index),
        _score_seniority_alignment(context, job_description, features, rubric),
    ]
    strengths = [
        f"{match.requirement_id}: {match.text[:140]}"
        for match in matches
        if match.classification == MatchClassification.EXPLICIT
        and _demonstrated_in_work(match, features)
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
            strengths=strengths,
        ),
        rubric.weights[DimensionName.JOB_COMPATIBILITY],
        input_quality=input_quality,
        semantic_valid=semantic_valid,
        warnings=warnings,
        notes=notes,
    )

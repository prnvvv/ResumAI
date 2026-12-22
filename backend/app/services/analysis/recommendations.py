from __future__ import annotations

from app.domain.resume_status import ExtractionWarning
from app.schemas.analysis_schema import (
    DimensionName,
    DimensionResult,
    EvidenceRef,
    GapType,
    Recommendation,
    RecommendationSeverity,
    RequirementMatch,
    RequirementType,
)
from app.services.analysis.deterministic_evaluator import ResumeFeatures
from app.services.analysis.semantic_evaluator import ReconciledSemantic

_NO_TEXT_WARNINGS = frozenset(
    {
        ExtractionWarning.SCANNED_PDF_NO_TEXT.value,
        ExtractionWarning.EMPTY_DOCUMENT.value,
    }
)
_CRITERION_THRESHOLD = 75.0
_MAX_RECOMMENDATIONS = 8


def _make(
    *,
    rec_id: str,
    dimension: DimensionName,
    severity: RecommendationSeverity,
    category: str,
    title: str,
    detail: str,
    rationale: str,
    evidence: list[EvidenceRef] | None = None,
) -> Recommendation:
    return Recommendation(
        id=rec_id,
        dimension=dimension,
        severity=severity,
        category=category,
        title=title,
        detail=detail,
        rationale=rationale,
        evidence=evidence or [],
        requires_user_confirmation=True,
    )


def _severity_for(score: float | None) -> RecommendationSeverity:
    if score is None:
        return RecommendationSeverity.LOW
    if score < 45.0:
        return RecommendationSeverity.HIGH
    if score < 65.0:
        return RecommendationSeverity.MEDIUM
    return RecommendationSeverity.LOW


def _deterministic_criterion_recommendations(
    dimension: DimensionResult,
    *,
    features: ResumeFeatures,
) -> list[Recommendation]:
    results: list[Recommendation] = []
    for criterion in dimension.criteria:
        if (
            not criterion.applicable
            or criterion.score is None
            or criterion.score >= _CRITERION_THRESHOLD
        ):
            continue
        rec_id = f"REC-{dimension.dimension.value}-{criterion.key}"
        severity = _severity_for(criterion.score)
        dimension_name = dimension.dimension
        rationale = f"{criterion.label} scored {criterion.score}/100 ({criterion.measurement})."

        if criterion.key == "impact":
            results.append(
                _make(
                    rec_id=rec_id,
                    dimension=dimension_name,
                    severity=severity,
                    category="impact",
                    title="Add measurable outcomes to existing experience bullets",
                    detail=(
                        "For work you actually performed, include verifiable metrics or scope "
                        "in the relevant existing bullet. Do not add numbers you cannot support."
                    ),
                    rationale=rationale,
                    evidence=criterion.evidence,
                )
            )
        elif criterion.key == "completeness":
            results.append(
                _make(
                    rec_id=rec_id,
                    dimension=dimension_name,
                    severity=severity,
                    category="completeness",
                    title="Review core resume sections",
                    detail=(
                        "Ensure contact details, Experience, Education and Skills appear as "
                        "non-empty, text-readable sections; keep existing information intact."
                    ),
                    rationale=rationale,
                    evidence=criterion.evidence,
                )
            )
        elif criterion.key == "clarity":
            # 70 is the rubric baseline when no long lines are present; do not suggest
            # shortening lines that are already within the readability bounds.
            if features.long_line_ratio <= 0 and features.avg_line_length <= 110.0:
                continue
            results.append(
                _make(
                    rec_id=rec_id,
                    dimension=dimension_name,
                    severity=severity,
                    category="clarity",
                    title="Shorten long lines and bullets",
                    detail=(
                        "Split long run-on lines into concise bullets while preserving the "
                        "original meaning and facts."
                    ),
                    rationale=rationale,
                    evidence=criterion.evidence,
                )
            )
        elif criterion.key == "coherence":
            results.append(
                _make(
                    rec_id=rec_id,
                    dimension=dimension_name,
                    severity=severity,
                    category="coherence",
                    title="Review section order and consistency",
                    detail=(
                        "Use a consistent, conventional section order and remove duplicated "
                        "headings if present."
                    ),
                    rationale=rationale,
                    evidence=criterion.evidence,
                )
            )
        elif criterion.key == "presentation":
            markers = features.bullet_markers
            dominant_ratio = (
                max(markers.count(marker) for marker in set(markers)) / len(markers)
                if markers
                else 1.0
            )
            # Only advise on bullet consistency when it is actually inconsistent. Low
            # presentation scores from few recognized sections are already covered by the
            # completeness/section-recognition recommendations.
            if dominant_ratio >= 0.9:
                continue
            results.append(
                _make(
                    rec_id=rec_id,
                    dimension=dimension_name,
                    severity=severity,
                    category="presentation",
                    title="Use consistent bullet markers",
                    detail=(
                        "Choose one bullet style across experience and project sections in "
                        "the text layer of the document."
                    ),
                    rationale=rationale,
                    evidence=criterion.evidence,
                )
            )
        elif criterion.key == "extractability":
            no_text = any(w in _NO_TEXT_WARNINGS for w in features.warnings)
            results.append(
                _make(
                    rec_id=rec_id,
                    dimension=dimension_name,
                    severity=RecommendationSeverity.HIGH if no_text else severity,
                    category="extractability",
                    title=(
                        "Provide a text-selectable resume copy"
                        if no_text
                        else "Improve text extractability"
                    ),
                    detail=(
                        "Upload a text-based PDF or DOCX so the content can be read reliably; "
                        "this is a text parseability simulation, not a vendor ATS guarantee."
                        if no_text
                        else "Ensure the document has a clean selectable text layer and is not truncated."
                    ),
                    rationale=rationale,
                    evidence=criterion.evidence,
                )
            )
        elif criterion.key == "section_recognition":
            results.append(
                _make(
                    rec_id=rec_id,
                    dimension=dimension_name,
                    severity=severity,
                    category="section_recognition",
                    title="Use standard section headings",
                    detail=(
                        "Label core sections with conventional headings such as Experience, "
                        "Education and Skills so automated parsers can recognize them."
                    ),
                    rationale=rationale,
                    evidence=criterion.evidence,
                )
            )
        elif criterion.key == "machine_readable_structure":
            results.append(
                _make(
                    rec_id=rec_id,
                    dimension=dimension_name,
                    severity=severity,
                    category="machine_readable_structure",
                    title="Make dates, bullets and contact cues text-readable",
                    detail=(
                        "Include parseable date ranges, standard bullet characters and "
                        "plain-text contact details in the document text layer."
                    ),
                    rationale=rationale,
                    evidence=criterion.evidence,
                )
            )
        elif criterion.key == "text_hygiene":
            results.append(
                _make(
                    rec_id=rec_id,
                    dimension=dimension_name,
                    severity=severity,
                    category="text_hygiene",
                    title="Clean up text artifacts and repetition",
                    detail=(
                        "Re-save the document to remove garbled characters, truncation or "
                        "repeated blocks without changing your actual content."
                    ),
                    rationale=rationale,
                    evidence=criterion.evidence,
                )
            )
        elif criterion.key == "evidence_strength":
            results.append(
                _make(
                    rec_id=rec_id,
                    dimension=dimension_name,
                    severity=severity,
                    category="evidence_strength",
                    title="Demonstrate matched skills in work examples",
                    detail=(
                        "Where you have real hands-on experience, describe it in an existing "
                        "Experience or Project bullet rather than only listing the term under Skills."
                    ),
                    rationale=rationale,
                    evidence=criterion.evidence,
                )
            )
        elif criterion.key == "keyword_alignment":
            results.append(
                _make(
                    rec_id=rec_id,
                    dimension=dimension_name,
                    severity=RecommendationSeverity.LOW,
                    category="keyword_alignment",
                    title="Mirror accurate JD terminology where applicable",
                    detail=(
                        "Where the job's wording accurately describes your existing work, "
                        "use that wording; do not insert terms that do not reflect your experience."
                    ),
                    rationale=rationale,
                    evidence=criterion.evidence,
                )
            )
    return results


def _requirement_recommendations(matches: list[RequirementMatch]) -> list[Recommendation]:
    priority = {
        GapType.MISSING_EVIDENCE: 0,
        GapType.MISSING_KEYWORD: 1,
        GapType.GENUINE_GAP: 2,
        GapType.NONE: 3,
    }
    candidates = sorted(
        [item for item in matches if item.gap_type != GapType.NONE],
        key=lambda item: (
            priority[item.gap_type],
            0 if item.requirement_type == RequirementType.REQUIRED else 1,
            item.requirement_id,
        ),
    )[:4]
    results: list[Recommendation] = []
    for match in candidates:
        keywords = ", ".join(match.keyword_hits[:3]) or match.text[:80]
        if match.gap_type == GapType.MISSING_EVIDENCE:
            severity = RecommendationSeverity.MEDIUM
            title = f"Show demonstrated work for {keywords}"
            detail = (
                "If you have hands-on experience relevant to this requirement, describe the "
                "actual work in an existing Experience or Project bullet. Leave it unchanged "
                "if you do not."
            )
        elif match.gap_type == GapType.MISSING_KEYWORD:
            severity = RecommendationSeverity.MEDIUM
            title = f"Use accurate terminology for {keywords}"
            detail = (
                "If your existing work already covers this area, mirror the job's exact "
                "wording where truthful; otherwise no change is needed."
            )
        else:
            severity = RecommendationSeverity.OPTIONAL
            title = f"Assess relevance of '{match.text[:70]}'"
            detail = (
                "No related evidence was found in the resume. Consider whether this "
                "requirement applies to your target role; do not add unverified skills."
            )
        results.append(
            _make(
                rec_id=f"REC-REQ-{match.requirement_id}",
                dimension=DimensionName.JOB_COMPATIBILITY,
                severity=severity,
                category=match.gap_type.value,
                title=title,
                detail=detail,
                rationale=(
                    f"{match.requirement_id} ({match.requirement_type.value}), "
                    f"classification={match.classification.value}, "
                    f"gap={match.gap_type.value}: {match.rationale}"
                ),
                evidence=match.evidence,
            )
        )
    return results


def build_recommendations(
    *,
    dimensions: list[DimensionResult],
    reconciled: ReconciledSemantic,
    features: ResumeFeatures,
) -> list[Recommendation]:
    """Assemble evidence-backed, approval-required recommendations without duplicates."""
    no_text = any(w in _NO_TEXT_WARNINGS for w in features.warnings)
    if no_text and features.text_length < 50:
        # With no extracted text, only document-format advice is defensible.
        only = [
            rec
            for dimension in dimensions
            for rec in _deterministic_criterion_recommendations(dimension, features=features)
            if rec.category == "extractability"
        ]
        return only[:1]

    collected: list[Recommendation] = []
    for dimension in dimensions:
        collected.extend(_deterministic_criterion_recommendations(dimension, features=features))
    job_dimension = next(
        (item for item in dimensions if item.dimension == DimensionName.JOB_COMPATIBILITY),
        None,
    )
    if job_dimension is not None:
        collected.extend(_requirement_recommendations(job_dimension.requirements))

    seen_keys: set[tuple[str, str]] = set()
    for rec in collected:
        seen_keys.add((rec.dimension.value, rec.category))
    for index, llm_rec in enumerate(reconciled.recommendations, start=1):
        key = (llm_rec.dimension.value, llm_rec.category.lower())
        if key in seen_keys:
            continue
        seen_keys.add(key)
        collected.append(
            _make(
                rec_id=f"REC-AI-{index:02d}",
                dimension=llm_rec.dimension,
                severity=llm_rec.severity,
                category=llm_rec.category[:50],
                title=llm_rec.title[:160],
                detail=llm_rec.detail[:600],
                rationale=llm_rec.rationale[:400],
                evidence=[EvidenceRef(quote=q) for q in llm_rec.evidence_quotes],
            )
        )
    severity_rank = {
        RecommendationSeverity.HIGH: 0,
        RecommendationSeverity.MEDIUM: 1,
        RecommendationSeverity.LOW: 2,
        RecommendationSeverity.OPTIONAL: 3,
    }
    collected.sort(key=lambda item: (severity_rank[item.severity], item.id))
    return collected[:_MAX_RECOMMENDATIONS]

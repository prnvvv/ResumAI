from __future__ import annotations

import logging
from dataclasses import dataclass, field

from app.ai.groq_client import GroqClient
from app.ai.prompts import build_evaluation_prompt
from app.core.config import Settings
from app.domain.analysis_errors import AppError
from app.schemas.analysis_schema import (
    EvidenceRef,
    EvidenceTier,
    GapType,
    LlmEvaluationOutput,
    LlmFinding,
    LlmRecommendation,
    LlmRequirement,
    MatchClassification,
    RequirementMatch,
    RequirementType,
    UsageInfo,
)
from app.services.analysis.deterministic_evaluator import ResumeFeatures
from app.services.analysis.evidence import EvidenceIndex, keyword_hits, normalize_whitespace
from app.services.analysis.evidence_tiers import resolve_evidence_tier
from app.services.analysis.requirements import Requirement
from app.services.analysis.scoring import compute_requirement_confidence

logger = logging.getLogger(__name__)

_RECONCILED_RULE = "JC-REQ-RECON-1"
_DETERMINISTIC_RULE = "JC-REQ-DET-1"
_MAX_FINDINGS = 8
_MAX_RECOMMENDATIONS = 8


@dataclass(slots=True)
class ReconciledSemantic:
    """Verified semantic output; unsupported model claims are dropped or downgraded."""

    requirements: dict[str, LlmRequirement] = field(default_factory=dict)
    findings: list[LlmFinding] = field(default_factory=list)
    recommendations: list[LlmRecommendation] = field(default_factory=list)
    strengths: list[str] = field(default_factory=list)
    summary: str = ""


@dataclass(slots=True)
class SemanticAssessment:
    reconciled: ReconciledSemantic = field(default_factory=ReconciledSemantic)
    usage: UsageInfo = field(default_factory=UsageInfo)
    semantic_valid: bool = False
    warnings: list[str] = field(default_factory=list)


def run_semantic_evaluation(
    client: GroqClient,
    *,
    settings: Settings,
    resume_text: str,
    job_description: str | None,
    requirements: list[Requirement],
    target_role: str | None,
    experience_level: str | None,
    index: EvidenceIndex,
) -> SemanticAssessment:
    """Make at most one Groq call for classifications/evidence, then verify everything."""
    if not client.available:
        return SemanticAssessment(
            semantic_valid=False,
            warnings=[
                "Groq API key is not configured; semantic classification was skipped and "
                "deterministic evidence checks were used instead."
            ],
        )
    if not requirements and not job_description and not target_role:
        return SemanticAssessment(semantic_valid=True)

    system_prompt, user_prompt = build_evaluation_prompt(
        version=settings.analysis_prompt_version,
        resume_text=resume_text,
        job_description=job_description,
        requirements=[item.text for item in requirements],
        target_role=target_role,
        experience_level=experience_level,
        max_chars=settings.max_evaluation_input_chars,
    )
    try:
        output, usage = client.complete_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_model=LlmEvaluationOutput,
        )
    except AppError as exc:
        logger.warning("evaluation.semantic_failed code=%s", exc.code)
        return SemanticAssessment(
            semantic_valid=False,
            usage=UsageInfo(api_calls=0, model=client.model),
            warnings=[
                "The AI semantic classification service was unavailable; deterministic "
                "checks were used instead and confidence was reduced."
            ],
        )
    return SemanticAssessment(
        reconciled=reconcile_semantic_output(output, requirements, index),
        usage=usage,
        semantic_valid=True,
    )


_MAX_EVIDENCE_PER_REQUIREMENT = 3


def _independent_quotes(
    candidates: list[str], index: EvidenceIndex, *, claim: bool = False
) -> list[EvidenceRef]:
    """Keep distinct, non-overlapping verified quotes (canonical claim deduplication)."""
    refs: list[EvidenceRef] = []
    seen: list[str] = []
    for candidate in candidates:
        ref = index.find(candidate[:240])
        if ref is None:
            continue
        if claim and not index.claim_quote(ref.quote):
            continue
        key = normalize_whitespace(ref.quote).lower()
        if any(key in prev or prev in key for prev in seen):
            continue
        seen.append(key)
        refs.append(ref)
        if len(refs) >= _MAX_EVIDENCE_PER_REQUIREMENT:
            break
    return refs


def _requirement_quotes(
    hits: list[str], features: ResumeFeatures, index: EvidenceIndex
) -> list[EvidenceRef]:
    """Find independent verified resume lines, preferring work content over skills/header."""
    needles = [normalize_whitespace(needle).lower() for needle in hits]
    candidates: list[str] = []
    for source_text in (features.evidence_content, features.raw_text):
        candidates.extend(
            line[:240]
            for line in source_text.splitlines()
            if any(term in normalize_whitespace(line).lower() for term in needles)
        )
    return _independent_quotes(candidates, index, claim=True)


def reconcile_semantic_output(
    output: LlmEvaluationOutput,
    requirements: list[Requirement],
    index: EvidenceIndex,
) -> ReconciledSemantic:
    """Verify all LLM evidence quotes against the source and downgrade unsupported claims."""
    by_id: dict[str, LlmRequirement] = {}
    for item in output.requirements:
        verified_quotes = index.verify(
            item.evidence_quotes, max_items=_MAX_EVIDENCE_PER_REQUIREMENT
        )
        classification = item.classification
        if classification == MatchClassification.SEMANTIC:
            classification = MatchClassification.PARTIAL_SEMANTIC
        if (
            classification
            in (MatchClassification.STRONG_SEMANTIC, MatchClassification.PARTIAL_SEMANTIC)
            and not verified_quotes
        ):
            classification = MatchClassification.NOT_DETECTED
        by_id[item.requirement_id] = item.model_copy(
            update={
                "classification": classification,
                "evidence_quotes": [ref.quote for ref in verified_quotes],
                "evidence_tier": item.evidence_tier if verified_quotes else EvidenceTier.NONE,
            }
        )
    findings: list[LlmFinding] = []
    for finding in output.findings[:_MAX_FINDINGS]:
        if not finding.evidence_quote.strip() or not finding.note.strip():
            continue
        if index.find(finding.evidence_quote) is not None:
            findings.append(finding)

    recommendations: list[LlmRecommendation] = []
    for rec in output.recommendations[:_MAX_RECOMMENDATIONS]:
        if not rec.title.strip() or not rec.detail.strip() or not rec.rationale.strip():
            continue
        verified = index.verify(rec.evidence_quotes, max_items=2)
        if verified or not rec.evidence_quotes:
            recommendations.append(
                rec.model_copy(update={"evidence_quotes": [ref.quote for ref in verified]})
            )
    return ReconciledSemantic(
        requirements=by_id,
        findings=findings,
        recommendations=recommendations,
        strengths=[item.strip() for item in output.strengths[:6] if item.strip()],
        summary=output.summary.strip()[:800],
    )


def _gap_type(
    classification: MatchClassification,
    *,
    hits: list[str],
    demonstrated: bool,
    requirement_keywords: list[str],
) -> GapType:
    if classification != MatchClassification.NOT_DETECTED:
        return (
            GapType.NONE if demonstrated or not requirement_keywords else GapType.MISSING_EVIDENCE
        )
    if requirement_keywords and hits:
        return GapType.MISSING_EVIDENCE
    if requirement_keywords:
        return GapType.MISSING_KEYWORD
    return GapType.GENUINE_GAP


def build_requirement_matches(
    requirements: list[Requirement],
    *,
    features: ResumeFeatures,
    index: EvidenceIndex,
    reconciled: ReconciledSemantic,
    input_quality: float,
) -> list[RequirementMatch]:
    """Reconcile deterministic keyword evidence with verified semantic classifications."""
    matches: list[RequirementMatch] = []

    for requirement in requirements:
        hits = keyword_hits(requirement.keywords, features.raw_text)
        llm = reconciled.requirements.get(requirement.requirement_id)
        # Quotes were already verified and claimed during reconciliation; re-anchor only.
        verified_llm: list[EvidenceRef] = []
        if llm:
            verified_llm = _independent_quotes(llm.evidence_quotes, index)
        direct_quotes = _requirement_quotes(hits, features, index) if hits else []
        evidence = _independent_quotes([ref.quote for ref in verified_llm + direct_quotes], index)

        semantic_classification = (
            llm.classification
            if llm
            and llm.classification
            in (
                MatchClassification.STRONG_SEMANTIC,
                MatchClassification.PARTIAL_SEMANTIC,
            )
            and evidence
            else None
        )
        if hits:
            classification = MatchClassification.EXPLICIT
        elif semantic_classification is not None:
            classification = semantic_classification
        else:
            classification = MatchClassification.NOT_DETECTED

        tier = resolve_evidence_tier(
            [ref.quote for ref in evidence],
            llm_tier=llm.evidence_tier if llm else None,
        )
        demonstrated = tier in (EvidenceTier.DEMONSTRATED, EvidenceTier.SPECIFIC_LIMITED)
        if classification != MatchClassification.NOT_DETECTED and tier == EvidenceTier.MENTION_ONLY:
            gap_type = GapType.MISSING_EVIDENCE
        else:
            gap_type = _gap_type(
                classification,
                hits=hits,
                demonstrated=demonstrated,
                requirement_keywords=requirement.keywords,
            )

        if llm and llm.rationale:
            rationale = llm.rationale.strip()[:400]
        elif classification == MatchClassification.EXPLICIT:
            rationale = f"Exact term(s) found in the resume: {', '.join(hits[:4])}." + (
                " Evidence is mention-only without a description of applied work."
                if tier == EvidenceTier.MENTION_ONLY
                else ""
            )
        elif llm and llm.classification == MatchClassification.NOT_DETECTED:
            rationale = "No supporting evidence found in the resume text for this requirement."
        else:
            rationale = "No exact keyword or verified semantic evidence found in the resume text."

        rule_id = _RECONCILED_RULE if semantic_classification is not None else _DETERMINISTIC_RULE
        matches.append(
            RequirementMatch(
                requirement_id=requirement.requirement_id,
                text=requirement.text,
                requirement_type=requirement.requirement_type,
                classification=classification,
                gap_type=gap_type,
                evidence_tier=tier,
                confidence=compute_requirement_confidence(
                    classification,
                    verified_evidence=bool(evidence),
                    input_quality=input_quality,
                    independent_evidence=len(evidence),
                ),
                keyword_hits=hits,
                evidence=evidence,
                rationale=rationale,
                rule_id=rule_id,
            )
        )
    return matches


def requirement_weight(requirement_type: RequirementType) -> float:
    return 2.0 if requirement_type == RequirementType.REQUIRED else 1.0

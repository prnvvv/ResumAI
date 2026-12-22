from __future__ import annotations

import logging
from dataclasses import dataclass, field

from app.ai.groq_client import GroqClient
from app.ai.prompts import build_evaluation_prompt
from app.core.config import Settings
from app.domain.analysis_errors import AppError
from app.schemas.analysis_schema import (
    EvidenceRef,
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


def _requirement_quote(
    hits: list[str], features: ResumeFeatures, index: EvidenceIndex
) -> EvidenceRef | None:
    """Find a verified resume line, preferring experience/project evidence over skills."""
    for source_text in (features.evidence_content, features.raw_text):
        for needle in hits:
            term = normalize_whitespace(needle).lower()
            for line in source_text.splitlines():
                if term in normalize_whitespace(line).lower():
                    ref = index.find(line[:240])
                    if ref is not None and index.claim_quote(ref.quote):
                        return ref
    return None


def reconcile_semantic_output(
    output: LlmEvaluationOutput,
    requirements: list[Requirement],
    index: EvidenceIndex,
) -> ReconciledSemantic:
    """Verify all LLM evidence quotes against the source and downgrade unsupported claims."""
    by_id: dict[str, LlmRequirement] = {}
    for item in output.requirements:
        verified_quotes = index.verify(item.evidence_quotes, max_items=3)
        by_id[item.requirement_id] = item.model_copy(
            update={"evidence_quotes": [ref.quote for ref in verified_quotes]}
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
    resume_features = features
    evidence_text = resume_features.evidence_content.lower()
    skills_header_text = (
        resume_features.skills_content + "\n" + resume_features.header_content
    ).lower()
    matches: list[RequirementMatch] = []

    for requirement in requirements:
        hits = keyword_hits(requirement.keywords, resume_features.raw_text)
        llm = reconciled.requirements.get(requirement.requirement_id)
        # Quotes were already verified and claimed during reconciliation; re-anchor only.
        verified_llm: list[EvidenceRef] = []
        if llm:
            for quote in llm.evidence_quotes[:2]:
                ref = index.find(quote)
                if ref is not None:
                    verified_llm.append(ref)
        direct_quote = (
            _requirement_quote(hits, resume_features, index) if hits and not verified_llm else None
        )
        evidence = verified_llm or ([direct_quote] if direct_quote else [])

        if hits:
            classification = MatchClassification.EXPLICIT
        elif llm and llm.classification == MatchClassification.SEMANTIC and verified_llm:
            classification = MatchClassification.SEMANTIC
        else:
            classification = MatchClassification.NOT_DETECTED

        demonstrated = any(
            normalize_whitespace(ref.quote).lower() in evidence_text for ref in evidence
        ) or any(normalize_whitespace(hit).lower() in evidence_text for hit in hits)
        mention_only = bool(
            hits
            and not demonstrated
            and any(normalize_whitespace(hit).lower() in skills_header_text for hit in hits)
        )
        if classification != MatchClassification.NOT_DETECTED and mention_only:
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
                " Evidence appears only in skills/header, not in described work."
                if mention_only
                else ""
            )
        elif llm and llm.classification == MatchClassification.NOT_DETECTED:
            rationale = "No supporting evidence found in the resume text for this requirement."
        else:
            rationale = "No exact keyword or verified semantic evidence found in the resume text."

        rule_id = (
            _RECONCILED_RULE
            if llm and classification == MatchClassification.SEMANTIC
            else _DETERMINISTIC_RULE
        )
        matches.append(
            RequirementMatch(
                requirement_id=requirement.requirement_id,
                text=requirement.text,
                requirement_type=requirement.requirement_type,
                classification=classification,
                gap_type=gap_type,
                confidence=compute_requirement_confidence(
                    classification,
                    verified_evidence=bool(evidence),
                    input_quality=input_quality,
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

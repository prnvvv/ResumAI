from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DimensionName(StrEnum):
    RESUME_QUALITY = "resume_quality"
    JOB_COMPATIBILITY = "job_compatibility"
    ATS_COMPATIBILITY = "ats_compatibility"


class DimensionStatus(StrEnum):
    EVALUATED = "evaluated"
    NOT_EVALUATED = "not_evaluated"
    LOW_CONFIDENCE = "low_confidence"


class MatchClassification(StrEnum):
    EXPLICIT = "explicit"
    STRONG_SEMANTIC = "strong_semantic"
    PARTIAL_SEMANTIC = "partial_semantic"
    SEMANTIC = "semantic"  # Legacy v1 value; normalized to partial_semantic.
    NOT_DETECTED = "not_detected"


class GapType(StrEnum):
    NONE = "none"
    MISSING_KEYWORD = "missing_keyword"
    MISSING_EVIDENCE = "missing_evidence"
    GENUINE_GAP = "genuine_gap"


class RequirementType(StrEnum):
    REQUIRED = "required"
    PREFERRED = "preferred"


class EvidenceTier(StrEnum):
    """Content-based evidence strength, independent of the section label."""

    DEMONSTRATED = "demonstrated"
    SPECIFIC_LIMITED = "specific_limited"
    MENTION_ONLY = "mention_only"
    NONE = "none"


class RecommendationSeverity(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    OPTIONAL = "optional"


class EvaluationRequest(BaseModel):
    """Optional evaluation context; overrides stored upload context when supplied."""

    model_config = ConfigDict(extra="forbid")

    job_description: str | None = Field(default=None, max_length=50_000)
    target_role: str | None = Field(default=None, max_length=200)
    company_name: str | None = Field(default=None, max_length=200)
    experience_level: str | None = Field(default=None, max_length=50)
    additional_context: str | None = Field(default=None, max_length=5_000)
    use_stored_job_context: bool = True

    @field_validator(
        "job_description",
        "target_role",
        "company_name",
        "experience_level",
        "additional_context",
        mode="before",
    )
    @classmethod
    def _strip_optional(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value


class EvaluationContext(BaseModel):
    """Resolved context used for one evaluation (request merged with stored upload context)."""

    job_description: str | None = None
    target_role: str | None = None
    company_name: str | None = None
    experience_level: str | None = None
    additional_context: str | None = None


class EvidenceRef(BaseModel):
    """Verifiable anchor pointing back to the source text."""

    quote: str
    section: str | None = None
    page_number: int | None = None
    source: Literal["resume", "job_description"] = "resume"


class CriterionScore(BaseModel):
    """One documented rubric criterion and its deterministic score contribution."""

    key: str
    label: str
    rule_id: str
    weight: float = Field(ge=0.0, le=100.0)
    score: float | None = Field(default=None, ge=0.0, le=100.0)
    points: float = Field(default=0.0, ge=0.0)
    applicable: bool = True
    measurement: str
    explanation: str
    evidence: list[EvidenceRef] = Field(default_factory=list)


class RequirementMatch(BaseModel):
    """Classification of one JD requirement against resume evidence."""

    requirement_id: str
    text: str
    requirement_type: RequirementType
    classification: MatchClassification
    gap_type: GapType = GapType.NONE
    evidence_tier: EvidenceTier = EvidenceTier.NONE
    confidence: float = Field(ge=0.0, le=1.0)
    keyword_hits: list[str] = Field(default_factory=list)
    evidence: list[EvidenceRef] = Field(default_factory=list)
    rationale: str
    rule_id: str


class Recommendation(BaseModel):
    """Evidence-backed, approval-required suggestion; never an invented claim."""

    id: str
    dimension: DimensionName
    severity: RecommendationSeverity
    category: str
    title: str
    detail: str
    rationale: str
    evidence: list[EvidenceRef] = Field(default_factory=list)
    requires_user_confirmation: bool = True


class EvaluationCoverage(BaseModel):
    """Applicable criteria and weight share supporting a dimension score.

    Kept separate from the score and confidence: renormalization does not penalize
    missing inputs, but the amount of evidence actually evaluated must be visible.
    """

    applicable_criteria: int = 0
    total_criteria: int = 0
    weight_percent: float = Field(default=0.0, ge=0.0, le=100.0)


class CoverageBucket(BaseModel):
    """Classification counts and coverage for one requirement importance tier."""

    total: int = 0
    explicit: int = 0
    strong_semantic: int = 0
    partial_semantic: int = 0
    not_detected: int = 0
    coverage_percent: float | None = Field(default=None, ge=0.0, le=100.0)


class RequirementCoverageBreakdown(BaseModel):
    """Separate required and preferred coverage so preferred items cannot dominate unnoticed."""

    required: CoverageBucket = Field(default_factory=CoverageBucket)
    preferred: CoverageBucket = Field(default_factory=CoverageBucket)


class DimensionResult(BaseModel):
    """One independent evaluation dimension; score is None when not evaluated."""

    dimension: DimensionName
    status: DimensionStatus
    score: float | None = Field(default=None, ge=0.0, le=100.0)
    confidence: float = Field(ge=0.0, le=1.0)
    evaluation_coverage: EvaluationCoverage = Field(default_factory=EvaluationCoverage)
    requirement_coverage_breakdown: RequirementCoverageBreakdown | None = None
    criteria: list[CriterionScore] = Field(default_factory=list)
    requirements: list[RequirementMatch] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    recommendations: list[Recommendation] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class EvaluationVersions(BaseModel):
    rubric_version: str
    prompt_version: str
    model: str | None = None
    deterministic_version: str = "2.1.0"


class UsageInfo(BaseModel):
    api_calls: int = 0
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    model: str | None = None
    latency_ms: int | None = None


class EvaluationReport(BaseModel):
    """Structured evaluation report. Three dimensions stay separate; no overall score."""

    document_id: str
    resume_quality: DimensionResult
    job_compatibility: DimensionResult
    ats_compatibility: DimensionResult
    no_major_changes_needed: bool
    summary: str
    disclaimers: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    cacheable: bool = True
    versions: EvaluationVersions
    usage: UsageInfo = Field(default_factory=UsageInfo)
    input_context: EvaluationContext = Field(default_factory=EvaluationContext)
    created_at: datetime


class EvaluationResponse(BaseModel):
    analysis_id: str
    cached: bool = False
    report: EvaluationReport


class EvaluationListItem(BaseModel):
    analysis_id: str
    document_id: str
    status: str
    resume_quality_score: float | None = None
    job_compatibility_score: float | None = None
    ats_compatibility_score: float | None = None
    rubric_version: str
    prompt_version: str
    model: str | None = None
    created_at: datetime


class EvaluationListResponse(BaseModel):
    items: list[EvaluationListItem]
    total: int


# --- Strict Groq output models: classifications and evidence only, never scores ---


class LlmRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    requirement_id: str
    classification: MatchClassification
    evidence_quotes: list[str] = Field(default_factory=list)
    evidence_tier: EvidenceTier | None = None
    rationale: str = ""


class LlmFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dimension: DimensionName
    category: str
    evidence_quote: str
    note: str
    severity: RecommendationSeverity = RecommendationSeverity.LOW


class LlmRecommendation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dimension: DimensionName
    category: str
    severity: RecommendationSeverity
    title: str
    detail: str
    rationale: str
    evidence_quotes: list[str] = Field(default_factory=list)


class LlmEvaluationOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    requirements: list[LlmRequirement] = Field(default_factory=list)
    findings: list[LlmFinding] = Field(default_factory=list)
    recommendations: list[LlmRecommendation] = Field(default_factory=list)
    summary: str = ""
    strengths: list[str] = Field(default_factory=list)


def report_to_dict(report: EvaluationReport) -> dict[str, Any]:
    """Serialize a report for persistence (JSON-compatible)."""
    return report.model_dump(mode="json")

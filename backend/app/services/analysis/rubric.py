from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from app.core.config import Settings
from app.schemas.analysis_schema import DimensionName

DETERMINISTIC_VERSION = "1.0.2"

# Single source of truth for default rubric weights (sum to 100 per dimension).
# Override via EVALUATION_WEIGHTS_JSON; scoring renormalizes applicable criteria.
DEFAULT_WEIGHTS: dict[DimensionName, dict[str, float]] = {
    DimensionName.RESUME_QUALITY: {
        "impact": 30.0,
        "completeness": 25.0,
        "clarity": 20.0,
        "coherence": 15.0,
        "presentation": 10.0,
    },
    DimensionName.ATS_COMPATIBILITY: {
        "extractability": 35.0,
        "section_recognition": 25.0,
        "machine_readable_structure": 20.0,
        "text_hygiene": 20.0,
    },
    DimensionName.JOB_COMPATIBILITY: {
        "requirement_coverage": 50.0,
        "evidence_strength": 25.0,
        "keyword_alignment": 15.0,
        "seniority_alignment": 10.0,
    },
}


@dataclass(frozen=True, slots=True)
class CriterionDefinition:
    key: str
    label: str
    rule_id: str
    description: str
    semantic_dependency: bool = False


CRITERIA_DEFINITIONS: dict[DimensionName, dict[str, CriterionDefinition]] = {
    DimensionName.RESUME_QUALITY: {
        "impact": CriterionDefinition(
            key="impact",
            label="Impact",
            rule_id="RQ-IMPACT-1",
            description=(
                "Quantified outcomes and action-oriented phrasing in experience/project bullets. "
                "Counts distinct bullets once; quantified bullets and non-quantified action bullets "
                "are disjoint signals (no evidence double-counting). Verified semantic findings may "
                "apply documented capped adjustments."
            ),
            semantic_dependency=True,
        ),
        "completeness": CriterionDefinition(
            key="completeness",
            label="Completeness",
            rule_id="RQ-COMPLETE-1",
            description=(
                "Presence and non-emptiness of core resume sections (Header/contact, Experience, "
                "Education, Skills), with Projects/Certifications treated as optional role context."
            ),
        ),
        "clarity": CriterionDefinition(
            key="clarity",
            label="Clarity",
            rule_id="RQ-CLARITY-1",
            description=(
                "Readability proxies from extracted text: average line/bullet length, absence of "
                "excessive jargon or run-on blocks, and verified semantic clarity findings."
            ),
            semantic_dependency=True,
        ),
        "coherence": CriterionDefinition(
            key="coherence",
            label="Coherence",
            rule_id="RQ-COHERENCE-1",
            description=(
                "Standard section ordering, consistent terminology, and absence of verified "
                "contradictions or unexplained gaps detected in extracted section content."
            ),
            semantic_dependency=True,
        ),
        "presentation": CriterionDefinition(
            key="presentation",
            label="Presentation",
            rule_id="RQ-PRESENT-1",
            description=(
                "Consistency of bullet markers, heading grouping, and table formatting observable "
                "in the normalized extraction. Does not assess visual layout (not available)."
            ),
        ),
    },
    DimensionName.ATS_COMPATIBILITY: {
        "extractability": CriterionDefinition(
            key="extractability",
            label="Extractability",
            rule_id="ATS-EXTRACT-1",
            description=(
                "Text-based parseability simulation: extraction warnings (scanned/empty/truncated), "
                "extractable text volume, and successful extraction method. Scanned or empty "
                "documents are hard-capped; this is not a vendor ATS score."
            ),
        ),
        "section_recognition": CriterionDefinition(
            key="section_recognition",
            label="Section recognition",
            rule_id="ATS-SECTION-1",
            description=(
                "Recognition of standard, non-empty section headings by the deterministic normalizer."
            ),
        ),
        "machine_readable_structure": CriterionDefinition(
            key="machine_readable_structure",
            label="Machine-readable structure",
            rule_id="ATS-STRUCT-1",
            description=(
                "Presence of parseable bullets, date ranges, contact cues, and simple table shapes. "
                "Uses bullet/date signals disjoint from quality impact scoring."
            ),
        ),
        "text_hygiene": CriterionDefinition(
            key="text_hygiene",
            label="Text hygiene",
            rule_id="ATS-HYGIENE-1",
            description=(
                "Absence of truncation, control/encoding artifacts, excessive repetition, and "
                "unusual document length for a single resume."
            ),
        ),
    },
    DimensionName.JOB_COMPATIBILITY: {
        "requirement_coverage": CriterionDefinition(
            key="requirement_coverage",
            label="Requirement coverage",
            rule_id="JC-COVERAGE-1",
            description=(
                "Weighted coverage of decomposed JD requirements (required > preferred). "
                "Explicit matches count fully, semantic matches count partially, and not-detected "
                "counts zero. Inapplicable when no job description is supplied (missing data is "
                "excluded from weights, not scored zero)."
            ),
            semantic_dependency=True,
        ),
        "evidence_strength": CriterionDefinition(
            key="evidence_strength",
            label="Evidence strength",
            rule_id="JC-EVIDENCE-1",
            description=(
                "Whether matched requirements are demonstrated in Experience/Projects/Internships "
                "content rather than merely listed under Skills/Header. Mention-only evidence is "
                "capped so listing a skill does not equal demonstrating it."
            ),
            semantic_dependency=True,
        ),
        "keyword_alignment": CriterionDefinition(
            key="keyword_alignment",
            label="Keyword alignment",
            rule_id="JC-KEYWORD-1",
            description=(
                "Exact/normalized coverage of JD terms not already consumed by requirement "
                "coverage (residual keyword set), preventing evidence double-counting."
            ),
        ),
        "seniority_alignment": CriterionDefinition(
            key="seniority_alignment",
            label="Seniority alignment",
            rule_id="JC-SENIORITY-1",
            description=(
                "Alignment between stated target experience level/seniority and years/role-level "
                "cues in the resume. Inapplicable when neither is supplied."
            ),
        ),
    },
}


@dataclass(frozen=True, slots=True)
class Rubric:
    version: str
    weights: dict[DimensionName, dict[str, float]]
    definitions: dict[DimensionName, dict[str, CriterionDefinition]] = field(
        default_factory=lambda: CRITERIA_DEFINITIONS
    )

    def criteria(self, dimension: DimensionName) -> list[CriterionDefinition]:
        definitions = self.definitions[dimension]
        return [definitions[key] for key in self.weights[dimension]]


def load_rubric(settings: Settings) -> Rubric:
    """Load default weights with optional JSON overrides from settings."""
    weights: dict[DimensionName, dict[str, float]] = {
        dimension: dict(entries) for dimension, entries in DEFAULT_WEIGHTS.items()
    }
    raw = settings.evaluation_weights_json
    if raw and raw.strip():
        try:
            overrides: dict[str, Any] = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError("EVALUATION_WEIGHTS_JSON must be valid JSON.") from exc
        if not isinstance(overrides, dict):
            raise ValueError("EVALUATION_WEIGHTS_JSON must be a JSON object.")
        for dimension_name, dimension_overrides in overrides.items():
            try:
                dimension = DimensionName(dimension_name)
            except ValueError as exc:
                raise ValueError(f"Unknown evaluation dimension: {dimension_name}") from exc
            if not isinstance(dimension_overrides, dict):
                raise ValueError(f"Weights for {dimension_name} must be a JSON object.")
            for key, value in dimension_overrides.items():
                if key not in weights[dimension]:
                    raise ValueError(f"Unknown criterion '{key}' for {dimension_name}.")
                if not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0:
                    raise ValueError(
                        f"Weight for {dimension_name}.{key} must be a non-negative number."
                    )
                weights[dimension][key] = float(value)
    for dimension, entries in weights.items():
        if sum(entries.values()) <= 0:
            raise ValueError(f"Weights for {dimension.value} must sum to a positive value.")
    return Rubric(version=settings.analysis_rubric_version, weights=weights)

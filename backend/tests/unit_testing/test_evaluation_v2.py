from __future__ import annotations

import pytest

from app.core.config import Settings
from app.schemas.analysis_schema import (
    DimensionName,
    DimensionStatus,
    EvaluationContext,
    EvidenceTier,
    LlmEvaluationOutput,
    LlmRequirement,
    MatchClassification,
    RequirementMatch,
    RequirementType,
)
from app.services.analysis.evidence_tiers import infer_evidence_tier, resolve_evidence_tier
from app.services.analysis.job_compatibility import _effective_credit, _score_requirement_coverage
from app.services.analysis.report_builder import build_evaluation_report, report_criteria_dict
from app.services.analysis.rubric import load_rubric
from tests.unit_testing.test_evaluation_semantic import FakeGroqClient

_JD = "Required: Python."


def _report(raw_text: str, *, sections: list[dict[str, object]] | None = None, jd: str = _JD):
    settings = Settings(_env_file=None, groq_api_key="test-key")
    rubric = load_rubric(settings)
    payload = {
        "document_id": "22222222-2222-2222-2222-222222222222",
        "raw_text": raw_text,
        "pages": [{"page_number": 1, "text": raw_text}],
        "sections": sections
        if sections is not None
        else [{"heading": "Header", "content": raw_text, "page_number": 1}],
        "tables": [],
        "job_context": {"job_description": jd},
        "metadata": {
            "format": "pdf",
            "page_count": 1,
            "warnings": [],
            "extraction_method": "pymupdf",
        },
    }
    return build_evaluation_report(
        payload,
        EvaluationContext(job_description=jd),
        settings=settings,
        rubric=rubric,
        client=FakeGroqClient(LlmEvaluationOutput()),
    )


def _sections(*args: tuple[str, str]) -> list[dict[str, object]]:
    return [{"heading": name, "content": content, "page_number": 1} for name, content in args]


def test_python_in_experience_not_in_skills_gets_full_credit_and_demonstrated_tier() -> None:
    experience = (
        "Engineer, Acme (2020 - 2023)\n"
        "- Developed 12+ Python automation scripts for data extraction and reporting, "
        "integrating 5 APIs and cutting manual work by 40%."
    )
    raw = (
        "JANE DOE\njane@example.com\nEXPERIENCE\n"
        + experience
        + "\nEDUCATION\nB.S. Computer Science, State University\nSKILLS\nSQL, Docker\n"
    )
    sections = _sections(
        ("Header", "JANE DOE\njane@example.com"),
        ("Experience", experience),
        ("Education", "B.S. Computer Science, State University"),
        ("Skills", "SQL, Docker"),
    )
    report = _report(raw, sections=sections)
    match = report.job_compatibility.requirements[0]
    assert match.classification == MatchClassification.EXPLICIT
    assert match.gap_type.value == "none"
    assert match.evidence_tier == EvidenceTier.DEMONSTRATED
    assert "Developed 12+ Python automation scripts" in match.evidence[0].quote
    criteria = report_criteria_dict(report)["job_compatibility"]
    assert criteria["requirement_coverage"]["score"] == 100.0
    assert criteria["evidence_strength"]["score"] == 100.0


def test_python_in_skills_only_gets_coverage_but_mention_only_tier() -> None:
    raw = (
        "JANE DOE\njane@example.com\n"
        "SKILLS\nPython, SQL, Docker\n"
        "EDUCATION\nB.S. Computer Science, State University\n"
    )
    sections = _sections(
        ("Header", "JANE DOE\njane@example.com"),
        ("Skills", "Python, SQL, Docker"),
        ("Education", "B.S. Computer Science, State University"),
    )
    report = _report(raw, sections=sections)
    match = report.job_compatibility.requirements[0]
    assert match.classification == MatchClassification.EXPLICIT
    assert match.gap_type.value == "missing_evidence"
    assert match.evidence_tier == EvidenceTier.MENTION_ONLY
    criteria = report_criteria_dict(report)["job_compatibility"]
    assert criteria["requirement_coverage"]["score"] == 100.0
    assert criteria["evidence_strength"]["score"] == 30.0


def test_python_in_both_experience_and_skills_does_not_double_count_coverage() -> None:
    experience = (
        "Engineer, Acme (2020 - 2023)\n"
        "- Developed 12+ Python automation scripts for data extraction and reporting, "
        "integrating 5 APIs and cutting manual work by 40%."
    )
    raw = (
        "JANE DOE\njane@example.com\nEXPERIENCE\n" + experience + "\nSKILLS\nPython, SQL, Docker\n"
    )
    sections = _sections(
        ("Header", "JANE DOE\njane@example.com"),
        ("Experience", experience),
        ("Skills", "Python, SQL, Docker"),
    )
    report = _report(raw, sections=sections)
    match = report.job_compatibility.requirements[0]
    assert match.classification == MatchClassification.EXPLICIT
    assert match.evidence_tier == EvidenceTier.DEMONSTRATED
    assert len(match.evidence) == 2  # independent quotes kept, no duplicate claim
    criteria = report_criteria_dict(report)["job_compatibility"]
    assert criteria["requirement_coverage"]["score"] == 100.0
    assert criteria["evidence_strength"]["score"] == 100.0

    # A second independent quote raises confidence only; coverage/evidence stay identical.
    # Keep extraction length comparable so input_quality does not differ between fixtures.
    education = "B.S. Computer Science, State University, 2016 - 2020"
    single = _report(
        "JANE DOE\njane@example.com\nEXPERIENCE\n" + experience + "\nEDUCATION\n" + education,
        sections=_sections(
            ("Header", "JANE DOE\njane@example.com"),
            ("Experience", experience),
            ("Education", education),
        ),
    )
    single_match = single.job_compatibility.requirements[0]
    assert match.confidence == pytest.approx(single_match.confidence + 0.03)
    assert report_criteria_dict(single)["job_compatibility"] == criteria


def test_collapsed_single_section_extraction_keeps_demonstrated_tier_and_notes_limit() -> None:
    raw = (
        "JANE DOE\njane@example.com\nEXPERIENCE\nEngineer, Acme (2020 - 2023)\n"
        "- Developed 12+ Python automation scripts for data extraction and reporting, "
        "integrating 5 APIs and cutting manual work by 40%.\n"
        "SKILLS\nPython, SQL, Docker\n"
    )
    report = _report(raw, sections=[{"heading": "Header", "content": raw, "page_number": 1}])
    match = report.job_compatibility.requirements[0]
    assert match.evidence_tier == EvidenceTier.DEMONSTRATED
    assert report_criteria_dict(report)["job_compatibility"]["evidence_strength"]["score"] == 100.0
    assert any(
        "Upstream extraction recognized fewer than two" in n for n in report.ats_compatibility.notes
    )
    assert report.ats_compatibility.criteria[0].label == "Extractability"
    structural = next(
        c for c in report.ats_compatibility.criteria if c.key == "machine_readable_structure"
    )
    assert structural.label == "Structural signal recognition"
    clarity = next(c for c in report.resume_quality.criteria if c.key == "clarity")
    assert clarity.score == 100.0
    presentation = next(c for c in report.resume_quality.criteria if c.key == "presentation")
    assert presentation.score == 85.0  # neutral section signal, no heading false penalty


def test_strong_and_partial_semantic_credits_and_low_confidence_cap() -> None:
    assert (
        _effective_credit(
            RequirementMatch(
                requirement_id="R1",
                text="distributed systems",
                requirement_type=RequirementType.REQUIRED,
                classification=MatchClassification.STRONG_SEMANTIC,
                confidence=0.80,
                rationale="Kafka partitioning and consumer groups.",
                rule_id="JC-REQ-RECON-1",
            )
        )
        == 0.85
    )
    assert (
        _effective_credit(
            RequirementMatch(
                requirement_id="R2",
                text="cloud infrastructure",
                requirement_type=RequirementType.REQUIRED,
                classification=MatchClassification.PARTIAL_SEMANTIC,
                confidence=0.70,
                rationale="Limited exposure.",
                rule_id="JC-REQ-RECON-1",
            )
        )
        == 0.60
    )
    low_conf = RequirementMatch(
        requirement_id="R3",
        text="distributed systems",
        requirement_type=RequirementType.REQUIRED,
        classification=MatchClassification.STRONG_SEMANTIC,
        confidence=0.50,
        rationale="Ambiguous.",
        rule_id="JC-REQ-RECON-1",
    )
    very_low = low_conf.model_copy(update={"requirement_id": "R4", "confidence": 0.40})
    assert _effective_credit(low_conf) == 0.60
    assert _effective_credit(very_low) == 0.30
    settings = Settings(_env_file=None, groq_api_key="test-key")
    criterion = _score_requirement_coverage([low_conf], load_rubric(settings))
    assert criterion.score == 60.0  # strong semantic downgraded by low confidence
    assert "strong semantic" in criterion.measurement


def test_evidence_tiers_use_quote_content_not_section_label() -> None:
    assert (
        infer_evidence_tier(
            "- Developed 12+ Python automation scripts for data extraction, integrating 5 APIs."
        )
        == EvidenceTier.DEMONSTRATED
    )
    assert infer_evidence_tier("Used Python for basic data checks") == EvidenceTier.SPECIFIC_LIMITED
    assert infer_evidence_tier("Languages: Python, Java, C++") == EvidenceTier.MENTION_ONLY
    assert infer_evidence_tier("Python, FastAPI") == EvidenceTier.MENTION_ONLY
    assert infer_evidence_tier(None) == EvidenceTier.NONE
    # LLM cannot promote a bare Skills list to demonstrated work.
    assert (
        resolve_evidence_tier(["Python, FastAPI"], llm_tier=EvidenceTier.DEMONSTRATED)
        == EvidenceTier.MENTION_ONLY
    )
    # LLM may conservatively downgrade a limited quote.
    assert (
        resolve_evidence_tier(
            ["Used Python for basic data checks"], llm_tier=EvidenceTier.MENTION_ONLY
        )
        == EvidenceTier.MENTION_ONLY
    )


def test_short_keyword_evidence_uses_token_boundaries_not_substrings() -> None:
    raw = (
        "Priyanka Kaliraj\npri2303k@gmail.com | Chennai, India\n"
        "EXPERIENCE\n- Built an AI chatbot using Dialogflow and Python for legal guidance.\n"
        "SKILLS\nPython, SQL\n"
    )
    sections = _sections(
        ("Header", "Priyanka Kaliraj\npri2303k@gmail.com | Chennai, India"),
        ("Experience", "- Built an AI chatbot using Dialogflow and Python for legal guidance."),
        ("Skills", "Python, SQL"),
    )
    report = _report(raw, sections=sections, jd="Required: AI.")
    match = report.job_compatibility.requirements[0]
    assert match.classification == MatchClassification.EXPLICIT
    quotes = [ref.quote for ref in match.evidence]
    assert quotes
    assert not any("gmail" in q.lower() or "chennai" in q.lower() for q in quotes)
    assert any("AI chatbot" in q for q in quotes)
    assert match.evidence_tier == EvidenceTier.DEMONSTRATED


def test_legacy_semantic_classification_is_normalized_in_reconciliation() -> None:
    from app.services.analysis.evidence import EvidenceIndex
    from app.services.analysis.semantic_evaluator import reconcile_semantic_output

    raw = "EXPERIENCE\n- Built Python services and reduced latency by 15%."
    index = EvidenceIndex(raw_text=raw, sections=[], pages=[{"page_number": 1, "text": raw}])
    output = LlmEvaluationOutput(
        requirements=[
            LlmRequirement(
                requirement_id="REQ-001",
                classification=MatchClassification.SEMANTIC,
                evidence_quotes=["Built Python services and reduced latency by 15%."],
                rationale="Related work.",
            )
        ]
    )
    reconciled = reconcile_semantic_output(output, [], index)
    assert reconciled.requirements["REQ-001"].classification == MatchClassification.PARTIAL_SEMANTIC


def test_skill_list_jd_requires_individual_skills_not_one_bundled_match() -> None:
    raw = (
        "JANE DOE\njane@example.com\nEXPERIENCE\n"
        "- Built Python scripts querying SQL databases for internal reporting.\n"
        "EDUCATION\nB.S. Computer Science, State University\n"
    )
    sections = _sections(
        ("Header", "JANE DOE\njane@example.com"),
        ("Experience", "- Built Python scripts querying SQL databases for internal reporting."),
        ("Education", "B.S. Computer Science, State University"),
    )
    jd = "Required: Python, SQL, REST APIs, JavaScript or TypeScript, Git, communication."
    report = _report(raw, sections=sections, jd=jd)
    matches = {item.text: item for item in report.job_compatibility.requirements}
    assert matches["Python"].classification == MatchClassification.EXPLICIT
    assert matches["SQL"].classification == MatchClassification.EXPLICIT
    assert matches["REST APIs"].classification == MatchClassification.NOT_DETECTED
    assert matches["Git"].classification == MatchClassification.NOT_DETECTED
    assert matches["JavaScript or TypeScript"].classification == MatchClassification.NOT_DETECTED
    coverage = report_criteria_dict(report)["job_compatibility"]["requirement_coverage"]["score"]
    assert coverage is not None and coverage < 70.0


def test_job_compatibility_breakdown_reports_required_and_preferred_separately() -> None:
    report = _report(
        "JANE DOE\njane@example.com\nSKILLS\nPython, SQL\n",
        sections=_sections(
            ("Header", "JANE DOE\njane@example.com"),
            ("Skills", "Python, SQL"),
        ),
        jd="Required: Python.\nPreferred: GraphQL.",
    )
    breakdown = report.job_compatibility.requirement_coverage_breakdown
    assert breakdown is not None
    assert breakdown.required.total == 1
    assert breakdown.required.explicit == 1
    assert breakdown.required.coverage_percent == 100.0
    assert breakdown.preferred.total == 1
    assert breakdown.preferred.not_detected == 1
    assert breakdown.preferred.coverage_percent == 0.0
    assert report.job_compatibility.evaluation_coverage.applicable_criteria >= 1
    assert report.job_compatibility.status in (
        DimensionStatus.EVALUATED,
        DimensionStatus.LOW_CONFIDENCE,
    )
    assert report.job_compatibility.dimension == DimensionName.JOB_COMPATIBILITY

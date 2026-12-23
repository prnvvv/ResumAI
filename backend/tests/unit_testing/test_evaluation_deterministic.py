from __future__ import annotations

import pytest

from app.core.config import Settings
from app.schemas.analysis_schema import DimensionName, EvaluationRequest
from app.services.analysis.deterministic_evaluator import (
    evaluate_deterministic,
    extract_features,
)
from app.services.analysis.evidence import EvidenceIndex, keyword_hits
from app.services.analysis.job_compatibility import _score_keyword_alignment
from app.services.analysis.rubric import DEFAULT_WEIGHTS, load_rubric
from app.services.analysis.scoring import (
    compute_criteria_scores,
    compute_dimension_confidence,
    compute_evaluation_coverage,
    input_quality_score,
    no_major_changes_needed,
)
from tests.fixtures.evaluation_data import (
    STRONG_RESUME_TEXT,
    WEAK_RESUME_TEXT,
    WEAK_SECTIONS,
    make_payload,
)


def test_default_weights_sum_to_100_and_criteria_documented() -> None:
    rubric = load_rubric(Settings(_env_file=None))
    for dimension, weights in DEFAULT_WEIGHTS.items():
        assert sum(weights.values()) == 100.0
        assert set(weights) == set(rubric.definitions[dimension])
        for criterion in rubric.criteria(dimension):
            assert criterion.rule_id
            assert criterion.description


def test_weight_override_and_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EVALUATION_WEIGHTS_JSON", '{"resume_quality": {"impact": 40}}')
    rubric = load_rubric(Settings())
    assert rubric.weights[DimensionName.RESUME_QUALITY]["impact"] == 40.0
    assert rubric.weights[DimensionName.RESUME_QUALITY]["completeness"] == 25.0
    monkeypatch.setenv("EVALUATION_WEIGHTS_JSON", '{"resume_quality": {"unknown": 10}}')
    with pytest.raises(ValueError, match="Unknown criterion"):
        load_rubric(Settings())
    monkeypatch.setenv("EVALUATION_WEIGHTS_JSON", "not-json")
    with pytest.raises(ValueError, match="valid JSON"):
        load_rubric(Settings())


def test_features_and_disjoint_quantified_action_bullets() -> None:
    features = extract_features(make_payload())
    assert features.word_count > 120
    assert len(features.bullets) == 7
    assert len(features.quantified_bullets) == 6
    assert len(features.action_bullets) == 1
    assert set(features.quantified_bullets).isdisjoint(set(features.action_bullets))
    assert len(features.date_ranges) >= 3
    assert any("jane.doe@example.com" in cue for cue in features.contact_cues)
    assert features.sections["Experience"]


def test_deterministic_quality_and_ats_exact_scores() -> None:
    rubric = load_rubric(Settings(_env_file=None))
    payload = make_payload()
    _features, quality, ats, input_quality = evaluate_deterministic(payload, rubric)

    assert input_quality == 1.0
    assert quality.dimension == DimensionName.RESUME_QUALITY
    assert quality.score is not None
    assert quality.score > 80.0
    assert ats.dimension == DimensionName.ATS_COMPATIBILITY
    assert ats.score is not None
    assert ats.score > 80.0
    criteria = {item.key: item for item in quality.criteria}
    assert criteria["impact"].score == float(round(6 / 7 * 60 + 1 * 40))
    assert criteria["clarity"].score == 100.0
    assert criteria["presentation"].score == 100.0
    assert criteria["completeness"].score == 100.0
    assert criteria["coherence"].score == 100.0
    assert quality.evaluation_coverage.applicable_criteria == 5
    assert quality.evaluation_coverage.weight_percent == 100.0
    assert ats.evaluation_coverage.applicable_criteria == 4
    ats_criteria = {item.key: item for item in ats.criteria}
    assert ats_criteria["extractability"].score == 100.0
    assert ats_criteria["section_recognition"].score == 100.0
    # Criterion points sum to the whole-number dimension score within 0.5 rounding.
    assert sum(item.points for item in quality.criteria) == pytest.approx(quality.score, abs=0.5)
    assert sum(item.points for item in ats.criteria) == pytest.approx(ats.score, abs=0.5)


def test_skill_lists_do_not_pollute_impact_or_bullet_consistency() -> None:
    raw = (
        "Priyanka Kaliraj\npri2303k@gmail.com\n"
        "• Developed 12+ Python automation scripts for data extraction and reporting, "
        "integrating 5 APIs to cut process time by 40%.\n"
        "• Evaluated and architected design options for a web-based PDF editor using Angular.\n"
        "• Performed handshake extraction and traffic parsing to evaluate protocols.\n"
        "• Managed Linux deployment scripts, logging, and documentation.\n"
        "• C • C++ • Java • Python\n"
        "• SQL • Power BI • Tableau • Figma\n"
        "• Tech stack: Flutter, Firebase, custom models for argument evaluation\n"
        "• Multi-Tasking\n• Teamwork\n"
    )
    payload = make_payload(
        raw_text=raw,
        sections=[{"heading": "Header", "content": raw, "page_number": 1}],
        job_description=None,
    )
    rubric = load_rubric(Settings(_env_file=None))
    features, quality, ats, _ = evaluate_deterministic(payload, rubric)
    assert len(features.bullets) == 4
    assert not any("Multi-Tasking" in item or "C++" in item for item in features.bullets)
    assert features.bullet_markers == ["•", "•", "•", "•"]
    criteria = {item.key: item for item in quality.criteria}
    assert criteria["impact"].score == 55.0  # 1/4 quantified (15) + 3/3 action-led (40)
    assert criteria["presentation"].score == 85.0  # consistent bullets, neutral section signal
    structural = next(c for c in ats.criteria if c.key == "machine_readable_structure")
    assert structural.score == 43.0  # 4 bullets (28) + 0 dates + 1 contact cue (15)


def test_numbered_entry_titles_exclude_impact_without_false_bullet_alarm() -> None:
    raw = (
        "Jane Doe\njane@example.com\n"
        "1. Hexaware Technologies, Chennai, India\n"
        "SDE Intern - 2026\n"
        "Developed 4 enterprise-level projects with 10+ AI/ML modules.\n"
        "Built Polaris, an agentic RAG chatbot achieving 97.5% retrieval accuracy.\n"
        "2. Annam AI, AI-CoE, IIT Ropar\n"
        "Research Intern - 2025\n"
        "10. Hackathons & Competitions: 1st Place at HackHub'25 (IEEE & GitHub)\n"
        "11. Patent Published (Patent No: 202541067987)\n"
    )
    payload = make_payload(
        raw_text=raw,
        sections=[{"heading": "Experience", "content": raw, "page_number": 1}],
        job_description=None,
    )
    rubric = load_rubric(Settings(_env_file=None))
    features, quality, ats, _ = evaluate_deterministic(payload, rubric)
    assert features.bullets == []
    assert len(features.numbered_entries) == 4
    assert features.bullet_markers == []
    assert features.contact_cues == ["jane@example.com"]  # patent ID is not a phone number
    criteria = {item.key: item for item in quality.criteria}
    assert criteria["impact"].applicable is False
    assert criteria["impact"].score is None
    assert criteria["presentation"].score == 85.0
    structural = next(c for c in ats.criteria if c.key == "machine_readable_structure")
    assert structural.score == 43.0  # 4 numbered entries (28) + 0 dates + 1 contact cue (15)
    assert any("impact was excluded" in note for note in quality.notes)


def test_residual_keyword_evidence_uses_token_boundaries() -> None:
    raw = (
        "Priyanka Kaliraj\npri2303k@gmail.com | Chennai, India\n"
        "EXPERIENCE\n- Built an AI chatbot using Dialogflow and Python.\n"
    )
    payload = make_payload(raw_text=raw, sections=[], job_description=None)
    features = extract_features(payload)
    rubric = load_rubric(Settings(_env_file=None))
    index = EvidenceIndex(raw_text=raw, sections=[], pages=[{"page_number": 1, "text": raw}])
    criterion = _score_keyword_alignment(["ai"], [], features, rubric, index)
    assert criterion.score == 100.0
    quotes = [ref.quote for ref in criterion.evidence]
    assert quotes
    assert not any("gmail" in quote.lower() or "chennai" in quote.lower() for quote in quotes)
    assert any("AI chatbot" in quote for quote in quotes)


def test_weak_resume_scores_lower_without_auto_zero_on_missing_data() -> None:
    rubric = load_rubric(Settings(_env_file=None))
    _, strong_quality, strong_ats, _ = evaluate_deterministic(make_payload(), rubric)
    _, quality, ats, input_quality = evaluate_deterministic(
        make_payload(raw_text=WEAK_RESUME_TEXT, sections=WEAK_SECTIONS), rubric
    )
    assert input_quality == 0.4  # under 200 extracted characters
    assert quality.score is not None and quality.score < (strong_quality.score or 100)
    assert ats.score is not None and ats.score < (strong_ats.score or 100)

    _, sparse_quality, _, _ = evaluate_deterministic(
        make_payload(raw_text="JOHN SMITH\njohn@example.com", sections=[]), rubric
    )
    impact = next(item for item in sparse_quality.criteria if item.key == "impact")
    assert impact.applicable is False
    assert impact.score is None
    assert impact.points == 0.0


def test_warnings_reduce_input_quality_and_confidence() -> None:
    rubric = load_rubric(Settings(_env_file=None))
    _, quality, ats, input_quality = evaluate_deterministic(
        make_payload(warnings=["text_truncated", "empty_pages_present"]), rubric
    )
    assert input_quality == pytest.approx(0.675, abs=0.01)
    assert ats.confidence <= 0.75
    assert quality.confidence < 1.0

    _, _, _, no_text_quality = evaluate_deterministic(
        make_payload(
            raw_text="",
            sections=[],
            warnings=["scanned_pdf_no_extractable_text"],
        ),
        rubric,
    )
    assert no_text_quality == pytest.approx(0.1, abs=0.001)


def test_scoring_renormalizes_inapplicable_criteria_and_confidence_bounds() -> None:
    from app.schemas.analysis_schema import CriterionScore

    criteria, score = compute_criteria_scores([], {})
    assert criteria == [] and score is None

    items = [
        CriterionScore(
            key="a",
            label="A",
            rule_id="R1",
            weight=60.0,
            score=80.0,
            measurement="m",
            explanation="e",
        ),
        CriterionScore(
            key="b",
            label="B",
            rule_id="R2",
            weight=40.0,
            score=None,
            applicable=False,
            measurement="n/a",
            explanation="e",
        ),
    ]
    _, score = compute_criteria_scores(items, {"a": 60.0, "b": 40.0})
    assert score == 80.0  # inapplicable excluded, not scored zero
    coverage = compute_evaluation_coverage(items, {"a": 60.0, "b": 40.0})
    assert coverage.applicable_criteria == 1
    assert coverage.total_criteria == 2
    assert coverage.weight_percent == 60.0  # reported separately; score is not penalized
    assert compute_dimension_confidence(items, 0.5) <= 1.0
    assert input_quality_score([], 10) == 0.4


def test_evidence_verification_and_no_double_counting() -> None:
    index = EvidenceIndex(
        raw_text=STRONG_RESUME_TEXT,
        sections=[],
        pages=[{"page_number": 1, "text": STRONG_RESUME_TEXT}],
        job_description="PostgreSQL and FastAPI",
    )
    quote = "Built Python FastAPI ingestion services and reduced p95 latency by 35%."
    ref = index.find(quote)
    assert ref is not None and ref.page_number == 1
    assert index.claim_quote(ref.quote) is True
    assert index.claim_quote(ref.quote) is False
    assert index.find("A fabricated achievement with 999% growth") is None
    assert index.find("PostgreSQL and FastAPI", source="job_description") is not None
    assert keyword_hits(["Python", "FastAPI", "GraphQL"], STRONG_RESUME_TEXT) == [
        "Python",
        "FastAPI",
    ]


def test_no_major_changes_requires_strong_dimensions_and_no_high_recommendations() -> None:
    from app.schemas.analysis_schema import (
        DimensionResult,
        DimensionStatus,
        Recommendation,
        RecommendationSeverity,
    )

    strong = DimensionResult(
        dimension=DimensionName.RESUME_QUALITY,
        status=DimensionStatus.EVALUATED,
        score=90.0,
        confidence=0.9,
    )
    rec = Recommendation(
        id="R1",
        dimension=DimensionName.RESUME_QUALITY,
        severity=RecommendationSeverity.LOW,
        category="impact",
        title="Optional",
        detail="d",
        rationale="r",
    )
    assert no_major_changes_needed([strong], [rec]) is True
    high = rec.model_copy(update={"severity": RecommendationSeverity.HIGH})
    assert no_major_changes_needed([strong], [high]) is False
    assert no_major_changes_needed([strong.model_copy(update={"score": 80.0})], [rec]) is False


def test_evaluation_request_rejects_unknown_fields_and_strips_blanks() -> None:
    request = EvaluationRequest(job_description="   ", target_role="Backend Engineer")
    assert request.job_description is None
    assert request.target_role == "Backend Engineer"
    with pytest.raises(ValueError):
        EvaluationRequest(overall_score=99)  # type: ignore[call-arg]

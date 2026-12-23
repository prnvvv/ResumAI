from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from itertools import pairwise

from app.domain.resume_status import ExtractionWarning
from app.schemas.analysis_schema import (
    CriterionScore,
    DimensionName,
    DimensionResult,
    DimensionStatus,
    EvidenceRef,
)
from app.services.analysis.evidence import (
    EvidenceIndex,
    normalize_whitespace,
    tokenize,
)
from app.services.analysis.rubric import CriterionDefinition, Rubric
from app.services.analysis.scoring import (
    clamp,
    finalize_dimension,
    input_quality_score,
)

_BULLET_PREFIX = re.compile(r"^\s*(?:[-•*▪◦–—]|\d{1,2}[.)])\s+")  # noqa: RUF001
_BULLET_MARKER = re.compile(r"^\s*([-•*▪◦–—]|\d{1,2}[.)])\s+")  # noqa: RUF001
_NUMBERED_PREFIX = re.compile(r"^\s*\d{1,2}[.)]\s+")
_LABEL_PREFIX = re.compile(
    r"^\s*(?:tech(?:nical)? stack|skills?|languages?|tools?|frameworks?|technologies|"
    r"stack|certifications?|coursework|soft skills?|interests?|hobbies|awards?)\s*:",
    re.IGNORECASE,
)
_INTERNAL_LIST_MARKER = re.compile(r"[•▪◦|]")
_QUANTIFIED = re.compile(
    r"(?:\b\d+(?:[.,]\d+)?\s*%|\$\s*\d|\b\d+(?:[.,]\d+)?\s*(?:k|m|b|x|\+)?\b)",
    re.IGNORECASE,
)
_ACTION_VERB = re.compile(
    r"^(?:led|built|developed|designed|implemented|improved|reduced|increased|"
    r"created|managed|optimized|automated|delivered|launched|migrated|refactored|"
    r"analyzed|collaborated|deployed|engineered|established|generated|integrated|"
    r"maintained|mentored|owned|produced|resolved|scaled|streamlined|tested|wrote|"
    r"architected|configured|coordinated|documented|evaluated|negotiated|performed|"
    r"planned|presented|published|rebuilt|rescued|secured|simplified|spearheaded|"
    r"trained|upgraded|validated)\b",
    re.IGNORECASE,
)
_DATE_RANGE = re.compile(
    r"\b(?:"
    r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{4}"
    r"|\d{1,2}/\d{4}|\d{4}"
    r")\s*(?:-|–|—|to)\s*"  # noqa: RUF001
    r"(?:present|current|now|"
    r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{4}"
    r"|\d{1,2}/\d{4}|\d{4})\b",
    re.IGNORECASE,
)
_EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
_PHONE = re.compile(r"(?<!\d)(?:\+\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}\b")
_URL = re.compile(
    r"\b(?:https?://|www\.)[^\s]+|(?:github|linkedin|leetcode)\.com/[^\s]+", re.IGNORECASE
)
_ARTIFACT = re.compile(r"[\ufffd\x00-\x08\x0b\x0c\x0e-\x1f]|â€|Ã©|Ã±")
_STANDARD_HEADINGS = frozenset(
    {
        "Summary",
        "Profile",
        "Objective",
        "Education",
        "Experience",
        "Internships",
        "Projects",
        "Skills",
        "Certifications",
        "Achievements",
        "Publications",
        "Research",
    }
)
_CORE_HEADINGS = ("Header", "Experience", "Education", "Skills")
_OPTIONAL_HEADINGS = ("Projects", "Certifications", "Achievements", "Summary", "Profile")
_HEADING_ORDER = {
    "Header": 0,
    "Summary": 1,
    "Profile": 1,
    "Objective": 1,
    "Experience": 3,
    "Internships": 3,
    "Projects": 4,
    "Skills": 5,
    "Education": 6,
    "Certifications": 7,
    "Achievements": 8,
    "Publications": 9,
    "Research": 9,
}
_MAX_EVIDENCE_QUOTES = 3
_SNIPPET_LENGTH = 240
_NO_TEXT_WARNINGS = frozenset(
    {
        ExtractionWarning.SCANNED_PDF_NO_TEXT.value,
        ExtractionWarning.EMPTY_DOCUMENT.value,
    }
)


@dataclass(slots=True)
class ResumeFeatures:
    """Deterministic signals derived once from the integration payload."""

    raw_text: str
    lines: list[str] = field(default_factory=list)
    sections: dict[str, str] = field(default_factory=dict)
    section_order: list[str] = field(default_factory=list)
    bullets: list[str] = field(default_factory=list)
    bullet_markers: list[str] = field(default_factory=list)
    numbered_entries: list[str] = field(default_factory=list)
    quantified_bullets: list[str] = field(default_factory=list)
    action_bullets: list[str] = field(default_factory=list)
    date_ranges: list[str] = field(default_factory=list)
    contact_cues: list[str] = field(default_factory=list)
    artifacts: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    page_count: int | None = None
    table_count: int = 0
    extraction_method: str | None = None
    word_count: int = 0
    repetition_ratio: float = 0.0
    avg_line_length: float = 0.0
    long_line_ratio: float = 0.0

    @property
    def experience_content(self) -> str:
        return "\n".join(
            self.sections.get(heading, "")
            for heading in ("Experience", "Internships")
            if self.sections.get(heading)
        )

    @property
    def project_content(self) -> str:
        return self.sections.get("Projects", "")

    @property
    def skills_content(self) -> str:
        return self.sections.get("Skills", "")

    @property
    def header_content(self) -> str:
        return self.sections.get("Header", "")

    @property
    def evidence_content(self) -> str:
        """Sections where demonstrated work belongs (used for evidence strength)."""
        return "\n".join(
            self.sections.get(heading, "")
            for heading in ("Experience", "Internships", "Projects", "Research")
            if self.sections.get(heading)
        )

    @property
    def text_length(self) -> int:
        return len(self.raw_text)


def _is_achievement_bullet(text: str) -> bool:
    """Exclude skill lists, label lines and short noun phrases from achievement bullets."""
    if _LABEL_PREFIX.match(text):
        return False
    if _QUANTIFIED.search(text) or _ACTION_VERB.search(text):
        return True
    words = text.split()
    if len(words) <= 4 and not text.endswith((".", "!", "?")):
        return False
    return not (_INTERNAL_LIST_MARKER.search(text) and len(words) <= 12)


def extract_features(payload: dict[str, object]) -> ResumeFeatures:
    """Compute deterministic structural and textual signals from the payload."""
    raw_text = str(payload.get("raw_text") or "")
    sections_raw = payload.get("sections")
    tables_raw = payload.get("tables")
    metadata = payload.get("metadata")
    sections_list: list[object] = (
        list(sections_raw)
        if isinstance(sections_raw, Iterable) and not isinstance(sections_raw, str)
        else []
    )
    tables_list: list[object] = (
        list(tables_raw)
        if isinstance(tables_raw, Iterable) and not isinstance(tables_raw, str)
        else []
    )
    warnings_raw = metadata.get("warnings") if isinstance(metadata, dict) else None
    warnings = (
        [str(item) for item in warnings_raw]
        if isinstance(warnings_raw, Iterable) and not isinstance(warnings_raw, str)
        else []
    )
    metadata_dict: dict[str, object] = metadata if isinstance(metadata, dict) else {}

    sections: dict[str, str] = {}
    section_order: list[str] = []
    for section in sections_list:
        if not isinstance(section, dict):
            continue
        heading = str(section.get("heading") or "").strip()
        content = str(section.get("content") or "").strip()
        if heading and heading not in sections:
            sections[heading] = content
            section_order.append(heading)

    lines = [normalize_whitespace(line) for line in raw_text.splitlines()]
    lines = [line for line in lines if line]

    bullets: list[str] = []
    markers: list[str] = []
    numbered_entries: list[str] = []
    for line in lines:
        # Numbered company/project/role/award headings are structural entries, not achievement
        # bullets or inconsistent bullet styling. Dates, patent IDs and award placements in
        # such titles are not metrics, so only numbered lines starting with an action verb
        # are treated as achievement bullets.
        numbered = _NUMBERED_PREFIX.match(line)
        if numbered:
            entry_content = line[numbered.end() :].strip()
            if _ACTION_VERB.search(entry_content):
                match = _BULLET_MARKER.match(line)
                if match and _is_achievement_bullet(entry_content):
                    markers.append(match.group(1))
                    bullets.append(entry_content)
                continue
            numbered_entries.append(entry_content)
            continue
        match = _BULLET_MARKER.match(line)
        if match:
            content = _BULLET_PREFIX.sub("", line).strip()
            if not _is_achievement_bullet(content):
                continue
            markers.append(match.group(1))
            bullets.append(content)

    quantified = [item for item in bullets if _QUANTIFIED.search(item)]
    # Disjoint signal sets: a quantified bullet is never also counted as an action bullet.
    quantified_keys = set(quantified)
    action = [item for item in bullets if item not in quantified_keys and _ACTION_VERB.search(item)]

    date_ranges = [match.group(0) for match in _DATE_RANGE.finditer(raw_text)]
    contact_cues = [match.group(0) for match in _EMAIL.finditer(raw_text)]
    contact_cues.extend(match.group(0) for match in _PHONE.finditer(raw_text))
    contact_cues.extend(match.group(0) for match in _URL.finditer(raw_text))
    artifacts = [match.group(0) for match in _ARTIFACT.finditer(raw_text)]

    tokens = tokenize(raw_text, remove_stopwords=False)
    word_count = len(tokens)
    repetition_ratio = round(1.0 - len(set(tokens)) / word_count, 3) if word_count >= 30 else 0.0
    avg_line_length = round(sum(len(line) for line in lines) / len(lines), 1) if lines else 0.0
    long_line_ratio = (
        round(sum(1 for line in lines if len(line) > 180) / len(lines), 3) if lines else 0.0
    )

    page_count = metadata_dict.get("page_count")
    return ResumeFeatures(
        raw_text=raw_text,
        lines=lines,
        sections=sections,
        section_order=section_order,
        bullets=bullets,
        bullet_markers=markers,
        numbered_entries=numbered_entries,
        quantified_bullets=quantified,
        action_bullets=action,
        date_ranges=date_ranges,
        contact_cues=contact_cues,
        artifacts=artifacts,
        warnings=warnings,
        page_count=int(page_count) if isinstance(page_count, int) else None,
        table_count=len(tables_list),
        extraction_method=(
            str(metadata_dict["extraction_method"])
            if metadata_dict.get("extraction_method")
            else None
        ),
        word_count=word_count,
        repetition_ratio=repetition_ratio,
        avg_line_length=avg_line_length,
        long_line_ratio=long_line_ratio,
    )


def _criterion(
    rubric: Rubric,
    dimension: DimensionName,
    key: str,
    *,
    score: float | None,
    applicable: bool,
    measurement: str,
    explanation: str,
    evidence: list[EvidenceRef] | None = None,
) -> CriterionScore:
    definition: CriterionDefinition = rubric.definitions[dimension][key]
    return CriterionScore(
        key=key,
        label=definition.label,
        rule_id=definition.rule_id,
        weight=rubric.weights[dimension][key],
        score=None if score is None else float(round(clamp(score))),
        points=0.0,
        applicable=applicable,
        measurement=measurement,
        explanation=explanation,
        evidence=evidence or [],
    )


def _first_verified(
    index: EvidenceIndex, candidates: list[str], *, max_items: int = _MAX_EVIDENCE_QUOTES
) -> list[EvidenceRef]:
    """Select distinct quotes that are actually present and not already claimed."""
    verified: list[EvidenceRef] = []
    for candidate in candidates:
        if not candidate.strip():
            continue
        ref = index.find(candidate[:_SNIPPET_LENGTH])
        if ref is not None and index.claim_quote(ref.quote):
            verified.append(ref)
            if len(verified) >= max_items:
                break
    return verified


def _score_impact(features: ResumeFeatures, rubric: Rubric, index: EvidenceIndex) -> CriterionScore:
    bullets = features.bullets
    quantified = features.quantified_bullets
    action = features.action_bullets
    has_work_content = bool(features.experience_content or features.project_content)
    if not bullets:
        return _criterion(
            rubric,
            DimensionName.RESUME_QUALITY,
            "impact",
            score=None,
            applicable=False,
            measurement=(
                "no parseable achievement bullets detected"
                if has_work_content
                else "no bullets or experience/project content detected"
            ),
            explanation=(
                "Bullet-based impact cannot be measured from prose, numbered entry titles, or "
                "skill lists alone; missing signals are excluded rather than scored zero."
            ),
        )

    quantified_ratio = len(quantified) / len(bullets) if bullets else 0.0
    action_ratio = len(action) / max(len(bullets) - len(quantified), 1) if bullets else 0.0
    # Cap quantified contribution at 0.6 so a single metric cannot carry the whole criterion.
    score = round(clamp(quantified_ratio * 60.0 + action_ratio * 40.0), 1)
    evidence = _first_verified(index, quantified + action)
    return _criterion(
        rubric,
        DimensionName.RESUME_QUALITY,
        "impact",
        score=score,
        applicable=True,
        measurement=(
            f"{len(quantified)}/{len(bullets)} quantified bullets; "
            f"{len(action)} distinct action-led bullets"
        ),
        explanation=(
            "Measures quantified outcomes and action-oriented phrasing across distinct "
            "experience/project bullets; quantified and action signals are disjoint."
        ),
        evidence=evidence,
    )


def _score_completeness(
    features: ResumeFeatures, rubric: Rubric, index: EvidenceIndex
) -> CriterionScore:
    core_present: list[str] = []
    core_missing: list[str] = []
    candidates: list[str] = []
    for heading in _CORE_HEADINGS:
        content = features.sections.get(heading, "")
        if heading == "Header":
            content_ok = bool(
                content and (features.header_content.strip() or features.contact_cues)
            )
        else:
            content_ok = bool(content.strip())
        if content_ok:
            core_present.append(heading)
            first_line = next((line for line in content.splitlines() if line.strip()), "")
            if first_line:
                candidates.append(first_line[:_SNIPPET_LENGTH])
        else:
            core_missing.append(heading)
    optional_present = [
        heading for heading in _OPTIONAL_HEADINGS if features.sections.get(heading, "").strip()
    ]
    score = (len(core_present) / len(_CORE_HEADINGS)) * 80.0 + min(len(optional_present), 2) * 10.0
    evidence = _first_verified(index, candidates)
    return _criterion(
        rubric,
        DimensionName.RESUME_QUALITY,
        "completeness",
        score=score,
        applicable=True,
        measurement=(
            f"core sections present: {', '.join(core_present) or 'none'}; "
            f"optional: {', '.join(optional_present) or 'none'}"
        ),
        explanation=(
            "Checks non-empty Header/contact, Experience, Education and Skills core sections "
            "(80 points) plus up to two optional role-context sections (20 points)."
        )
        + (f" Missing core sections: {', '.join(core_missing)}." if core_missing else ""),
        evidence=evidence,
    )


def _score_clarity(
    features: ResumeFeatures, rubric: Rubric, index: EvidenceIndex
) -> CriterionScore:
    if features.text_length < 100:
        return _criterion(
            rubric,
            DimensionName.RESUME_QUALITY,
            "clarity",
            score=None,
            applicable=False,
            measurement="insufficient extracted text for readability proxies",
            explanation="Readability is not evaluated when fewer than 100 characters are available.",
        )
    # Start from a neutral 100 and penalize only observed long-line / length signals.
    long_line_penalty = features.long_line_ratio * 80.0
    length_penalty = max(0.0, (features.avg_line_length - 110.0) / 110.0) * 60.0
    score = clamp(100.0 - long_line_penalty - length_penalty)
    longest = max(features.lines, key=len, default="")
    evidence = _first_verified(index, [longest[:_SNIPPET_LENGTH]]) if len(longest) > 180 else []
    return _criterion(
        rubric,
        DimensionName.RESUME_QUALITY,
        "clarity",
        score=score,
        applicable=True,
        measurement=(
            f"avg line length {features.avg_line_length} chars; "
            f"{round(features.long_line_ratio * 100, 1)}% lines over 180 chars"
        ),
        explanation=(
            "Text readability proxy: starts at 100 and deducts for long lines and long "
            "average line length; short lines alone are not treated as clearer."
        ),
        evidence=evidence,
    )


def _score_coherence(
    features: ResumeFeatures, rubric: Rubric, index: EvidenceIndex
) -> CriterionScore:
    recognized = [h for h in features.section_order if h in _HEADING_ORDER]
    if len(recognized) < 2:
        return _criterion(
            rubric,
            DimensionName.RESUME_QUALITY,
            "coherence",
            score=None,
            applicable=False,
            measurement="fewer than two recognized headings",
            explanation="Section ordering and coherence cannot be assessed with fewer than two headings.",
        )
    ranks = [_HEADING_ORDER[h] for h in recognized]
    inversions = sum(1 for prev, curr in pairwise(ranks) if curr < prev)
    score = clamp(100.0 - inversions * 15.0 - max(0, len(recognized) - 10) * 5.0)
    evidence = _first_verified(index, recognized[:2])
    return _criterion(
        rubric,
        DimensionName.RESUME_QUALITY,
        "coherence",
        score=score,
        applicable=True,
        measurement=f"{len(recognized)} recognized headings; {inversions} ordering inversions",
        explanation=(
            "Checks standard section ordering and heading consistency in the normalized "
            "extraction; verified semantic contradiction findings may adjust this criterion."
        ),
        evidence=evidence,
    )


def _score_presentation(
    features: ResumeFeatures, rubric: Rubric, index: EvidenceIndex
) -> CriterionScore:
    if not features.bullets and not features.sections:
        return _criterion(
            rubric,
            DimensionName.RESUME_QUALITY,
            "presentation",
            score=None,
            applicable=False,
            measurement="no structural markers detected",
            explanation="Presentation consistency cannot be measured without structural signals.",
        )
    markers = features.bullet_markers
    dominant_ratio = (
        max(markers.count(marker) for marker in set(markers)) / len(markers) if markers else 1.0
    )
    # A collapsed extraction gives no evidence about heading grouping; stay neutral.
    section_signal = (
        0.5 if len(features.section_order) < 2 else min(len(features.section_order) / 4.0, 1.0)
    )
    score = clamp(dominant_ratio * 70.0 + section_signal * 30.0)
    evidence = _first_verified(index, features.bullets[:2])
    return _criterion(
        rubric,
        DimensionName.RESUME_QUALITY,
        "presentation",
        score=score,
        applicable=True,
        measurement=(
            f"bullet marker consistency {round(dominant_ratio * 100, 1)}%; "
            f"{len(features.section_order)} sections, {features.table_count} tables"
        ),
        explanation=(
            "Text-observable structural proxy: bullet marker consistency (70%) and heading "
            "grouping (30%, neutral when fewer than two headings are recognized). Visual "
            "layout and design are not assessed."
        ),
        evidence=evidence,
    )


def _score_extractability(
    features: ResumeFeatures, rubric: Rubric, index: EvidenceIndex
) -> CriterionScore:
    warnings = features.warnings
    no_text = any(warning in _NO_TEXT_WARNINGS for warning in warnings)
    if no_text and features.text_length < 50:
        score = 10.0
        explanation = (
            "No extractable resume text was available (scanned PDF or empty document); "
            "score is hard-capped. This is a text parseability simulation, not a vendor ATS score."
        )
    else:
        volume = min(features.text_length / 1000.0, 1.0) * 50.0
        warning_penalty = 0.0
        if "text_truncated" in warnings:
            warning_penalty += 20.0
        if ExtractionWarning.EMPTY_PAGES_PRESENT.value in warnings:
            warning_penalty += 8.0
        if features.word_count < 100:
            warning_penalty += 20.0
        method_bonus = 10.0 if features.extraction_method else 0.0
        score = clamp(40.0 + volume + method_bonus - warning_penalty)
        explanation = (
            "Text-based parseability simulation using extraction warnings, extractable text "
            "volume and extraction success; does not reproduce any vendor ATS algorithm."
        )
    evidence = _first_verified(index, features.lines[:1])
    return _criterion(
        rubric,
        DimensionName.ATS_COMPATIBILITY,
        "extractability",
        score=score,
        applicable=True,
        measurement=(
            f"{features.text_length} extracted chars, {features.word_count} words; "
            f"warnings: {', '.join(warnings) or 'none'}"
        ),
        explanation=explanation,
        evidence=evidence,
    )


def _score_section_recognition(
    features: ResumeFeatures, rubric: Rubric, index: EvidenceIndex
) -> CriterionScore:
    recognized = [
        heading
        for heading in features.section_order
        if heading in _STANDARD_HEADINGS and features.sections.get(heading, "").strip()
    ]
    core_recognized = [h for h in recognized if h in ("Experience", "Education", "Skills")]
    optional_recognized = [h for h in recognized if h not in ("Experience", "Education", "Skills")]
    score = (len(core_recognized) / 3.0) * 75.0 + min(len(optional_recognized), 2.5) * 10.0
    evidence = _first_verified(index, [f"{h}" for h in recognized])
    return _criterion(
        rubric,
        DimensionName.ATS_COMPATIBILITY,
        "section_recognition",
        score=score,
        applicable=True,
        measurement=(
            f"{len(core_recognized)}/3 core standard headings; "
            f"{len(optional_recognized)} additional standard headings"
        ),
        explanation=(
            "Counts non-empty standard headings recognized deterministically from the "
            "extracted text (core Experience/Education/Skills plus optional sections)."
        ),
        evidence=evidence,
    )


def _score_machine_structure(
    features: ResumeFeatures, rubric: Rubric, index: EvidenceIndex
) -> CriterionScore:
    structural_items = len(features.bullets) + len(features.numbered_entries)
    bullets_ok = min(structural_items / 5.0, 1.0) * 35.0
    dates_ok = min(len(features.date_ranges) / 2.0, 1.0) * 35.0
    contact_ok = min(len(set(features.contact_cues)) / 2.0, 1.0) * 30.0
    score = clamp(bullets_ok + dates_ok + contact_ok)
    candidates = list(dict.fromkeys(features.contact_cues)) + features.date_ranges[:2]
    evidence = _first_verified(index, candidates)
    return _criterion(
        rubric,
        DimensionName.ATS_COMPATIBILITY,
        "machine_readable_structure",
        score=score,
        applicable=True,
        measurement=(
            f"{structural_items} bullets/numbered entries, "
            f"{len(features.date_ranges)} date ranges, "
            f"{len(set(features.contact_cues))} distinct contact cues"
        ),
        explanation=(
            "Recognizes parseable text cues (bullets, date ranges, contact cues). Presence "
            "of these cues does not establish that a vendor ATS can interpret the original "
            "document; bullet content is not reused from impact scoring."
        ),
        evidence=evidence,
    )


def _score_text_hygiene(
    features: ResumeFeatures, rubric: Rubric, index: EvidenceIndex
) -> CriterionScore:
    penalties = 0.0
    if "text_truncated" in features.warnings:
        penalties += 30.0
    if features.artifacts:
        penalties += min(len(features.artifacts) * 5.0, 25.0)
    if features.repetition_ratio > 0.45:
        penalties += 15.0
    if features.page_count is not None and features.page_count > 5:
        penalties += min((features.page_count - 5) * 5.0, 20.0)
    if features.text_length > 35_000:
        penalties += 10.0
    score = clamp(100.0 - penalties)
    evidence = _first_verified(index, features.artifacts[:1])
    return _criterion(
        rubric,
        DimensionName.ATS_COMPATIBILITY,
        "text_hygiene",
        score=score,
        applicable=True,
        measurement=(
            f"{len(features.artifacts)} encoding/control artifacts; "
            f"repetition {round(features.repetition_ratio * 100, 1)}%; "
            f"pages: {features.page_count or 'unknown'}"
        ),
        explanation=(
            "Checks truncation, control/encoding artifacts, excessive token repetition and "
            "unusual document length in the extracted text."
        ),
        evidence=evidence,
    )


def _strengths_from_criteria(criteria: list[CriterionScore], threshold: float = 80.0) -> list[str]:
    return [
        f"{item.label}: {item.measurement}"
        for item in criteria
        if item.applicable and item.score is not None and item.score >= threshold
    ]


def evaluate_deterministic(
    payload: dict[str, object], rubric: Rubric
) -> tuple[ResumeFeatures, DimensionResult, DimensionResult, float]:
    """Evaluate Resume Quality and ATS Compatibility deterministically.

    Returns features, both dimension results, and the input quality factor (0.1-1.0).
    Evidence quotes are claimed once across all deterministic criteria to prevent
    double-counting across criteria.
    """
    features = extract_features(payload)
    input_quality = input_quality_score(features.warnings, features.text_length)
    sections_raw = payload.get("sections")
    pages_raw = payload.get("pages")
    section_dicts = [
        dict(item)
        for item in (sections_raw if isinstance(sections_raw, list) else [])
        if isinstance(item, dict)
    ]
    page_dicts = [
        dict(item)
        for item in (pages_raw if isinstance(pages_raw, list) else [])
        if isinstance(item, dict)
    ]
    index = EvidenceIndex(
        raw_text=features.raw_text,
        sections=section_dicts,
        pages=page_dicts,
    )

    quality_criteria = [
        _score_impact(features, rubric, index),
        _score_completeness(features, rubric, index),
        _score_clarity(features, rubric, index),
        _score_coherence(features, rubric, index),
        _score_presentation(features, rubric, index),
    ]
    quality = finalize_dimension(
        DimensionResult(
            dimension=DimensionName.RESUME_QUALITY,
            status=DimensionStatus.NOT_EVALUATED,
            confidence=0.0,
            criteria=quality_criteria,
            strengths=_strengths_from_criteria(quality_criteria)[:5],
        ),
        rubric.weights[DimensionName.RESUME_QUALITY],
        input_quality=input_quality,
        warnings=features.warnings,
        notes=["Based on extracted text only; visual layout was not assessed."]
        + (
            [
                "No parseable achievement bullets were detected; impact was excluded rather "
                "than scored zero."
            ]
            if not features.bullets and (features.experience_content or features.project_content)
            else []
        ),
    )

    ats_criteria = [
        _score_extractability(features, rubric, index),
        _score_section_recognition(features, rubric, index),
        _score_machine_structure(features, rubric, index),
        _score_text_hygiene(features, rubric, index),
    ]
    ats = finalize_dimension(
        DimensionResult(
            dimension=DimensionName.ATS_COMPATIBILITY,
            status=DimensionStatus.NOT_EVALUATED,
            confidence=0.0,
            criteria=ats_criteria,
            strengths=_strengths_from_criteria(ats_criteria)[:4],
        ),
        rubric.weights[DimensionName.ATS_COMPATIBILITY],
        input_quality=input_quality,
        warnings=features.warnings,
        notes=[
            "Text-based ATS parseability simulation from the existing extraction; "
            "not a score from any specific vendor ATS."
        ]
        + (
            [
                "Upstream extraction recognized fewer than two section headings; section "
                "recognition and heading-based signals reflect the extracted text and may "
                "under-report content present in the original document."
            ]
            if len(features.section_order) < 2
            else []
        ),
    )
    return features, quality, ats, input_quality

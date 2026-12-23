from __future__ import annotations

import re

from app.schemas.analysis_schema import EvidenceTier
from app.services.analysis.evidence import normalize_whitespace

_WORK_ACTION = re.compile(
    r"\b(?:built|developed|designed|implemented|engineered|deployed|migrated|automated|"
    r"led|architected|upgraded|refactored|created|integrated|optimized|reduced|improved|"
    r"launched|delivered|generated|analyzed|maintained|managed|configured|spearheaded|"
    r"produced|tested|wrote|owned|resolved|scaled|streamlined|evaluated|validated|"
    r"processed|published|secured|cut|eliminated)\b",
    re.IGNORECASE,
)
_LIMITED_ACTION = re.compile(
    r"\b(?:used|worked with|familiar with|exposure to|assisted with|contributed to|"
    r"helped|supported|participated in|applied)\b",
    re.IGNORECASE,
)
_OUTCOME_OR_SCOPE = re.compile(
    r"(?:\b\d+(?:[.,]\d+)?\s*(?:%|\+|k|m|b|x)\b|\$\s*\d|\b(?:production|latency|"
    r"throughput|uptime|reliability|accuracy|incidents?|users?|records?|components?|"
    r"services?|pipelines?|scripts?|apis?|dashboards?|systems?|applications?)\b)",
    re.IGNORECASE,
)
_LIST_PREFIX = re.compile(
    r"^\s*(?:skills|languages|technologies|tools|frameworks|stack|certifications)\s*:",
    re.IGNORECASE,
)
_BULLET = re.compile(r"^\s*(?:[-•*▪◦–—]|\d{1,2}[.)])\s+")  # noqa: RUF001

_TIER_VALUE: dict[EvidenceTier, float] = {
    EvidenceTier.DEMONSTRATED: 1.0,
    EvidenceTier.SPECIFIC_LIMITED: 0.7,
    EvidenceTier.MENTION_ONLY: 0.3,
    EvidenceTier.NONE: 0.0,
}
_TIER_RANK: dict[EvidenceTier, int] = {
    EvidenceTier.NONE: 0,
    EvidenceTier.MENTION_ONLY: 1,
    EvidenceTier.SPECIFIC_LIMITED: 2,
    EvidenceTier.DEMONSTRATED: 3,
}


def tier_credit(tier: EvidenceTier) -> float:
    """Documented credit for one content-based evidence tier."""
    return _TIER_VALUE[tier]


def infer_evidence_tier(quote: str | None) -> EvidenceTier:
    """Classify a verified quote's content without relying on its section label."""
    text = _BULLET.sub("", normalize_whitespace(quote or "")).strip()
    if len(text) < 3:
        return EvidenceTier.NONE
    if _LIST_PREFIX.match(text):
        return EvidenceTier.MENTION_ONLY
    words = text.split()
    has_work_action = bool(_WORK_ACTION.search(text))
    has_limited_action = bool(_LIMITED_ACTION.search(text))
    has_outcome = bool(_OUTCOME_OR_SCOPE.search(text))
    if has_work_action and (len(words) >= 7 or has_outcome):
        return EvidenceTier.DEMONSTRATED
    if has_outcome and len(words) >= 6:
        return EvidenceTier.SPECIFIC_LIMITED
    if has_limited_action and len(words) >= 5:
        return EvidenceTier.SPECIFIC_LIMITED
    if has_work_action or has_outcome:
        return EvidenceTier.SPECIFIC_LIMITED
    return EvidenceTier.MENTION_ONLY


def resolve_evidence_tier(
    quotes: list[str], *, llm_tier: EvidenceTier | None = None
) -> EvidenceTier:
    """Take the strongest deterministic quote tier; LLM may only downgrade non-concrete tiers.

    Deterministic content cues are authoritative so a Skills-list mention cannot be
    promoted to demonstrated work and a concrete project in a collapsed single-section
    extraction is not penalized for its section label.
    """
    detected = max(
        (infer_evidence_tier(quote) for quote in quotes),
        default=EvidenceTier.NONE,
        key=lambda tier: _TIER_RANK[tier],
    )
    if llm_tier is None or llm_tier == EvidenceTier.NONE:
        return detected
    if _TIER_RANK[llm_tier] < _TIER_RANK[detected] and detected != EvidenceTier.DEMONSTRATED:
        return llm_tier
    return detected

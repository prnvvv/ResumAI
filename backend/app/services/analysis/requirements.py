from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.schemas.analysis_schema import RequirementType
from app.services.analysis.evidence import normalize_token, normalize_whitespace

_MAX_REQUIREMENTS = 18
_MIN_REQUIREMENT_CHARS = 12
_MAX_REQUIREMENT_CHARS = 320

_REQUIRED_CUES = re.compile(
    r"\b(?:must|required|requirement|minimum|at least|mandatory|essential|"
    r"proficient|proficiency|expertise|strong|experience with|experience in|"
    r"years of|responsible for|you will|we need|looking for|hands-on|"
    r"ability to|solid|deep|demonstrated)\b",
    re.IGNORECASE,
)
_PREFERRED_CUES = re.compile(
    r"\b(?:preferred|nice to have|bonus|plus|ideal|familiarity|exposure|"
    r"understanding of|optional|even better|advantage|appreciated|"
    r"would be great|not required)\b",
    re.IGNORECASE,
)
_BULLET_OR_NUMBER = re.compile(r"^\s*(?:[-•*▪◦–—]|\d{1,2}[.)])\s+")  # noqa: RUF001
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
_NOISE = re.compile(
    r"^(?:about (?:us|the (?:company|role|team))|who we are|our (?:company|team|culture)|"
    r"benefits|perks|compensation|salary|equal opportunity|eeo|diversity|"
    r"how to apply|apply now|contact us|location|remote|full[- ]time|part[- ]time|"
    r"job description|role summary|responsibilities|qualifications|requirements|"
    r"what you(?:'ll| will) (?:do|get)|what we(?:'re| are) looking for)\s*:?\s*$",
    re.IGNORECASE,
)
_ACRONYM = re.compile(r"\b[A-Z][A-Z0-9+#.]{1,6}\b")
_QUOTED_TERM = re.compile(r"['\"]([A-Za-z0-9+#./ -]{2,40})['\"]")
_KNOWN_TECH = frozenset(
    {
        "python",
        "java",
        "javascript",
        "typescript",
        "react",
        "angular",
        "vue",
        "node.js",
        "nodejs",
        "express",
        "fastapi",
        "django",
        "flask",
        "spring",
        "go",
        "golang",
        "rust",
        "c++",
        "c#",
        "ruby",
        "php",
        "swift",
        "kotlin",
        "sql",
        "postgresql",
        "postgres",
        "mysql",
        "mongodb",
        "redis",
        "sqlite",
        "oracle",
        "dynamodb",
        "elasticsearch",
        "snowflake",
        "spark",
        "kafka",
        "airflow",
        "pandas",
        "numpy",
        "pytorch",
        "tensorflow",
        "scikit-learn",
        "machine learning",
        "deep learning",
        "nlp",
        "data science",
        "data engineering",
        "aws",
        "azure",
        "gcp",
        "docker",
        "kubernetes",
        "terraform",
        "ansible",
        "jenkins",
        "github actions",
        "ci/cd",
        "linux",
        "git",
        "graphql",
        "rest",
        "restful",
        "microservices",
        "system design",
        "distributed systems",
        "frontend",
        "backend",
        "full-stack",
        "devops",
        "cloud",
        "security",
        "testing",
        "unit testing",
        "pytest",
        "agile",
        "scrum",
        "tableau",
        "power bi",
        "excel",
        "figma",
        "etl",
        "llm",
        "rag",
    }
)
_SENIORITY_LEVELS = (
    ("principal", 12.0),
    ("staff", 10.0),
    ("lead", 8.0),
    ("senior", 6.0),
    ("mid-level", 3.0),
    ("junior", 1.0),
    ("entry-level", 0.5),
    ("intern", 0.0),
    ("fresher", 0.0),
    ("student", 0.0),
)
_YEARS_PATTERN = re.compile(
    r"\b(?:at least|minimum of|over|more than)?\s*(\d{1,2})\s*\+?\s*(?:to\s*\d{1,2}\s*)?years?\b",
    re.IGNORECASE,
)


@dataclass(slots=True)
class Requirement:
    requirement_id: str
    text: str
    requirement_type: RequirementType
    keywords: list[str] = field(default_factory=list)


@dataclass(slots=True)
class SenioritySignal:
    level: str | None
    min_years: float | None
    source: str


def _extract_keywords(text: str) -> list[str]:
    lowered = text.lower()
    found: list[str] = []
    for term in sorted(_KNOWN_TECH, key=len, reverse=True):
        pattern = (
            rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])"
            if term[-1].isalnum()
            else re.escape(term)
        )
        if re.search(pattern, lowered) and term not in found:
            found.append(term)
    for match in _ACRONYM.finditer(text):
        token = match.group(0).lower().rstrip(".")
        if token not in found and len(token) >= 2:
            found.append(token)
    for match in _QUOTED_TERM.finditer(text):
        token = normalize_whitespace(match.group(1)).lower()
        if len(token) >= 3 and token not in found:
            found.append(token)
    return found[:12]


_SKILL_LIST_LEAD = re.compile(
    r"^(?:required|preferred|must have|minimum|must|skills?|technologies|tools?|"
    r"proficient in|experience with|strong)\s*:?\s*",
    re.IGNORECASE,
)


def _split_skill_list(sentence: str) -> list[str]:
    """Split a comma-separated list of skills into one requirement per item.

    Only fires when the sentence has several comma-separated parts containing known
    technical terms; prose requirements stay intact to avoid over-fragmentation.
    """
    if "," not in sentence or len(_extract_keywords(sentence)) < 3:
        return [sentence]
    parts = [normalize_whitespace(part.strip(" :;,-.")) for part in sentence.split(",")]
    parts = [_SKILL_LIST_LEAD.sub("", part).strip() for part in parts]
    parts = [
        part
        for part in parts
        if 2 <= len(part) <= _MAX_REQUIREMENT_CHARS and not _NOISE.match(part)
    ]
    unique = list(dict.fromkeys(parts))
    if len(unique) < 3 or sum(1 for part in unique if _extract_keywords(part)) < 3:
        return [sentence]
    return unique[:8]


def decompose_requirements(
    job_description: str | None,
    *,
    target_role: str | None = None,
    additional_context: str | None = None,
) -> list[Requirement]:
    """Deterministically split a JD into bounded, classified requirements.

    This decomposes text only; it does not judge candidate ability or assign scores.
    ``target_role`` is context for prompting and seniority checks, not a requirement:
    a bare job title has no verifiable skills to match against the resume.
    """
    sources = [job_description or ""]
    if additional_context:
        sources.append(additional_context)
    combined = "\n".join(source for source in sources if source.strip())
    if not combined.strip():
        return []

    candidates: list[str] = []
    for raw_line in combined.splitlines():
        is_listed = bool(_BULLET_OR_NUMBER.match(raw_line))
        line = normalize_whitespace(_BULLET_OR_NUMBER.sub("", raw_line))
        if len(line) < _MIN_REQUIREMENT_CHARS or _NOISE.match(line):
            continue
        for part in _SENTENCE_SPLIT.split(line):
            sentence = normalize_whitespace(part.strip(" :;,-"))
            if not (_MIN_REQUIREMENT_CHARS <= len(sentence) <= _MAX_REQUIREMENT_CHARS):
                continue
            if _NOISE.match(sentence):
                continue
            # Skip standalone short headings/titles such as "Senior Backend Engineer".
            if (
                not is_listed
                and len(sentence.split()) < 4
                and not _REQUIRED_CUES.search(sentence)
                and not _PREFERRED_CUES.search(sentence)
            ):
                continue
            candidates.append(sentence)

    requirements: list[Requirement] = []
    seen: set[str] = set()
    for sentence in candidates:
        preferred = bool(_PREFERRED_CUES.search(sentence))
        required = bool(_REQUIRED_CUES.search(sentence))
        req_type = (
            RequirementType.PREFERRED if preferred and not required else RequirementType.REQUIRED
        )
        for item in _split_skill_list(sentence):
            key = normalize_token(item)[:80]
            if not key or key in seen:
                continue
            seen.add(key)
            requirements.append(
                Requirement(
                    requirement_id=f"REQ-{len(requirements) + 1:03d}",
                    text=item,
                    requirement_type=req_type,
                    keywords=_extract_keywords(item),
                )
            )
            if len(requirements) >= _MAX_REQUIREMENTS:
                return requirements
    return requirements


def extract_jd_keywords(job_description: str, requirements: list[Requirement]) -> list[str]:
    """Return distinct JD terms, including residual terms not consumed by requirements."""
    keywords: list[str] = []
    covered = " ".join(requirement.text.lower() for requirement in requirements)
    for term in _extract_keywords(job_description):
        if term not in keywords:
            keywords.append(term)
    for term in _extract_keywords(covered):
        if term not in keywords:
            keywords.append(term)
    return keywords[:40]


def detect_seniority(text: str, *, source: str) -> SenioritySignal:
    """Detect explicit experience-level cues from a JD or resume (never infers ability)."""
    if not text.strip():
        return SenioritySignal(level=None, min_years=None, source=source)
    years = [float(match.group(1)) for match in _YEARS_PATTERN.finditer(text)]
    min_years = max(years) if years else None
    lowered = text.lower()
    level: str | None = None
    for keyword, _ in _SENIORITY_LEVELS:
        if re.search(rf"\b{re.escape(keyword)}\b", lowered):
            level = keyword
            break
    return SenioritySignal(level=level, min_years=min_years, source=source)


def estimate_resume_years(features_date_ranges: list[str]) -> float | None:
    """Conservative span estimate from explicit date ranges (upper-bound years)."""
    if not features_date_ranges:
        return None
    year_pairs: list[tuple[int, int]] = []
    for entry in features_date_ranges:
        years = [int(value) for value in re.findall(r"\b((?:19|20)\d{2})\b", entry)]
        if len(years) >= 2:
            year_pairs.append((years[0], years[1]))
        elif len(years) == 1 and re.search(r"present|current|now", entry, re.IGNORECASE):
            from datetime import UTC, datetime

            year_pairs.append((years[0], datetime.now(UTC).year))
    if not year_pairs:
        return None
    return round(max(end - start for start, end in year_pairs), 1)

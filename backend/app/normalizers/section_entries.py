from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class LineFeature:
    """Layout/format metadata aligned with a normalized section line."""

    text: str
    page_number: int | None = None
    bbox: tuple[float, float, float, float] | None = None
    column_index: int | None = None
    style: str | None = None
    is_bold: bool = False
    font_size: float | None = None


@dataclass(slots=True)
class _EntryLine:
    text: str
    raw_text: str
    page_number: int | None = None
    bbox: tuple[float, float, float, float] | None = None
    column_index: int | None = None
    is_bold: bool = False
    font_size: float | None = None
    side_texts: list[str] = field(default_factory=list)

    @property
    def full_text(self) -> str:
        parts = [self.text, *self.side_texts]
        return " | ".join(part for part in parts if part.strip())

    @property
    def all_raw_text(self) -> str:
        return "\n".join(part for part in [self.text, *self.side_texts] if part.strip())


_MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
    r"aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
_DATE_TOKEN = (
    rf"(?:{_MONTH}\s*\.?\s*(?<!\d)(?:19|20)\d{{2}}(?!\d)"
    rf"|(?<!\d)(?:19|20)\d{{2}}(?!\d))"
)
_END_TOKEN = rf"(?:{_DATE_TOKEN}|present|current|ongoing|now)"
_DATE_RANGE_RE = re.compile(
    rf"(?P<start>{_DATE_TOKEN})\s*(?:-|\u2013|\u2014|to|through)\s*(?P<end>{_END_TOKEN})",
    re.IGNORECASE,
)
_SHORT_DATE_RANGE_RE = re.compile(
    rf"(?P<start>{_DATE_TOKEN})\s*(?:-|\u2013|\u2014|to|through)\s*(?P<end>(?<!\d)\d{{2}})\b",
    re.IGNORECASE,
)
_SINGLE_DATE_RE = re.compile(_DATE_TOKEN, re.IGNORECASE)
_PAREN_RE = re.compile(r"\([^)]*\)|\[[^\]]*\]")
_PROFILE_LINK_RE = re.compile(
    r"(?:https?://[^\s,;)]+|(?<![\w.@])(?:github|linkedin|leetcode)\.com/[^\s,;)]+)",
    re.IGNORECASE,
)
_NUMBERED_ENTRY_RE = re.compile(r"^\s*(?P<number>\d+)[.)]\s+")
_DASH_BULLET_RE = re.compile(r"^\s*(?:[-\u2013\u2014•*●○▪▫](?:\s+|$)|[a-z][.)]\s+)", re.IGNORECASE)
_BULLET_RE = re.compile(
    r"^\s*(?:[-\u2013\u2014•*●○▪▫](?:\s+|$)|(?:\d+|[a-z])[.)]\s+)",
    re.IGNORECASE,
)
_URL_RE = re.compile(r"https?://[^\s,;)]+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE_CANDIDATE_RE = re.compile(r"(?:\+?\d[\d\s().-]{6,}\d)")
_GPA_RE = re.compile(r"(?:gpa|cgpa)\s*[:\-]?\s*(\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?)", re.I)
_DEGREE_RE = re.compile(
    r"(?:\b(?:"
    r"(?:b|m)\.\s?(?:s|a|e|tech|sc|eng|com|ca|ed)\b\.?|"
    r"(?:b|m)\.?(?:tech|sc|ca|ba)\b|"
    r"ph\.?\s?d\b|doctor(?:ate)?|"
    r"bachelor(?:'s)?|master(?:'s)?|associate(?:'s)?|"
    r"higher\s+secondary|senior\s+secondary|intermediate|"
    r"diploma|"
    r"class\s+(?:xii|x|12|10)\b|bba|mba|bca|mca"
    r"))|(?<![A-Za-z])(?-i:BS|BA|BSc|BSC|BE|MS|MA|MSc|MSC|ME|BTech|MTech|BBA|MBA|BCA|MCA)(?![A-Za-z])",
    re.IGNORECASE,
)
_INSTITUTION_RE = re.compile(
    r"\b(?:university|college|institute|institut|school|academy|polytechnic|"
    r"iit|nit|iiit|vit|bits|srm|mit|manipal|amrita)\b",
    re.IGNORECASE,
)
_ROLE_RE = re.compile(
    r"\b(?:engineer|developer|programmer|intern|manager|analyst|designer|lead|consultant|"
    r"specialist|officer|coordinator|assistant|director|founder|co-founder|scientist|architect|"
    r"president|vice president|head|member|researcher|associate|executive|technician|editor|"
    r"mentor|volunteer|contributor|chair|secretary|treasurer|representative|captain|"
    r"trainee|apprentice|undergrad|undergraduate|student)\b",
    re.IGNORECASE,
)
_INTERNSHIP_RE = re.compile(
    r"\b(?:intern(?:ship)?|trainee|apprentice|co-?op|summer\s+analyst)\b",
    re.IGNORECASE,
)
_LEADERSHIP_RE = re.compile(
    r"\b(?:president|vice[- ]president|chair(?:person|man)?|secretary|treasurer|captain|"
    r"lead|leader|head|director|coordinator|representative|member|founder|co-?founder|"
    r"organizer|organiser|convener|governor|senator)\b",
    re.IGNORECASE,
)
_LOCATION_WORDS = frozenset({"remote", "hybrid", "onsite", "on-site", "on site", "virtual", "in-person"})
_TECH_KEYWORDS: tuple[str, ...] = (
    "Python",
    "Java",
    "JavaScript",
    "TypeScript",
    "C++",
    "C#",
    "C",
    "Go",
    "Rust",
    "Ruby",
    "PHP",
    "Swift",
    "Kotlin",
    "Scala",
    "R",
    "MATLAB",
    "SQL",
    "HTML",
    "CSS",
    "React",
    "React Native",
    "Angular",
    "Vue",
    "Next.js",
    "Node.js",
    "Express",
    "FastAPI",
    "Flask",
    "Django",
    "Spring",
    "Spring Boot",
    "Tailwind",
    "Bootstrap",
    "Redux",
    "GraphQL",
    "REST",
    "PostgreSQL",
    "MySQL",
    "SQLite",
    "MongoDB",
    "Redis",
    "DynamoDB",
    "Firebase",
    "Supabase",
    "Docker",
    "Kubernetes",
    "AWS",
    "Azure",
    "GCP",
    "Google Cloud",
    "Git",
    "GitHub",
    "GitLab",
    "Linux",
    "Bash",
    "Terraform",
    "Ansible",
    "Jenkins",
    "CI/CD",
    "PyTorch",
    "TensorFlow",
    "Keras",
    "scikit-learn",
    "Pandas",
    "NumPy",
    "OpenCV",
    "Spark",
    "Hadoop",
    "Kafka",
    "RabbitMQ",
    "Elasticsearch",
    "Prometheus",
    "Grafana",
    "Figma",
    "Jira",
    "Selenium",
    "Playwright",
    "Jest",
    "Vitest",
    "Pytest",
    "LangGraph",
    "LangChain",
    "LangFlow",
    "ChromaDB",
    "FAISS",
    "Groq",
    "n8n",
    "Hugging Face",
    "YOLO",
    "PowerBI",
    "Matplotlib",
    "LSTM",
    "BM25",
)
_TECH_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (
        tech,
        re.compile(
            rf"(?<![A-Za-z0-9+#.]){re.escape(tech)}(?![A-Za-z0-9+#])",
            re.IGNORECASE,
        ),
    )
    for tech in _TECH_KEYWORDS
)


def _normalize_line(line: str) -> str:
    return re.sub(r"\s+", " ", line).strip()


def _clean_lines(lines: list[str]) -> list[str]:
    return [_normalize_line(line) for line in lines if line and line.strip()]


def _vertical_overlap(first: tuple[float, float, float, float], second: tuple[float, float, float, float]) -> float:
    overlap = min(first[3], second[3]) - max(first[1], second[1])
    height = min(max(first[3] - first[1], 1.0), max(second[3] - second[1], 1.0))
    return overlap / height


def _build_entry_lines(
    lines: list[str],
    features: list[LineFeature] | None,
) -> list[_EntryLine]:
    records: list[_EntryLine] = []
    for index, raw_line in enumerate(lines):
        text = _normalize_line(raw_line) if raw_line else ""
        if not text:
            continue
        feature = features[index] if features is not None and index < len(features) else None
        records.append(
            _EntryLine(
                text=text,
                raw_text=text,
                page_number=feature.page_number if feature is not None else None,
                bbox=feature.bbox if feature is not None else None,
                column_index=feature.column_index if feature is not None else None,
                is_bold=feature.is_bold if feature is not None else False,
                font_size=feature.font_size if feature is not None else None,
            )
        )
    if not any(record.bbox is not None for record in records):
        return records
    consumed: set[int] = set()
    for left_index, left in enumerate(records):
        if left_index in consumed or left.bbox is None:
            continue
        best_right: tuple[float, int, _EntryLine] | None = None
        for right_index, right in enumerate(records):
            if (
                right_index == left_index
                or right_index in consumed
                or right.bbox is None
                or right.page_number != left.page_number
            ):
                continue
            if (
                left.column_index is not None
                and right.column_index is not None
                and left.column_index != right.column_index
            ):
                continue
            gap = right.bbox[0] - left.bbox[2]
            if gap < 8.0:
                continue
            left_height = max(left.bbox[3] - left.bbox[1], 1.0)
            right_height = max(right.bbox[3] - right.bbox[1], 1.0)
            if min(left_height, right_height) / max(left_height, right_height) < 0.55:
                continue
            if _vertical_overlap(left.bbox, right.bbox) < 0.45:
                continue
            # Right-side metadata/annotations are usually much shorter than the
            # primary line or clearly separated by a large horizontal gap.
            if best_right is None or gap < best_right[0]:
                best_right = (gap, right_index, right)
        if best_right is not None:
            _, right_index, right = best_right
            consumed.add(right_index)
            left.side_texts.extend([right.text, *right.side_texts])
    return [record for index, record in enumerate(records) if index not in consumed]



def _is_bullet(line: str) -> bool:
    return bool(_BULLET_RE.match(line))


def _strip_bullet(line: str) -> str:
    return _BULLET_RE.sub("", line, count=1).strip()


def _find_phones(text: str) -> list[str]:
    """Return phone-like substrings while rejecting dates and year ranges."""
    phones: list[str] = []
    for line in text.splitlines() or [text]:
        for match in _PHONE_CANDIDATE_RE.finditer(line):
            candidate = match.group(0).strip(" .-")
            if _DATE_RANGE_RE.search(candidate):
                continue
            digits = re.sub(r"\D", "", candidate)
            if 7 <= len(digits) <= 15:
                phones.append(candidate)
    return phones


def has_contact_details(text: str) -> bool:
    """Return whether a line contains email, phone, URL, or profile-link signals."""
    return bool(
        _EMAIL_RE.search(text)
        or _URL_RE.search(text)
        or _find_phones(text)
        or re.search(r"\b(?:linkedin|github|leetcode)\.com\b", text, re.IGNORECASE)
    )


def _dates_in(text: str) -> tuple[str | None, str | None]:
    range_match = _DATE_RANGE_RE.search(text)
    if range_match:
        return range_match.group("start").strip(), range_match.group("end").strip()
    short_match = _SHORT_DATE_RANGE_RE.search(text)
    if short_match:
        start = short_match.group("start").strip()
        year_match = re.search(r"(?:19|20)\d{2}", start)
        prefix = year_match.group(0)[:2] if year_match else "20"
        end = f"{prefix}{short_match.group('end')}"
        return start, end
    singles = _SINGLE_DATE_RE.findall(text)
    if len(singles) >= 2:
        return singles[0].strip(), singles[1].strip()
    if len(singles) == 1:
        return None, singles[0].strip()
    return None, None


def _date_text_in(text: str) -> str | None:
    """Return the original date token/range substring for display metadata."""
    for pattern in (_DATE_RANGE_RE, _SHORT_DATE_RANGE_RE, _SINGLE_DATE_RE):
        match = pattern.search(text)
        if match:
            return re.sub(r"\s+", " ", match.group(0)).strip(" ,;|\u2013\u2014-")
    return None


def _line_has_date(text: str) -> bool:
    return bool(
        _DATE_RANGE_RE.search(text)
        or _SHORT_DATE_RANGE_RE.search(text)
        or _SINGLE_DATE_RE.search(text)
    )


def _strip_dates(text: str) -> str:
    cleaned = _DATE_RANGE_RE.sub(" ", text)
    cleaned = _SHORT_DATE_RANGE_RE.sub(" ", cleaned)
    cleaned = _SINGLE_DATE_RE.sub(" ", cleaned)
    # Remove only empty/date-only bracket shells left behind by date removal.
    # Descriptive parentheticals such as "(Patent No: ...)" or "(VIT)" are data.
    cleaned = re.sub(r"[\(\[\{]\s*[-\u2013\u2014|,;:/]*\s*[\)\]\}]", " ", cleaned)
    cleaned = re.sub(r"\s*[-\u2013\u2014|,]\s*$", "", cleaned.strip())
    return re.sub(r"\s+", " ", cleaned).strip(" -\u2013\u2014|,;")


def _extract_technologies(text: str) -> list[str]:
    matches: list[tuple[int, int, str]] = []
    for tech, pattern in _TECH_PATTERNS:
        found = pattern.search(text)
        if found:
            matches.append((found.start(), found.end(), tech))
    # Prefer longer names when matches overlap (for example "React Native" over "React").
    matches.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    seen: set[str] = set()
    result: list[str] = []
    last_end = -1
    for start, end, tech in matches:
        if start < last_end:
            continue
        key = tech.lower()
        if key not in seen:
            seen.add(key)
            result.append(tech)
            last_end = end
    return result


def _split_segments(text: str) -> list[str]:
    parts = [
        part.strip(" -\u2013\u2014,;")
        for part in re.split(r"\s*[|•]\s*|\s+[-\u2013\u2014]\s+", text)
    ]
    parts = [part for part in parts if part]
    if len(parts) == 1 and "," in text:
        comma_parts = [part.strip() for part in text.split(",") if part.strip()]
        if 2 <= len(comma_parts) <= 4:
            parts = comma_parts
    return parts


def _looks_like_role(text: str) -> bool:
    return bool(_ROLE_RE.search(text))


def _looks_like_org(text: str) -> bool:
    stripped = text.strip()
    if not stripped or stripped[:1].islower():
        return False
    if stripped.endswith(".") and not re.search(
        r"\b(?:inc|ltd|co|corp|llc|plc)\.$", stripped, re.IGNORECASE
    ):
        return False
    return bool(
        re.search(
            r"\b(?:company|corp(?:oration)?|inc|llc|ltd|limited|technologies|technology|labs?|"
            r"solutions|systems|services|bank|capital|ventures|studio|group|university|college|"
            r"institute|foundation|analytics|engines|consulting|software|media|network|health|"
            r"club|society|association|chapter|council|committee)\b",
            text,
            re.IGNORECASE,
        )
    )


def _parse_header(header: str) -> tuple[str | None, str | None, str | None]:
    """Return (organization, role, location) from a likely entry header."""
    clean = _strip_dates(_strip_bullet(header))
    if not clean:
        return None, None, None
    at_match = re.match(r"^(?P<role>.+?)\s+(?:at|@)\s+(?P<org>.+)$", clean, re.IGNORECASE)
    if at_match:
        return at_match.group("org").strip(), at_match.group("role").strip(), None
    parts = _split_segments(clean)
    location: str | None = None
    if len(parts) >= 3:
        if _looks_like_org(parts[0]) and not _looks_like_role(parts[0]):
            candidate = ", ".join(parts[1:]).strip(" ,;|")
            if _looks_like_location_remainder(candidate):
                org, extracted = _split_org_location(clean)
                return org, None, extracted or candidate
        if _looks_like_role(parts[0]) and not _looks_like_org(parts[0]):
            candidate = ", ".join(parts[2:]).strip(" ,;|")
            if _looks_like_location_remainder(candidate):
                location = candidate
                parts = parts[:2]
            else:
                parts = parts[:2] if not _looks_like_org(parts[2]) else parts
                if len(parts) >= 3:
                    org, extracted_location = _split_org_location(parts[1])
                    return org, parts[0], location or extracted_location
                return parts[1], parts[0], location
    if len(parts) >= 3:
        location = (
            parts[-1]
            if not _looks_like_role(parts[-1])
            and not _looks_like_org(parts[-1])
            and _looks_like_location_remainder(parts[-1])
            else None
        )
        parts = parts[:-1] if location else parts
    if len(parts) >= 2:
        first, second = parts[0], parts[1]
        first_role, second_role = _looks_like_role(first), _looks_like_role(second)
        first_org, second_org = _looks_like_org(first), _looks_like_org(second)
        if first_role and not second_role:
            org, role = second, first
        elif (second_role and not first_role) or (first_org and not second_org):
            org, role = first, second
        elif second_org and not first_org:
            org, role = second, first
        else:
            org, role = second, first
        org, extracted_location = _split_org_location(org)
        return org, role, location or extracted_location
    if _looks_like_role(clean) and not _looks_like_org(clean):
        return None, clean, location
    if _looks_like_org(clean) and not _looks_like_role(clean):
        org, extracted_location = _split_org_location(clean)
        return org, None, location or extracted_location
    return None, clean, location


def _split_org_location(org: str) -> tuple[str, str | None]:
    """Split a trailing location from an organization such as 'Acme Technologies, Pune, India'."""
    if "," not in org:
        return org, None
    pieces = [piece.strip() for piece in org.split(",") if piece.strip()]
    if len(pieces) < 2 or not _looks_like_org(pieces[0]):
        return org, None
    candidate = ", ".join(pieces[1:])
    words = candidate.replace(",", " ").split()
    if not 1 <= len(words) <= 4:
        return org, None
    if any(_looks_like_org(word) or _looks_like_role(word) for word in words):
        return org, None
    if any(len(word) > 1 and word.isupper() for word in words):
        return org, None
    if any(character.isdigit() for character in candidate):
        return org, None
    return pieces[0], candidate


_LOCATION_REJECT_RE = re.compile(
    r"\b(?:gpa|cgpa|score|percentage|percent|graduated|graduation|grad\.?|coursework|"
    r"relevant|degree|bachelor|master|doctor|diploma|higher\s+secondary|senior\s+secondary|"
    r"expected|present|current|ongoing|intern|internship|trainee|engineer|developer|"
    r"analyst|manager|lead|president|member|secretary|treasurer|coordinator|director|"
    r"founder|assistant|associate|consultant|specialist|officer|club|society|association|"
    r"university|college|institute|school|academy|inc|llc|ltd|limited|corp|corporation|"
    r"technologies|solutions|systems)\b",
    re.IGNORECASE,
)


def _looks_like_location_remainder(text: str) -> bool:
    """Return whether text left after stripping dates/roles looks like a location."""
    cleaned = text.strip(" ,;:|\u2013\u2014-.")
    if not cleaned or any(character.isdigit() for character in cleaned):
        return False
    if _LOCATION_REJECT_RE.search(cleaned) or has_contact_details(cleaned):
        return False
    if _DEGREE_RE.search(cleaned) or _INSTITUTION_RE.search(cleaned):
        return False
    if cleaned.lower() in _LOCATION_WORDS:
        return True
    words = [word.strip(".,'") for word in cleaned.split() if word.strip(".,'")]
    if not 1 <= len(words) <= 5:
        return False
    if "," in cleaned:
        return True
    return all(
        word[:1].isupper() or word.isupper() or word.lower() in {"of", "on", "the", "de", "la"}
        for word in words
    )


def _location_from_metadata_text(text: str) -> str | None:
    """Extract a location from a date/location metadata line such as 'May 2025 | Chennai, India'."""
    remainder = _strip_dates(_strip_bullet(text))
    if not remainder:
        return None
    for piece in re.split(r"\s*[|;•]\s*", remainder):
        candidate = piece.strip(" ,;:|\u2013\u2014-.")
        if not candidate:
            continue
        if _looks_like_location_remainder(candidate):
            return candidate
    return None


def _line_is_pure_experience_metadata(text: str) -> bool:
    """Detect standalone role/date/location annotation lines (never new entries)."""
    stripped = _strip_bullet(text).strip()
    if not stripped or not _line_has_date(stripped):
        return False
    remainder = _strip_dates(stripped).strip(" ,;:|\u2013\u2014-")
    if not remainder:
        return True
    if _looks_like_location_remainder(remainder):
        return True
    pieces = [piece.strip() for piece in re.split(r"\s*\|\s*", remainder) if piece.strip()]
    if len(pieces) == 1:
        role_matches = list(_ROLE_RE.finditer(remainder))
        role_at_end = bool(
            role_matches and len(remainder) - role_matches[-1].end() <= 4
        )
        return bool(
            "," not in remainder
            and _looks_like_role(remainder)
            and (not _looks_like_org(remainder) or role_at_end)
        )
    return all(
        _looks_like_location_remainder(piece)
        or (
            _looks_like_role(piece)
            and not _looks_like_org(piece)
            and len(piece.split()) <= 6
        )
        for piece in pieces
    )


def _experience_metadata_parts(text: str) -> tuple[str | None, str | None]:
    """Return (role, location) from a pure metadata annotation line."""
    stripped = _strip_bullet(text).strip()
    remainder = _strip_dates(stripped).strip(" ,;:|\u2013\u2014-")
    if not remainder:
        return None, None
    location = _location_from_metadata_text(stripped)
    if location is not None:
        # Also keep an explicit role if the annotation is "Role | City, Country".
        if "|" in remainder:
            for piece in remainder.split("|"):
                candidate = piece.strip(" ,;:-\u2013\u2014")
                if (
                    candidate
                    and candidate != location
                    and _looks_like_role(candidate)
                    and not _looks_like_org(candidate)
                    and len(candidate.split()) <= 6
                ):
                    return candidate, location
        return None, location
    role_matches = list(_ROLE_RE.finditer(remainder))
    role_at_end = bool(
        role_matches and len(remainder) - role_matches[-1].end() <= 4
    )
    if (
        _looks_like_role(remainder)
        and (not _looks_like_org(remainder) or role_at_end)
        and len(remainder.split()) <= 8
        and not any(marker in remainder for marker in (";",))
    ):
        return remainder, None
    return None, None


def _experience_entry_type(
    role: str | None,
    organization: str | None,
    description: list[str],
) -> str:
    role_text = role or ""
    if _INTERNSHIP_RE.search(role_text):
        return "internship"
    if _LEADERSHIP_RE.search(role_text):
        return "leadership"
    org_text = organization or ""
    if re.search(
        r"\b(?:club|society|association|chapter|council|committee|student\s+body)\b",
        org_text,
        re.IGNORECASE,
    ):
        return "leadership"
    combined = " ".join(part for part in [role_text, *description] if part)
    if _INTERNSHIP_RE.search(combined):
        return "internship"
    if _LEADERSHIP_RE.search(combined):
        return "leadership"
    return "employment"


def _raw_date_display(text: str, start_date: str | None, end_date: str | None) -> str | None:
    raw = _date_text_in(text)
    if raw:
        return raw
    if start_date and end_date:
        return f"{start_date} \u2013 {end_date}"
    return end_date or start_date


def _is_dash_bullet(line: str) -> bool:
    return bool(_DASH_BULLET_RE.match(line))


def _is_numbered_entry(line: str) -> bool:
    return bool(_NUMBERED_ENTRY_RE.match(line))


def _raw_group(group: list[Any]) -> str:
    return "\n".join(record.all_raw_text for record in group if record.all_raw_text.strip())


def _full_text_group(group: list[Any]) -> str:
    return "\n".join(record.full_text for record in group if record.full_text.strip())


def _group_experience(lines: list[Any]) -> list[list[Any]]:
    groups: list[list[Any]] = []
    current: list[Any] = []
    for line in lines:
        full = line.full_text
        text = line.text.strip()
        cleaned = _strip_bullet(text)
        dash_bullet = _is_dash_bullet(text)
        metadata = _line_is_pure_experience_metadata(full)
        if metadata and current:
            current.append(line)
            continue
        numbered = _is_numbered_entry(text) and not cleaned.endswith((".", "!", "?"))
        start = bool(
            _DATE_RANGE_RE.search(full)
            or _SHORT_DATE_RANGE_RE.search(full)
            or _SINGLE_DATE_RE.search(full)
        )
        sentence_like = cleaned.endswith((".", "!", "?")) and not re.search(
            r"\b(?:inc|ltd|co|corp|llc|plc)\.$", cleaned, re.IGNORECASE
        )
        pipe_header = bool(
            re.search(r"\s\|\s|\s+at\s+|@", text, re.IGNORECASE)
            and not sentence_like
        )
        header_like = bool(
            not dash_bullet
            and cleaned
            and not sentence_like
            and not metadata
            and (
                numbered
                or start
                or pipe_header
                or (
                    current
                    and any(_is_dash_bullet(item.text) for item in current)
                    and (
                        _looks_like_role(cleaned)
                        or _looks_like_org(cleaned)
                        or _looks_like_location_remainder(cleaned)
                    )
                )
            )
        )
        if header_like and current:
            groups.append(current)
            current = [line]
        elif not current:
            current = [line]
        else:
            current.append(line)
    if current:
        groups.append(current)
    return groups


def _experience_entries(lines: list[Any], confidence: float) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for group in _group_experience(lines):
        header = group[0]
        header_full = header.full_text
        rest = group[1:]
        organization, role, location = _parse_header(header_full)
        metadata_role: str | None = None
        metadata_location: str | None = None
        description_lines: list[str] = []
        date_source = header_full
        for line in rest:
            if _line_is_pure_experience_metadata(line.full_text):
                line_role, line_location = _experience_metadata_parts(line.full_text)
                metadata_role = metadata_role or line_role
                metadata_location = metadata_location or line_location
                if not _dates_in(date_source)[0] and not _dates_in(date_source)[1]:
                    date_source = line.full_text
                continue
            description_lines.append(_strip_bullet(line.text))
        role = role or metadata_role
        location = location or metadata_location
        start_date, end_date = _dates_in(date_source)
        if start_date is None and end_date is None:
            for line in group:
                start_date, end_date = _dates_in(line.full_text)
                if start_date or end_date:
                    date_source = line.full_text
                    break
        # Location embedded in an organization string (for example
        # "Acme Technologies, Pune, India") is handled by _parse_header.
        if location is None and organization:
            organization, extracted_location = _split_org_location(organization)
            location = extracted_location
        if (
            organization
            and _looks_like_role(organization)
            and not _looks_like_org(organization)
            and role is None
        ):
            role, organization = organization, None
        if not description_lines and header.text.strip():
            fallback = _strip_dates(_strip_bullet(header.text))
            if fallback:
                description_lines = [fallback]
        all_text = _full_text_group(group)
        display_date = _raw_date_display(date_source, start_date, end_date)
        if display_date is None and date_source != header_full:
            display_date = _raw_date_display(header_full, start_date, end_date)
        entry_type = _experience_entry_type(role, organization, description_lines)
        entry_conf = min(confidence, 0.94 if start_date or end_date else 0.8)
        title = role or organization or _strip_bullet(header.text)
        entries.append(
            {
                "organization": organization,
                "role": role,
                "title": title,
                "location": location,
                "start_date": start_date,
                "end_date": end_date,
                "date": display_date,
                "entry_type": entry_type,
                "type": entry_type,
                "description": description_lines,
                "technologies": _extract_technologies(all_text),
                "raw_text": _raw_group(group),
                "confidence": round(entry_conf, 2),
            }
        )
    return entries


_EDUCATION_METADATA_RE = re.compile(
    r"^\s*(?:gpa|cgpa|grade|score|percentage|marks|graduated|graduation|"
    r"relevant\s+coursework|coursework|honou?rs?|distinction|thesis|"
    r"expected\s+graduation|duration|location)\b",
    re.IGNORECASE,
)


def _education_metadata_text(text: str) -> bool:
    stripped = _strip_bullet(text).strip()
    if not stripped:
        return False
    if _GPA_RE.search(stripped):
        return True
    if _DEGREE_RE.search(stripped):
        return False
    if _EDUCATION_METADATA_RE.match(stripped):
        return True
    if _line_has_date(stripped):
        remainder = _strip_dates(stripped).strip(" ,;:|\u2013\u2014-.")
        if not remainder or _looks_like_location_remainder(remainder):
            return True
    return False


def _education_group_kind(text: str) -> str:
    stripped = _strip_bullet(text).strip()
    degree_match = _DEGREE_RE.search(stripped)
    has_degree = bool(degree_match)
    has_institution = bool(_INSTITUTION_RE.search(stripped))
    if (
        has_degree
        and has_institution
        and degree_match is not None
        and degree_match.group(0).lower() in {"higher secondary", "senior secondary"}
        and re.search(r"\b(?:school|college|university|institute|academy)\b", stripped, re.I)
        and re.search(r"\b(?:school|college|university|institute|academy)\s*$", stripped, re.I)
    ):
        has_degree = False
    if _is_dash_bullet(text) or _is_numbered_entry(text):
        return "degree" if has_degree else "institution" if has_institution else "detail"
    if has_degree and has_institution:
        return "degree_institution"
    if has_degree:
        return "degree"
    if has_institution:
        return "institution"
    if _education_metadata_text(stripped):
        return "metadata"
    return "detail"


def _education_institution_and_location(text: str) -> tuple[str | None, str | None]:
    """Extract an institution and a trailing city/campus location without merging."""

    def clean_piece(piece: str) -> str:
        return piece.strip(" ,;:|\u2013\u2014-.")

    institution: str | None = None
    location: str | None = None
    stripped = _strip_dates(_strip_bullet(text))
    pipe_segments = [clean_piece(segment) for segment in re.split(r"\s*[|;•]\s*", stripped)]
    pipe_segments = [segment for segment in pipe_segments if segment]
    for segment_index, segment in enumerate(pipe_segments):
        if not _INSTITUTION_RE.search(segment):
            continue
        comma_pieces = [clean_piece(piece) for piece in segment.split(",")]
        comma_pieces = [piece for piece in comma_pieces if piece]
        inst_index = next(
            (
                index
                for index, piece in enumerate(comma_pieces)
                if _INSTITUTION_RE.search(piece)
            ),
            None,
        )
        if inst_index is not None:
            institution = comma_pieces[inst_index]
            trailing = [piece for piece in comma_pieces[inst_index + 1 :] if piece]
            if trailing:
                candidate = ", ".join(trailing)
                if _looks_like_location_remainder(candidate):
                    location = candidate
        else:
            institution = segment
        trailing_pieces = (
            comma_pieces[inst_index + 1 :] if inst_index is not None else []
        )
        for other in [*trailing_pieces, *pipe_segments[segment_index + 1 :]]:
            if location is not None:
                break
            candidate = clean_piece(other)
            if (
                candidate
                and not _GPA_RE.search(candidate)
                and _looks_like_location_remainder(candidate)
            ):
                location = candidate
        break
    return institution, location


def _education_degree_and_field(
    degree_text: str,
    institution: str | None,
    location: str | None,
) -> tuple[str | None, str | None]:
    cleaned = _strip_dates(_strip_bullet(degree_text))
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,;:|\u2013\u2014-")
    if not cleaned:
        return None, None
    if institution:
        base_institution = re.sub(r"\s*\([^)]*\)\s*$", "", institution).strip()
        for value in (institution, base_institution):
            if value:
                cleaned = re.sub(re.escape(value), " ", cleaned, flags=re.IGNORECASE)
    if location:
        cleaned = re.sub(re.escape(location), " ", cleaned, flags=re.IGNORECASE)
    # Prefer the segment containing the degree mark when a line also carries
    # metadata columns such as GPA, institution or dates.
    segments = [
        part.strip(" ,;:|\u2013\u2014-")
        for part in re.split(r"\s*[|•]\s*|\s{2,}", cleaned)
        if part.strip(" ,;:|\u2013\u2014-")
    ]
    degree_segment = next(
        (segment for segment in segments if _DEGREE_RE.search(segment)),
        None,
    )
    if degree_segment is not None:
        comma_parts = [
            part.strip(" ,;:|\u2013\u2014-") for part in degree_segment.split(",")
        ]
        containing = next(
            (part for part in comma_parts if _DEGREE_RE.search(part)),
            degree_segment,
        )
        cleaned = containing
        # Drop any trailing location-like comma fragment.
        if "," in cleaned:
            pieces = [piece.strip() for piece in cleaned.split(",") if piece.strip()]
            kept: list[str] = []
            for piece in pieces:
                if kept and _looks_like_location_remainder(piece):
                    continue
                if _DEGREE_RE.search(piece) or " in " in piece.lower() or not kept:
                    kept.append(piece)
            cleaned = ", ".join(kept)
    cleaned = re.sub(r"\s*\([^)]*\)", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,;:|\u2013\u2014-")
    degree_match = _DEGREE_RE.search(cleaned)
    if not degree_match:
        return None, None
    degree_text_only = cleaned[degree_match.start() :].strip(" ,;:|\u2013\u2014-")
    pieces = [
        part.strip(" ,;:|\u2013\u2014-")
        for part in re.split(r",|\||\bat\b", degree_text_only, maxsplit=1)
        if part.strip(" ,;:|\u2013\u2014-")
    ]
    degree_name = pieces[0] if pieces else degree_text_only
    field_of_study = pieces[1] if len(pieces) > 1 else None
    if " in " in degree_name:
        head, tail = degree_name.split(" in ", 1)
        degree_name, field_of_study = head.strip(), tail.strip() or field_of_study
    else:
        prefix_match = re.match(
            r"^((?:[bm]\.\s?(?:s|a|e|tech|sc|eng)|[bm]\.?(?:tech|sc|ca|ba)|"
            r"(?-i:BS|BA|BSc|BSC|BE|MS|MA|MSc|MSC|ME|BTech|MTech|BBA|MBA|BCA|MCA)|"
            r"ph\.?\s?d)\.?)\s+(.+)$",
            degree_name,
            re.IGNORECASE,
        )
        if prefix_match:
            degree_name = prefix_match.group(1)
            field_of_study = prefix_match.group(2).strip() or field_of_study
    return degree_name or None, field_of_study or None


def _education_location_in_lines(lines: list[Any]) -> str | None:
    for line in lines:
        for text in (line.text, *line.side_texts):
            if not text or not _line_has_date(text):
                continue
            location = _location_from_metadata_text(text)
            if location:
                return location
    for line in lines:
        for text in (line.text, *line.side_texts):
            remainder = _strip_dates(_strip_bullet(text))
            if not remainder or _GPA_RE.search(remainder):
                continue
            for piece in re.split(r"\s*[|;•]\s*", remainder):
                candidate = piece.strip(" ,;:|\u2013\u2014-.")
                if (
                    candidate
                    and _looks_like_location_remainder(candidate)
                    and not _INSTITUTION_RE.search(candidate)
                ):
                    return candidate
    return None


def _education_entries(lines: list[Any], confidence: float) -> list[dict[str, Any]]:
    groups: list[list[Any]] = []
    current: list[Any] = []
    for line in lines:
        full = line.full_text
        kind = _education_group_kind(line.text)
        current_has_degree = any(_DEGREE_RE.search(item.text) for item in current)
        current_has_institution = any(_INSTITUTION_RE.search(item.text) for item in current)
        if not current:
            current = [line]
            continue
        if kind in {"degree_institution", "degree"}:
            new_entry = current_has_degree and kind == "degree"
            if kind == "degree_institution":
                new_entry = current_has_degree or current_has_institution
            if new_entry:
                groups.append(current)
                current = [line]
            else:
                current.append(line)
        elif kind == "institution":
            if current_has_institution:
                groups.append(current)
                current = [line]
            elif current_has_degree or _education_metadata_text(full):
                current.append(line)
            else:
                groups.append(current)
                current = [line]
        elif kind in {"metadata", "detail"}:
            if _is_dash_bullet(line.text) or _is_numbered_entry(line.text):
                groups.append(current)
                current = [line]
            else:
                current.append(line)
        else:
            current.append(line)
    if current:
        groups.append(current)

    entries: list[dict[str, Any]] = []
    for group in groups:
        header = group[0]
        rest = group[1:]
        start_date, end_date = _dates_in(header.full_text)
        date_source_text = header.full_text
        if start_date is None and end_date is None:
            for line in rest:
                start_date, end_date = _dates_in(line.full_text)
                if start_date or end_date:
                    date_source_text = line.full_text
                    break
        all_text = _full_text_group(group)
        institution_name, institution_location = (None, None)
        for line in group:
            for candidate_text in (line.text, line.full_text):
                if not _INSTITUTION_RE.search(candidate_text):
                    continue
                extracted_name, extracted_location = _education_institution_and_location(
                    candidate_text
                )
                if extracted_name:
                    institution_name = extracted_name
                    institution_location = extracted_location
                    break
            if institution_name:
                break
        location = institution_location or _education_location_in_lines(group)
        degree_line = next(
            (line for line in group if _DEGREE_RE.search(line.text)),
            None,
        )
        degree_name: str | None = None
        field_of_study: str | None = None
        if degree_line is not None:
            degree_name, field_of_study = _education_degree_and_field(
                degree_line.text,
                institution_name,
                location,
            )
        gpa_match = _GPA_RE.search(all_text)
        score_match = re.search(
            r"\b(?:score|percentage|grade)\s*[:\-]?\s*(\d+(?:\.\d+)?\s*%?)",
            all_text,
            re.IGNORECASE,
        )
        coursework = next(
            (
                text.split(":", 1)[1].strip()
                for line in group
                for text in [line.full_text]
                if re.search(r"(?:relevant\s+)?coursework|relevant courses", text, re.IGNORECASE)
                and ":" in text
            ),
            None,
        )
        display_date = _raw_date_display(date_source_text, start_date, end_date)
        entries.append(
            {
                "institution": institution_name,
                "degree": degree_name,
                "field_of_study": field_of_study,
                "location": location,
                "start_date": start_date,
                "end_date": end_date,
                "graduation_date": end_date,
                "date": display_date,
                "gpa": gpa_match.group(1).strip() if gpa_match else None,
                "score": score_match.group(1).strip() if score_match else None,
                "relevant_coursework": coursework,
                "details": [
                    _strip_bullet(line.full_text).strip()
                    for line in rest
                    if line.full_text.strip()
                ],
                "raw_text": _raw_group(group),
                "confidence": round(
                    min(confidence, 0.93 if institution_name or degree_name else 0.78), 2
                ),
            }
        )
    return entries


_CERT_CONTINUATION_RE = re.compile(
    r"^\s*(?:credential|certification\s+(?:id|number|no\.?)|certificate\s+(?:id|number|no\.?)|"
    r"expiry|expires|expiration|valid\s+(?:until|through|till)|issued?|issue\s+date|"
    r"issuer|issued\s+by|url|link)\b",
    re.IGNORECASE,
)


def _group_certifications(lines: list[Any]) -> list[list[Any]]:
    groups: list[list[Any]] = []
    current: list[Any] = []
    for line in lines:
        clean = line.text.strip()
        if not clean:
            continue
        is_continuation = bool(
            current
            and (
                _CERT_CONTINUATION_RE.match(clean)
                or _URL_RE.fullmatch(clean)
                or (_SINGLE_DATE_RE.fullmatch(clean) and not _is_dash_bullet(clean))
            )
        )
        bullet = _is_dash_bullet(clean) or (_is_numbered_entry(clean) and line.is_bold)
        if bullet or not current or not is_continuation:
            if current and (bullet or not is_continuation):
                groups.append(current)
                current = [line]
            elif not current:
                current = [line]
            else:
                current.append(line)
        else:
            current.append(line)
    if current:
        groups.append(current)
    return groups


def _cert_parenthetical_issuer(text: str) -> tuple[str, str | None]:
    """Extract an organization in a trailing parenthetical such as '(Stanford)'."""
    match = re.search(r"\(([^()]{2,60})\)\s*$", text)
    if not match:
        return text, None
    content = match.group(1).strip()
    if re.search(r"\b(?:19|20)\d{2}\b", content):
        return text, None
    if any(character.isdigit() for character in content):
        return text, None
    stripped = text[: match.start()].strip()
    return stripped, content


def _certification_entries(lines: list[Any], confidence: float) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for group in _group_certifications(lines):
        header = group[0]
        all_text = _full_text_group(group)
        clean = _strip_bullet(header.text)
        if not clean:
            continue
        start_date, end_date = _dates_in(clean)
        issue_date: str | None = None
        expiry_date: str | None = None
        if re.search(r"\bexpir", clean, re.IGNORECASE):
            issue_date, expiry_date = start_date, end_date or start_date
        else:
            issue_date = start_date or end_date
            expiry_date = end_date if start_date else None
        issuer_from_continuation: str | None = None
        for continuation in group[1:]:
            text = continuation.full_text
            if re.search(r"\bexpir", text, re.IGNORECASE):
                _, continuation_expiry = _dates_in(text)
                if continuation_expiry:
                    expiry_date = continuation_expiry
            if re.search(r"\b(?:issued?\s+(?:on|in)|issue\s+date)\b", text, re.IGNORECASE):
                _, issued_date = _dates_in(text)
                if issued_date and not issue_date:
                    issue_date = issued_date
            issuer_match = re.search(
                r"^(?:issued?\s+by|issuer|issued?\s+from|provided\s+by)\s*:?\s*(.+)$",
                text.strip(),
                re.IGNORECASE,
            )
            if issuer_match:
                issuer_from_continuation = issuer_match.group(1).strip(" .;,")
        header_without_paren = re.sub(r"\([^)]*\)", " ", clean)
        base = _strip_dates(header_without_paren)
        segments = [
            part.strip()
            for part in re.split(r"\s*[|\u2013\u2014]\s*|\s+-\s+|\s+by\s+|\s+from\s+", base)
            if part.strip()
        ]
        if len(segments) == 1 and "," in base:
            segments = [part.strip() for part in base.split(",") if part.strip()]
        name = segments[0] if segments else base
        issuer = segments[1] if len(segments) > 1 else None
        if issuer is None:
            name, issuer = _cert_parenthetical_issuer(name)
        if issuer_from_continuation:
            issuer = issuer_from_continuation
        url_match = _URL_RE.search(all_text)
        id_match = re.search(
            r"(?:credential\s+(?:id|number|no\.?)|credential|"
            r"cert(?:ificate|ification)\s+(?:id|number|no\.?))\s*[:#\-]?\s*"
            r"([A-Za-z0-9][A-Za-z0-9._-]{3,})",
            all_text,
            re.IGNORECASE,
        )
        entries.append(
            {
                "entry_type": "certification",
                "title": name or clean,
                "name": name or clean,
                "issuer": issuer,
                "issue_date": issue_date,
                "expiry_date": expiry_date,
                "date": issue_date,
                "credential_id": id_match.group(1) if id_match else None,
                "credential_url": url_match.group(0) if url_match else None,
                "raw_text": _raw_group(group),
                "confidence": round(
                    min(confidence, 0.9 if len(segments) > 1 or issue_date else 0.78), 2
                ),
            }
        )
    return entries


_PROJECT_SEPARATOR_RE = re.compile(
    r"^[A-Z0-9][^.!?]{0,70}?\s*(?:[\u2013\u2014]\s*|\s+-\s+|:\s+)\s*"
    r"(?:an?\s|the\s|[A-Z])"
)
_PROJECT_VERB_RE = re.compile(
    r"\b(?:built|developed|created|designed|engineered|implemented|analy[sz]ed|"
    r"engineered|led|integrated|automated|trained|deployed)\b",
    re.IGNORECASE,
)
_PROJECT_GROUP_LABELS = frozenset(
    {
        "additional projects",
        "other projects",
        "more projects",
        "other notable projects",
        "additional personal projects",
    }
)
_PROJECT_METADATA_PREFIX_RE = re.compile(
    r"^\s*(?:awards?|achievements?|honou?rs?|recognitions?|prizes?|"
    r"tech(?:nology)?\s+stack|stack|tools?|date|timeline|duration|"
    r"(?:github|demo|live|project)\s+link|link)\s*[:\-\u2013\u2014]",
    re.IGNORECASE,
)
_PROJECT_AWARD_RE = re.compile(
    r"\b(?:award|winner|won|runner[- ]?up|finalist|shortlisted|selected|"
    r"1st\s+place|2nd\s+place|3rd\s+place|first\s+place|second\s+place|third\s+place|"
    r"best\s+[^,.;]{0,30}(?:award|project|paper|presentation)|"
    r"top\s+\d+|medal|prize|honou?r|recognition)\b",
    re.IGNORECASE,
)
_PROJECT_START_VERB_RE = re.compile(
    r"^(?:led|developed|built|created|designed|engineered|implemented|"
    r"published|launched|architected|maintained|automated|analy[sz]ed)\b",
    re.IGNORECASE,
)
_PROJECT_SUBJECT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"^(?:led\s+the\s+development\s+of|developed|built|created|designed|"
        r"engineered|implemented|published)\s+(?:an?\s+|the\s+)?"
        r"(?P<subject>[^,.;\u2013\u2014]+?)(?=\s+(?:for|with|using|to|that|combining|and)\b|[,.;\u2013\u2014]|$)",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:led\s+the\s+development\s+of)\s+(?P<subject>[A-Z][A-Za-z0-9._-]{1,40})",
        re.IGNORECASE,
    ),
)


def _project_label(text: str) -> str | None:
    clean = _strip_bullet(text).strip(" :").lower()
    clean = re.sub(r"^\d+[.)]\s*", "", clean)
    return "Additional Projects" if clean in _PROJECT_GROUP_LABELS else None


def _looks_like_project_metadata(text: str) -> bool:
    clean = _strip_bullet(text).strip()
    if not clean or len(clean) > 180:
        return False
    if _PROJECT_METADATA_PREFIX_RE.match(clean):
        return True
    if clean.endswith((".", "!", "?")):
        return False
    if _PROJECT_AWARD_RE.search(clean) and len(clean.split()) <= 14:
        return True
    return bool(re.fullmatch(r"\(?(?:19|20)\d{2}\)?", clean))


def _project_metadata_kind(text: str) -> str:
    clean = _strip_bullet(text).strip()
    if _PROJECT_AWARD_RE.search(clean) or re.match(
        r"^(?:awards?|achievements?|honou?rs?|recognitions?|prizes?)\b",
        clean,
        re.IGNORECASE,
    ):
        return "award"
    return "metadata"


def _looks_like_project_title(line: Any, current: list[Any]) -> bool:
    text = line.text
    stripped = _strip_bullet(text)
    if not stripped or stripped[:1].islower() or _looks_like_project_metadata(text):
        return False
    numbered = _is_numbered_entry(text)
    dash_bullet = _is_dash_bullet(text)
    if dash_bullet and not numbered:
        return False
    if line.is_bold and len(text) <= 140:
        return True
    if numbered and len(text) <= 140:
        return True
    if _URL_RE.search(text) and len(text) <= 160:
        return True
    if " | " in text and len(text) <= 120 and not text.endswith("."):
        return True
    if _PROJECT_SEPARATOR_RE.match(text) and len(text) <= 160:
        return True
    if current and any(_is_dash_bullet(item.text) for item in current):
        return len(text) <= 90 and not text.endswith((".", ","))
    return False


def _group_projects(lines: list[Any]) -> list[list[Any]]:
    groups: list[list[Any]] = []
    current: list[Any] = []
    for line in lines:
        title_like = _looks_like_project_title(line, current)
        if not current:
            current = [line]
        elif title_like:
            groups.append(current)
            current = [line]
        else:
            current.append(line)
    if current:
        groups.append(current)
    return groups


def _project_subject_title(text: str, label: str) -> str:
    for pattern in _PROJECT_SUBJECT_PATTERNS:
        match = pattern.match(text.strip())
        if match:
            subject = match.group("subject").strip(" ,;:.-")
            if subject and len(subject.split()) <= 8:
                return subject
    return label


def _split_additional_projects_group(
    group: list[Any],
) -> list[tuple[str, list[Any]]]:
    """Split a grouped Additional Projects entry only on unambiguous boundaries."""
    label = "Additional Projects"
    if not group:
        return []
    rest = group[1:]
    segments: list[list[Any]] = []
    current: list[Any] = []
    previous_text = ""
    for line in rest:
        text = _strip_bullet(line.text).strip()
        if _looks_like_project_metadata(text):
            if current:
                current.append(line)
            continue
        bullet_boundary = _is_dash_bullet(line.text) or _is_numbered_entry(line.text)
        sentence_boundary = bool(
            current
            and previous_text.endswith((".", "!", "?"))
            and _PROJECT_START_VERB_RE.match(text)
        )
        if current and (bullet_boundary or sentence_boundary):
            segments.append(current)
            current = [line]
        else:
            current.append(line)
        if text:
            previous_text = text
    if current:
        segments.append(current)
    segments = [segment for segment in segments if any(item.text.strip() for item in segment)]
    if len(segments) <= 1:
        return [(label, group)]
    return [
        (_project_subject_title(_strip_bullet(segment[0].text), label), segment)
        for segment in segments
    ]


def _project_entry_from_group(
    group: list[Any],
    confidence: float,
    *,
    title_override: str | None = None,
    group_title: str | None = None,
    raw_prefix: str = "",
    include_header_in_description: bool = False,
) -> dict[str, Any]:
    header = group[0]
    rest = group[1:]
    header_text = header.text
    start_date, end_date = _dates_in(header.full_text)
    all_text = _full_text_group(group)
    url_match = _URL_RE.search(all_text)
    title_source = _strip_dates(_URL_RE.sub("", _strip_bullet(header_text)))
    title_source = re.sub(r"\s+", " ", title_source).strip(" -\u2013\u2014|,;:")
    metadata: list[str] = []
    achievements: list[str] = []
    if "|" in title_source and not include_header_in_description:
        segments = [segment.strip() for segment in title_source.split("|") if segment.strip()]
        kept_segments: list[str] = []
        for segment in segments:
            if kept_segments and _looks_like_project_metadata(segment):
                metadata.append(segment)
            else:
                kept_segments.append(segment)
        title_source = " | ".join(kept_segments)
    for line in group:
        for side in line.side_texts:
            side_clean = side.strip()
            if not side_clean:
                continue
            metadata.append(side_clean)
            if _project_metadata_kind(side_clean) == "award":
                achievements.append(side_clean)
    description_lines: list[str] = []
    description_source = [header, *rest] if include_header_in_description else rest
    for line in description_source:
        text = _strip_bullet(line.text).strip()
        if not text:
            continue
        if _looks_like_project_metadata(text):
            metadata.append(text)
            if _project_metadata_kind(text) == "award":
                achievements.append(text)
            continue
        description_lines.append(text)
        if line.side_texts:
            for side in line.side_texts:
                side_clean = side.strip()
                if side_clean and side_clean not in metadata:
                    metadata.append(side_clean)
    if start_date is None and end_date is None:
        for line in group:
            start_date, end_date = _dates_in(line.full_text)
            if start_date or end_date:
                break
    title = title_override if title_override is not None else (title_source or header_text)
    raw_text = _raw_group(group)
    if raw_prefix:
        raw_text = f"{raw_prefix}\n{raw_text}" if raw_text else raw_prefix
    return {
        "title": title,
        "group_title": group_title,
        "description": description_lines,
        "metadata": list(dict.fromkeys(metadata)),
        "technologies": _extract_technologies(all_text),
        "start_date": start_date,
        "end_date": end_date,
        "date": _raw_date_display(header.full_text, start_date, end_date),
        "url": url_match.group(0) if url_match else None,
        "achievements": list(dict.fromkeys(achievements)),
        "responsibilities": description_lines,
        "raw_text": raw_text,
        "confidence": round(min(confidence, 0.9 if title else 0.78), 2),
    }


def _project_entries(lines: list[Any], confidence: float) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for group in _group_projects(lines):
        header = group[0]
        label = _project_label(header.text)
        if label is not None and len(group) > 1:
            split_segments = _split_additional_projects_group(group)
            if len(split_segments) > 1:
                for segment_index, (segment_title, segment) in enumerate(split_segments):
                    entries.append(
                        _project_entry_from_group(
                            segment,
                            confidence,
                            title_override=segment_title,
                            group_title=label,
                            raw_prefix=header.all_raw_text if segment_index == 0 else "",
                            include_header_in_description=True,
                        )
                    )
                continue
        entries.append(_project_entry_from_group(group, confidence))
    return entries


def _split_skill_values(values: str) -> list[str]:
    return [
        item.strip(" .;")
        for item in re.split(r",|;|\||•", values)
        if item.strip(" .;")
    ]


def _skill_value_line(text: str) -> bool:
    stripped = _strip_bullet(text).strip()
    if not stripped:
        return False
    if _is_dash_bullet(text) or _is_numbered_entry(text):
        return True
    if any(separator in stripped for separator in (",", ";", "•")):
        return True
    return len(stripped.split()) >= 2


def _looks_like_skill_category(line: Any, next_line: Any | None) -> bool:
    if line.side_texts or ":" in line.text:
        return False
    if _is_dash_bullet(line.text) or _is_numbered_entry(line.text):
        return False
    clean = _strip_bullet(line.text).strip()
    if (
        not clean
        or len(clean) > 48
        or len(clean.split()) > 5
        or any(marker in clean for marker in (",", ";", "•", "|"))
        or clean.endswith((".", "!", "?"))
    ):
        return False
    if line.is_bold or clean.isupper():
        return True
    # Plain label followed by a distinct value line ("Languages" / "Python, SQL").
    if next_line is not None:
        next_clean = _strip_bullet(next_line.text).strip()
        if (
            next_clean
            and (next_line.side_texts or _skill_value_line(next_line.text))
            and "," in next_clean
        ):
            return len(clean.split()) <= 3
    return False


def _skill_entries(lines: list[Any], confidence: float) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    current_value_column: float | None = None

    def start_entry(
        category: str | None,
        raw_text: str,
        *,
        has_category: bool = True,
    ) -> dict[str, Any]:
        nonlocal current, current_value_column
        entry: dict[str, Any] = {
            "category": category,
            "skills": [],
            "raw_text": raw_text,
            "confidence": round(
                min(confidence, 0.92 if has_category and category else 0.86), 2
            ),
        }
        entries.append(entry)
        current = entry
        current_value_column = None
        return entry

    index = 0
    while index < len(lines):
        line = lines[index]
        clean = _strip_bullet(line.text).strip()
        if not clean:
            index += 1
            continue
        if line.side_texts:
            category = clean.strip(" :") or None
            entry = start_entry(category, line.all_raw_text)
            entry["skills"].extend(_split_skill_values(" ".join(line.side_texts)))
            if line.bbox is not None:
                current_value_column = line.bbox[2]
            raw_parts = [line.all_raw_text]
            while index + 1 < len(lines):
                next_line = lines[index + 1]
                next_clean = _strip_bullet(next_line.text).strip()
                if (
                    not next_clean
                    or next_line.side_texts
                    or ":" in next_clean
                    or _looks_like_skill_category(next_line, None)
                ):
                    break
                same_value_column = bool(
                    current_value_column is not None
                    and next_line.bbox is not None
                    and next_line.bbox[0] > current_value_column - 8
                )
                previous_comma = bool(
                    entry["skills"]
                    and raw_parts
                    and raw_parts[-1].rstrip().endswith((",", ";"))
                )
                if not same_value_column and not previous_comma:
                    break
                entry["skills"].extend(_split_skill_values(next_clean))
                raw_parts.append(next_line.all_raw_text)
                entry["raw_text"] = "\n".join(raw_parts)
                index += 1
            index += 1
            continue
        if ":" in clean and not _is_dash_bullet(line.text) and not _is_numbered_entry(line.text):
            category, values = clean.split(":", 1)
            category = category.strip() or None
            entry = start_entry(category, line.all_raw_text)
            entry["skills"].extend(_split_skill_values(values))
            index += 1
            continue
        next_line = lines[index + 1] if index + 1 < len(lines) else None
        if _looks_like_skill_category(line, next_line):
            start_entry(clean, line.all_raw_text)
            index += 1
            continue
        # Values and wrapped continuation lines belong to the active category.
        if current is None:
            current = start_entry(None, line.all_raw_text, has_category=False)
        else:
            current["raw_text"] = f"{current['raw_text']}\n{line.all_raw_text}"
        values_text = " ".join([clean, *line.side_texts])
        current["skills"].extend(_split_skill_values(values_text))
        index += 1
    return entries


def _split_bullet_items(lines: list[Any]) -> list[list[Any]]:
    items: list[list[Any]] = []
    current: list[Any] = []
    for line in lines:
        text = line.text.strip()
        bullet = _is_dash_bullet(text) or _is_numbered_entry(text)
        continuation = False
        if current and not bullet:
            previous = current[-1].text.strip()
            continuation = bool(
                text[:1].islower()
                or not previous.endswith((".", "!", "?", ":"))
                or current[-1].side_texts
            )
        if bullet or not current or not continuation:
            if current:
                items.append(current)
            current = [line]
        else:
            current.append(line)
    if current:
        items.append(current)
    return items


def _summary_entries(lines: list[Any], confidence: float) -> list[dict[str, Any]]:
    texts = [line.text for line in lines]
    text = "\n".join(texts).strip()
    if not text:
        return []
    return [
        {
            "text": " ".join(texts),
            "raw_text": text,
            "confidence": round(min(confidence, 0.9), 2),
        }
    ]


def _list_entries(lines: list[Any], confidence: float) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for item in _split_bullet_items(lines):
        text = " ".join(_strip_bullet(line.full_text) for line in item).strip()
        if not text:
            continue
        start_date, end_date = _dates_in(text)
        entries.append(
            {
                "title": _strip_dates(_strip_bullet(item[0].text)),
                "description": text,
                "date": end_date or start_date,
                "start_date": start_date,
                "end_date": end_date,
                "technologies": _extract_technologies(text),
                "raw_text": _raw_group(item),
                "confidence": round(min(confidence, 0.82), 2),
            }
        )
    return entries


def _achievement_organization(text: str) -> str | None:
    patterns = (
        r"\b(?:awarded|presented|issued|recognized|recognised|honou?red)\s+by\s+"
        r"([A-Za-z0-9&.,' -]+?)(?:\s*(?:[\(\[,;]|$))",
        r"\b(?:organization|organisation|issuer|awarded\s+by)\s*:\s*([^|;]+)",
    )
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            value = match.group(1).strip(" ,.;-")
            if value:
                return value
    return None


_CERT_SUBSECTION_RE = re.compile(
    r"^(?:certifications?|certified\s+courses?|courses?\s+and\s+certifications?)"
    r"\s*:\s*(?P<rest>.+)$",
    re.IGNORECASE,
)


def _split_top_level_items(text: str) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    depth = 0
    for character in text:
        if character in "([{":
            depth += 1
        elif character in ")]}" and depth > 0:
            depth -= 1
        if character in ",;" and depth == 0:
            part = "".join(current).strip(" .;")
            if part:
                parts.append(part)
            current = []
            continue
        current.append(character)
    part = "".join(current).strip(" .;")
    if part:
        parts.append(part)
    return parts


def _parse_inline_certification(
    text: str,
    confidence: float,
    *,
    group_title: str | None = None,
) -> dict[str, Any] | None:
    raw = re.sub(r"\s+", " ", _strip_bullet(text)).strip(" .;")
    if not raw:
        return None
    start_date, end_date = _dates_in(raw)
    base = _strip_dates(raw)
    name, issuer = _cert_parenthetical_issuer(base)
    if issuer is None:
        for separator in (r"\s+[|\u2013\u2014]\s+", r"\s+-\s+", r"\s+by\s+", r"\s+from\s+"):
            parts = re.split(separator, base, maxsplit=1, flags=re.IGNORECASE)
            if len(parts) == 2 and all(part.strip() for part in parts):
                name, issuer = parts[0].strip(), parts[1].strip()
                break
    clean_name = name.strip(" ,;|-\u2013\u2014")
    if not clean_name:
        return None
    url_match = _URL_RE.search(raw)
    id_match = re.search(
        r"(?:credential\s+(?:id|number|no\.?)|credential|"
        r"cert(?:ificate|ification)\s+(?:id|number|no\.?))\s*[:#\-]?\s*"
        r"([A-Za-z0-9][A-Za-z0-9._-]{3,})",
        raw,
        re.IGNORECASE,
    )
    issue_date = start_date or end_date
    return {
        "entry_type": "certification",
        "group_title": group_title,
        "title": clean_name,
        "name": clean_name,
        "issuer": issuer,
        "issue_date": issue_date,
        "expiry_date": end_date if start_date else None,
        "date": issue_date,
        "credential_id": id_match.group(1) if id_match else None,
        "credential_url": url_match.group(0) if url_match else None,
        "raw_text": raw,
        "confidence": round(min(confidence, 0.84), 2),
    }


_ACHIEVEMENT_METADATA_PAREN_RE = re.compile(
    r"\s*\((?=[^)]*(?:\d|:|\bno\.?\b|\bnumber\b|\bid\b))[^)]*\)\s*$",
    re.IGNORECASE,
)
_APOSTROPHE_SHORT_YEAR_RE = re.compile(r"['\u2019](\d{2})(?!\d)")


def _achievement_title(first_line: str) -> str:
    cleaned = _strip_dates(first_line)
    colon_index = cleaned.find(":")
    paren_index = cleaned.find("(")
    if colon_index > 0 and (paren_index == -1 or colon_index < paren_index):
        prefix = cleaned[:colon_index].strip(" ,;|-\u2013\u2014")
        if prefix and len(prefix.split()) <= 6 and not any(ch.isdigit() for ch in prefix):
            return prefix
    while True:
        stripped = _ACHIEVEMENT_METADATA_PAREN_RE.sub("", cleaned).strip()
        if stripped == cleaned:
            break
        cleaned = stripped
    return cleaned or _strip_dates(first_line)


def _apostrophe_short_years(text: str) -> list[str]:
    """Return 4-digit years from apostrophe forms such as HackHub'25."""
    years: list[str] = []
    for match in _APOSTROPHE_SHORT_YEAR_RE.finditer(text):
        short_year = int(match.group(1))
        years.append(str(2000 + short_year if short_year < 50 else 1900 + short_year))
    return years


def _achievement_entry_type(title: str, text: str) -> str:
    combined = f"{title} {text}"
    if re.search(
        r"\bpatent(?:s|ed)?\b|patent\s*(?:no\.?|number|#)",
        combined,
        re.IGNORECASE,
    ):
        return "patent"
    if re.search(
        r"\b(?:award(?:ed)?|awards?|won|winner|runner[- ]?up|finalist|medal|prize|"
        r"hackathon|scholarship|rank(?:ed)?|1st|2nd|3rd|first\s+place|second\s+place|"
        r"third\s+place|special\s+recognition|honou?r(?:ed|s)?|distinction)\b",
        combined,
        re.IGNORECASE,
    ):
        return "award"
    return "achievement"


def _achievement_identifier(text: str) -> str | None:
    match = re.search(
        r"\bpatent\s*(?:no\.?|number|#)\s*[:\-]?\s*([A-Za-z0-9][A-Za-z0-9./-]{3,})",
        text,
        re.IGNORECASE,
    )
    if match:
        return match.group(1).strip(".,;")
    match = re.search(
        r"\b(?:application|publication|grant)\s*(?:no\.?|number|#)\s*[:\-]?\s*"
        r"([A-Za-z0-9][A-Za-z0-9./-]{3,})",
        text,
        re.IGNORECASE,
    )
    return match.group(1).strip(".,;") if match else None


def _achievement_entries(lines: list[Any], confidence: float) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for item in _split_bullet_items(lines):
        raw_text = _raw_group(item)
        text = " ".join(_strip_bullet(line.full_text) for line in item).strip()
        text = re.sub(r"\s+", " ", text)
        if not text:
            continue
        first_line = _strip_bullet(item[0].text)
        certification_match = _CERT_SUBSECTION_RE.match(first_line)
        if certification_match:
            rest_parts = [certification_match.group("rest")]
            rest_parts.extend(_strip_bullet(line.full_text) for line in item[1:])
            certification_text = re.sub(r"\s+", " ", " ".join(rest_parts)).strip()
            for segment in _split_top_level_items(certification_text):
                parsed = _parse_inline_certification(
                    segment, confidence, group_title="Certifications"
                )
                if parsed is not None:
                    entries.append(parsed)
            continue
        start_date, end_date = _dates_in(text)
        if start_date is None and end_date is None:
            short_years = _apostrophe_short_years(text)
            if short_years:
                end_date = short_years[0]
        title = _achievement_title(first_line)
        entry_type = _achievement_entry_type(title, text)
        identifier = _achievement_identifier(text)
        entries.append(
            {
                "entry_type": entry_type,
                "type": entry_type,
                "title": title or first_line or text,
                "description": text,
                "date": end_date or start_date,
                "start_date": start_date,
                "end_date": end_date,
                "awarding_organization": _achievement_organization(text),
                "identifier": identifier,
                "patent_number": identifier if entry_type == "patent" else None,
                "technologies": _extract_technologies(text),
                "raw_text": raw_text,
                "confidence": round(min(confidence, 0.82), 2),
            }
        )
    return entries


def _language_entries(lines: list[Any], confidence: float) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for line in lines:
        clean = _strip_bullet(line.text)
        if not clean:
            continue
        parts = [part.strip() for part in re.split(r",|;|\||•", clean) if part.strip()]
        for part in parts:
            if ":" in part:
                name, proficiency = (piece.strip() for piece in part.split(":", 1))
            else:
                level_match = re.match(r"^(.*?)\s*\(([^)]+)\)$", part)
                if level_match:
                    name, proficiency = level_match.group(1).strip(), level_match.group(2)
                else:
                    name, proficiency = part, None
            entries.append(
                {
                    "name": name,
                    "proficiency": proficiency or None,
                    "raw_text": part,
                    "confidence": round(min(confidence, 0.85), 2),
                }
            )
    return entries


def _contact_entries(lines: list[Any], confidence: float) -> list[dict[str, Any]]:
    text = "\n".join(line.text for line in lines).strip()
    if not text:
        return []
    links = [link.rstrip(".,;:)]}") for link in _PROFILE_LINK_RE.findall(text)]
    emails = _EMAIL_RE.findall(text)
    phones = _find_phones(text)
    name = None
    skip_words = {
        "portfolio",
        "website",
        "link",
        "resume",
        "curriculum",
        "vitae",
        "contact",
        "location",
    }
    for line in lines:
        candidate = line.text.strip()
        lower = candidate.lower()
        if (
            candidate
            and not _EMAIL_RE.search(candidate)
            and not _find_phones(candidate)
            and not _URL_RE.search(candidate)
            and not _PROFILE_LINK_RE.search(candidate)
            and ".com" not in lower
            and "," not in candidate
            and len(candidate) <= 80
            and not any(word in lower for word in skip_words)
            and not lower.startswith(("linkedin", "github", "leetcode"))
        ):
            name = candidate
            break
    return [
        {
            "name": name,
            "email": emails[0] if emails else None,
            "phone": phones[0] if phones else None,
            "links": links,
            "raw_text": text,
            "confidence": round(min(confidence, 0.88), 2),
        }
    ]


def _coursework_entries(lines: list[Any], confidence: float) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for line in lines:
        clean = _strip_bullet(line.text).strip()
        if not clean:
            continue
        for course in [
            part.strip(" .;:|\u2013\u2014-")
            for part in re.split(r"\s*[;,•|]\s*", clean)
            if part.strip(" .;:|\u2013\u2014-")
        ]:
            entries.append(
                {
                    "title": course,
                    "name": course,
                    "course": course,
                    "raw_text": line.all_raw_text,
                    "confidence": round(min(confidence, 0.88), 2),
                }
            )
    return entries


_CLUB_ORG_RE = re.compile(
    r"\b(?:club|society|association|chapter|council|committee|union|organization|"
    r"organisation|community|federation|forum|chapter)\b",
    re.IGNORECASE,
)


def _looks_like_club_organization(text: str) -> bool:
    clean = _strip_bullet(text).strip()
    if not clean or clean[:1].islower() or clean.endswith((".", "!", "?")):
        return False
    return bool(_CLUB_ORG_RE.search(clean)) or _looks_like_org(clean)


def _extracurricular_entries(lines: list[Any], confidence: float) -> list[dict[str, Any]]:
    groups: list[list[Any]] = []
    current: list[Any] = []
    for line in lines:
        clean = _strip_bullet(line.text).strip()
        if not clean:
            continue
        bullet = _is_dash_bullet(line.text) or _is_numbered_entry(line.text)
        org_like = _looks_like_club_organization(clean)
        role_like = _looks_like_role(clean)
        current_has_org = any(
            _looks_like_club_organization(_strip_bullet(item.text))
            for item in current
        )
        current_has_role = any(
            _looks_like_role(_strip_bullet(item.text))
            and not _looks_like_club_organization(_strip_bullet(item.text))
            for item in current
        )
        if not current:
            current = [line]
        elif (
            bullet
            or (org_like and current_has_org and (current_has_role or role_like))
            or (org_like and current_has_org and len(current) >= 2)
        ):
            groups.append(current)
            current = [line]
        else:
            current.append(line)
    if current:
        groups.append(current)
    entries: list[dict[str, Any]] = []
    for group in groups:
        all_text = _full_text_group(group)
        if not any(item.text.strip() for item in group):
            continue
        organization: str | None = None
        role: str | None = None
        descriptions: list[str] = []
        for item in group:
            clean = _strip_bullet(item.text).strip()
            if not clean:
                continue
            org_like = _looks_like_club_organization(clean)
            role_like = _looks_like_role(clean)
            if org_like and role_like and ("," in clean or "|" in clean):
                parsed_org, parsed_role, _ = _parse_header(clean)
                organization = organization or parsed_org
                role = role or parsed_role
                if not organization and not role:
                    organization = clean
            elif org_like:
                if organization is None:
                    parsed_org, parsed_role, _ = _parse_header(clean)
                    if parsed_role and parsed_org:
                        organization = parsed_org
                        role = role or parsed_role
                    else:
                        organization = clean
                else:
                    descriptions.append(clean)
            elif role_like and role is None:
                role = clean
            elif organization is None:
                parsed_org, parsed_role, _ = _parse_header(clean)
                organization = parsed_org or clean
                role = role or parsed_role
            else:
                descriptions.append(clean)
        start_date, end_date = _dates_in(all_text)
        role_value = role or ""
        entry_type = (
            "leadership"
            if re.search(
                r"\b(?:president|vice[- ]president|chair(?:person|man)?|secretary|"
                r"treasurer|captain|lead|leader|head|director|coordinator|governor|"
                r"convener|representative|founder|co-?founder|member)\b",
                role_value,
                re.IGNORECASE,
            )
            else "extracurricular"
        )
        entries.append(
            {
                "organization": organization,
                "role": role,
                "title": role or organization or _strip_bullet(group[0].text),
                "entry_type": entry_type,
                "type": entry_type,
                "start_date": start_date,
                "end_date": end_date,
                "date": _raw_date_display(all_text, start_date, end_date),
                "description": descriptions,
                "raw_text": _raw_group(group),
                "confidence": round(
                    min(confidence, 0.9 if organization and role else 0.8), 2
                ),
            }
        )
    return entries


def build_subsections(
    canonical_name: str, entries: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Build lightweight subsection groups for category-based sections."""
    if canonical_name == "technical_skills":
        subsections: list[dict[str, Any]] = []
        for entry in entries:
            title = entry.get("category")
            items = entry.get("skills")
            if isinstance(title, str) and title and isinstance(items, list) and items:
                subsections.append({"title": title, "items": list(items)})
        return subsections
    if canonical_name == "achievements":
        certifications = [
            entry
            for entry in entries
            if entry.get("entry_type") == "certification"
        ]
        others = [
            entry
            for entry in entries
            if entry.get("entry_type") != "certification"
        ]
        if not certifications or not others:
            return []
        achievement_titles = [
            str(entry.get("title") or entry.get("description") or "").strip()
            for entry in others
            if str(entry.get("title") or entry.get("description") or "").strip()
        ]
        certification_names = [
            str(entry.get("name") or entry.get("title") or "").strip()
            for entry in certifications
            if str(entry.get("name") or entry.get("title") or "").strip()
        ]
        return [
            {
                "title": "Achievements",
                "items": achievement_titles,
                "entries": others,
            },
            {
                "title": "Certifications",
                "items": certification_names,
                "entries": certifications,
            },
        ]
    return []


def extract_entries(
    canonical_name: str,
    lines: list[str],
    confidence: float,
    features: list[LineFeature] | None = None,
) -> list[dict[str, Any]]:
    """Deterministically group section lines into section-specific entry objects."""
    records = _build_entry_lines(lines, features)
    if not records:
        return []
    if canonical_name in {
        "work_experience",
        "leadership_experience",
        "internships",
        "volunteering",
        "positions_of_responsibility",
        "research_experience",
    }:
        return _experience_entries(records, confidence)
    if canonical_name == "education":
        return _education_entries(records, confidence)
    if canonical_name == "certifications":
        return _certification_entries(records, confidence)
    if canonical_name == "projects":
        return _project_entries(records, confidence)
    if canonical_name == "technical_skills":
        return _skill_entries(records, confidence)
    if canonical_name == "coursework":
        return _coursework_entries(records, confidence)
    if canonical_name == "extracurricular_activities":
        return _extracurricular_entries(records, confidence)
    if canonical_name == "achievements":
        return _achievement_entries(records, confidence)
    if canonical_name == "professional_summary":
        return _summary_entries(records, confidence)
    if canonical_name == "languages":
        return _language_entries(records, confidence)
    if canonical_name == "contact_information":
        return _contact_entries(records, confidence)
    return _list_entries(records, confidence)


def heuristic_section_for_line(line: str) -> tuple[str, float] | None:
    """Return a low-confidence canonical section guess for unheaded content."""
    clean = line.strip()
    if not clean:
        return None
    lower = clean.lower()
    if (
        _EMAIL_RE.search(clean)
        or _find_phones(clean)
        or re.search(r"linkedin|github\.com|portfolio|https?://", lower)
    ):
        return "contact_information", 0.62
    if re.search(
        r"\b(?:university|college|institute|school|academy)\b", lower
    ) or _DEGREE_RE.search(clean):
        return "education", 0.68
    if re.search(r"\b(?:certified|certification|certificate|credential|licensed)\b", lower):
        return "certifications", 0.64
    if re.search(r"\b(?:volunteer|volunteering|community service)\b", lower):
        return "volunteering", 0.6
    if _DATE_RANGE_RE.search(clean) and (
        _looks_like_role(clean)
        or _looks_like_org(clean)
        or re.search(r"\b(?:intern|engineer|developer)\b", lower)
    ):
        return "work_experience", 0.66
    if re.search(
        r"\b(?:project|built|developed|implemented|created)\b", lower
    ) and _extract_technologies(clean):
        return "projects", 0.58
    if re.search(
        r"\b(?:award|honou?r|winner|won|medal|rank|scholarship|distinction|achievement)\b",
        lower,
    ):
        return "achievements", 0.64
    if re.search(r"\b(?:published|publication|journal|conference paper|paper)\b", lower):
        return "publications", 0.6
    if (
        re.search(r"\b(?:skills?|proficient|proficiency|expertise)\b", lower)
        or len(_extract_technologies(clean)) >= 3
    ):
        return "technical_skills", 0.6
    if re.search(r"\b(?:language|languages)\b", lower) and ":" in clean:
        return "languages", 0.58
    if re.search(r"\b(?:interest|hobbies)\b", lower):
        return "interests", 0.58
    if re.search(
        r"\b(?:leadership|president|chair|secretary|treasurer|captain|coordinator)\b", lower
    ):
        return "leadership_experience", 0.56
    return None

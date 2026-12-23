from __future__ import annotations

import re
from typing import Any

_MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
    r"aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
_DATE_TOKEN = rf"(?:{_MONTH}\s*\.?\s*(?:19|20)\d{{2}}|(?:19|20)\d{{2}})"
_END_TOKEN = rf"(?:{_DATE_TOKEN}|present|current|ongoing|now)"
_DATE_RANGE_RE = re.compile(
    rf"(?P<start>{_DATE_TOKEN})\s*(?:-|\u2013|\u2014|to|through)\s*(?P<end>{_END_TOKEN})",
    re.IGNORECASE,
)
_SINGLE_DATE_RE = re.compile(_DATE_TOKEN, re.IGNORECASE)
_PAREN_RE = re.compile(r"\([^)]*\)|\[[^\]]*\]")
_BULLET_RE = re.compile(
    r"^\s*(?:[-\u2013\u2014•*●○▪▫](?:\s+|$)|(?:\d+|[a-z])[.)]\s+)",
    re.IGNORECASE,
)
_URL_RE = re.compile(r"https?://[^\s,;)]+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE_CANDIDATE_RE = re.compile(r"(?:\+?\d[\d\s().-]{6,}\d)")
_GPA_RE = re.compile(r"(?:gpa|cgpa)\s*[:\-]?\s*(\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?)", re.I)
_DEGREE_RE = re.compile(
    r"\b(?:"
    r"(?:b|m)\.\s?(?:s|a|e|tech|sc|eng|com|ca|ed)\b\.?|"
    r"(?:b|m)\.?(?:tech|sc|ca|ba)\b|"
    r"ph\.?\s?d\b|doctor(?:ate)?|"
    r"bachelor(?:'s)?|master(?:'s)?|associate(?:'s)?|"
    r"diploma|high school|secondary school|bba|mba|bca|mca"
    r")",
    re.IGNORECASE,
)
_INSTITUTION_RE = re.compile(
    r"\b(?:university|college|institute|institut|school|academy|polytechnic|iit|nit|iiit)\b",
    re.IGNORECASE,
)
_ROLE_RE = re.compile(
    r"\b(?:engineer|developer|programmer|intern|manager|analyst|designer|lead|consultant|"
    r"specialist|officer|coordinator|assistant|director|founder|co-founder|scientist|architect|"
    r"president|vice president|head|member|researcher|associate|executive|technician|editor|"
    r"mentor|volunteer|contributor|chair|secretary|treasurer|representative|captain)\b",
    re.IGNORECASE,
)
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


def _clean_lines(lines: list[str]) -> list[str]:
    return [re.sub(r"\s+", " ", line).strip() for line in lines if line and line.strip()]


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


def _dates_in(text: str) -> tuple[str | None, str | None]:
    range_match = _DATE_RANGE_RE.search(text)
    if range_match:
        return range_match.group("start").strip(), range_match.group("end").strip()
    singles = _SINGLE_DATE_RE.findall(text)
    if len(singles) >= 2:
        return singles[0].strip(), singles[1].strip()
    if len(singles) == 1:
        return None, singles[0].strip()
    return None, None


def _strip_dates(text: str) -> str:
    cleaned = _DATE_RANGE_RE.sub(" ", text)
    cleaned = _SINGLE_DATE_RE.sub(" ", cleaned)
    cleaned = _PAREN_RE.sub(" ", cleaned)
    cleaned = re.sub(r"[\(\)\[\]]", " ", cleaned)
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
    return bool(
        re.search(
            r"\b(?:company|corp(?:oration)?|inc|llc|ltd|limited|technologies|technology|labs?|"
            r"solutions|systems|services|bank|capital|ventures|studio|group|university|college|"
            r"institute|foundation|analytics|engines|consulting|software|media|network|health)\b",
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
        location = parts[-1] if not _looks_like_role(parts[-1]) else None
        parts = parts[:-1] if location else parts
    if len(parts) >= 2:
        first, second = parts[0], parts[1]
        first_role, second_role = _looks_like_role(first), _looks_like_role(second)
        first_org, second_org = _looks_like_org(first), _looks_like_org(second)
        if first_role and not second_role:
            return second, first, location
        if second_role and not first_role:
            return first, second, location
        if first_org and not second_org:
            return first, second, location
        if second_org and not first_org:
            return second, first, location
        return second, first, location
    if _looks_like_role(clean) and not _looks_like_org(clean):
        return None, clean, location
    if _looks_like_org(clean) and not _looks_like_role(clean):
        return clean, None, location
    return None, clean, location


def _group_experience(lines: list[str]) -> list[list[str]]:
    groups: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        bullet = _is_bullet(line)
        start = _DATE_RANGE_RE.search(line) or _SINGLE_DATE_RE.search(line)
        header_like = bool(
            not bullet
            and line
            and (
                start
                or re.search(r"\s\|\s|\s+at\s+|@", line, re.IGNORECASE)
                or (
                    current
                    and any(_is_bullet(item) for item in current)
                    and (_looks_like_role(line) or _looks_like_org(line))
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


def _experience_entries(lines: list[str], confidence: float) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for group in _group_experience(lines):
        header = group[0]
        rest = group[1:]
        organization, role, location = _parse_header(header)
        start_date, end_date = _dates_in(header)
        if start_date is None and end_date is None:
            for line in rest:
                start_date, end_date = _dates_in(line)
                if start_date or end_date:
                    break
        all_text = "\n".join(group)
        entry_conf = min(confidence, 0.94 if start_date or end_date else 0.8)
        entries.append(
            {
                "organization": organization,
                "role": role,
                "location": location,
                "start_date": start_date,
                "end_date": end_date,
                "description": [_strip_bullet(line) for line in rest if line.strip()]
                or ([_strip_dates(_strip_bullet(header))] if header.strip() else []),
                "technologies": _extract_technologies(all_text),
                "raw_text": all_text,
                "confidence": round(entry_conf, 2),
            }
        )
    return entries


def _education_entries(lines: list[str], confidence: float) -> list[dict[str, Any]]:
    groups: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        is_degree = bool(_DEGREE_RE.search(line))
        is_institution = bool(_INSTITUTION_RE.search(line))
        bullet = _is_bullet(line)
        current_has_degree = any(_DEGREE_RE.search(item) for item in current)
        current_has_institution = any(_INSTITUTION_RE.search(item) for item in current)
        new_entry = bool(
            not bullet
            and current
            and ((is_degree and current_has_degree) or (is_institution and current_has_institution))
        )
        if new_entry:
            groups.append(current)
            current = [line]
        elif current:
            current.append(line)
        else:
            current = [line]
    if current:
        groups.append(current)
    entries: list[dict[str, Any]] = []
    for group in groups:
        header = group[0]
        rest = group[1:]
        start_date, end_date = _dates_in(header)
        if start_date is None and end_date is None:
            for line in rest:
                start_date, end_date = _dates_in(line)
                if start_date or end_date:
                    break
        all_text = "\n".join(group)
        clean_header = _strip_dates(_strip_bullet(header))
        institution_name: str | None = None
        institution_line = header if _INSTITUTION_RE.search(header) else None
        if institution_line is None:
            institution_line = next((line for line in rest if _INSTITUTION_RE.search(line)), None)
        if institution_line is not None:
            segments = _split_segments(_strip_dates(_strip_bullet(institution_line)))
            inst_seg = next((seg for seg in segments if _INSTITUTION_RE.search(seg)), None)
            institution_name = inst_seg or _strip_dates(_strip_bullet(institution_line)) or None
        degree_line = header if _DEGREE_RE.search(header) else None
        if degree_line is None:
            degree_line = next((line for line in rest if _DEGREE_RE.search(line)), None)
        degree_clean = (
            _strip_dates(_strip_bullet(degree_line)) if degree_line is not None else clean_header
        )
        degree_match = _DEGREE_RE.search(degree_clean)
        degree_name: str | None = None
        field_of_study: str | None = None
        if degree_match:
            degree_text = degree_clean[degree_match.start() :]
            if institution_name:
                degree_text = re.sub(
                    re.escape(institution_name), " ", degree_text, flags=re.IGNORECASE
                )
            degree_text = re.sub(r"\s+", " ", degree_text).strip(" ,;|-")
            segments = [
                part.strip(" ,;|-")
                for part in re.split(r",|\||\bat\b", degree_text, maxsplit=1)
                if part.strip(" ,;|-")
            ]
            degree_name = segments[0] if segments else degree_text
            if len(segments) > 1:
                field_of_study = segments[1]
            elif " in " in degree_name:
                head, tail = degree_name.split(" in ", 1)
                degree_name, field_of_study = head.strip(), tail.strip()
            else:
                prefix_match = re.match(
                    r"^((?:[bm]\.\s?(?:s|a|e|tech|sc|eng)|[bm]\.?(?:tech|sc|ca|ba)|"
                    r"ph\.?\s?d)\.?)\s+(.+)$",
                    degree_name,
                    re.IGNORECASE,
                )
                if prefix_match:
                    degree_name = prefix_match.group(1)
                    field_of_study = prefix_match.group(2).strip() or None
        gpa_match = _GPA_RE.search(all_text)
        coursework = next(
            (
                _strip_bullet(line).split(":", 1)[1].strip()
                for line in group
                if re.search(r"coursework|relevant courses", line, re.IGNORECASE) and ":" in line
            ),
            None,
        )
        entries.append(
            {
                "institution": institution_name,
                "degree": degree_name,
                "field_of_study": field_of_study,
                "start_date": start_date,
                "end_date": end_date,
                "graduation_date": end_date,
                "gpa": gpa_match.group(1).strip() if gpa_match else None,
                "relevant_coursework": coursework,
                "details": [_strip_bullet(line) for line in rest if line.strip()],
                "raw_text": all_text,
                "confidence": round(
                    min(confidence, 0.93 if institution_name or degree_name else 0.78), 2
                ),
            }
        )
    return entries



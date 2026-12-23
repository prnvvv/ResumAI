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


def _group_certifications(lines: list[str]) -> list[list[str]]:
    continuation_re = re.compile(
        r"^\s*(?:credential|certification\s+(?:id|number|no\.?)|certificate\s+(?:id|number|no\.?)|"
        r"expiry|expires|expiration|valid\s+(?:until|through|till)|issued|issue\s+date|"
        r"url|link)\b",
        re.IGNORECASE,
    )
    groups: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        clean = line.strip()
        if not clean:
            continue
        is_continuation = bool(
            current
            and (
                continuation_re.match(clean)
                or _URL_RE.fullmatch(clean)
                or (_SINGLE_DATE_RE.fullmatch(clean) and not _is_bullet(clean))
            )
        )
        bullet = _is_bullet(clean)
        if bullet or not current or not is_continuation:
            if current and (bullet or not is_continuation):
                groups.append(current)
                current = [clean]
            elif not current:
                current = [clean]
            else:
                current.append(clean)
        else:
            current.append(clean)
    if current:
        groups.append(current)
    return groups


def _certification_entries(lines: list[str], confidence: float) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for group in _group_certifications(lines):
        header = group[0]
        all_text = "\n".join(group)
        clean = _strip_bullet(header)
        if not clean:
            continue
        start_date, end_date = _dates_in(clean)
        if re.search(r"\bexpir", clean, re.IGNORECASE):
            issue_date, expiry_date = start_date, end_date or start_date
        else:
            issue_date = start_date or end_date
            expiry_date = end_date if start_date else None
        for continuation in group[1:]:
            if re.search(r"\bexpir", continuation, re.IGNORECASE):
                _, continuation_expiry = _dates_in(continuation)
                if continuation_expiry:
                    expiry_date = continuation_expiry
        base = _strip_dates(clean)
        segments = [
            part.strip()
            for part in re.split(r"\s*[|\u2013\u2014]\s*|\s+-\s+|\s+by\s+|\s+from\s+", base)
            if part.strip()
        ]
        if len(segments) == 1 and "," in base:
            segments = [part.strip() for part in base.split(",") if part.strip()]
        name = segments[0] if segments else base
        issuer = segments[1] if len(segments) > 1 else None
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
                "name": name or clean,
                "issuer": issuer,
                "issue_date": issue_date,
                "expiry_date": expiry_date,
                "credential_id": id_match.group(1) if id_match else None,
                "credential_url": url_match.group(0) if url_match else None,
                "raw_text": all_text,
                "confidence": round(
                    min(confidence, 0.9 if len(segments) > 1 or issue_date else 0.78), 2
                ),
            }
        )
    return entries


def _group_projects(lines: list[str]) -> list[list[str]]:
    groups: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        bullet = _is_bullet(line)
        has_marker = bool(
            _DATE_RANGE_RE.search(line) or _SINGLE_DATE_RE.search(line) or _URL_RE.search(line)
        )
        new_header = bool(
            not bullet
            and current
            and (
                has_marker
                or (
                    any(_is_bullet(item) for item in current)
                    and len(line) <= 90
                    and not line.endswith((".", ","))
                )
            )
        )
        if new_header:
            groups.append(current)
            current = [line]
        elif not current:
            current = [line]
        else:
            current.append(line)
    if current:
        groups.append(current)
    return groups


def _project_entries(lines: list[str], confidence: float) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for group in _group_projects(lines):
        header = _strip_bullet(group[0])
        rest = group[1:]
        start_date, end_date = _dates_in(header)
        url_match = _URL_RE.search("\n".join(group))
        title = _strip_dates(_URL_RE.sub("", header))
        title = re.sub(r"\s+", " ", title).strip(" -\u2013\u2014|,;:")
        description_lines = [_strip_bullet(line) for line in rest if line.strip()]
        all_text = "\n".join(group)
        entries.append(
            {
                "title": title or header,
                "description": description_lines or [header],
                "technologies": _extract_technologies(all_text),
                "start_date": start_date,
                "end_date": end_date,
                "url": url_match.group(0) if url_match else None,
                "responsibilities": description_lines,
                "raw_text": all_text,
                "confidence": round(min(confidence, 0.9 if title else 0.78), 2),
            }
        )
    return entries


def _skill_entries(lines: list[str], confidence: float) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for line in lines:
        clean = _strip_bullet(line)
        if not clean:
            continue
        category: str | None = None
        values = clean
        if ":" in clean:
            category, values = clean.split(":", 1)
            category = category.strip() or None
        skills = [item.strip(" .;") for item in re.split(r",|;|\||•", values) if item.strip(" .;")]
        entries.append(
            {
                "category": category,
                "skills": skills,
                "raw_text": line,
                "confidence": round(min(confidence, 0.92 if category else 0.86), 2),
            }
        )
    return entries


def _split_bullet_items(lines: list[str]) -> list[list[str]]:
    items: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        bullet = _is_bullet(line)
        continuation = bool(current and not bullet and line[:1].islower())
        if bullet or not current or not continuation:
            if current:
                items.append(current)
            current = [line]
        else:
            current.append(line)
    if current:
        items.append(current)
    return items


def _list_entries(lines: list[str], confidence: float) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for item in _split_bullet_items(lines):
        text = " ".join(_strip_bullet(line) for line in item).strip()
        if not text:
            continue
        start_date, end_date = _dates_in(text)
        entries.append(
            {
                "title": _strip_dates(_strip_bullet(item[0])),
                "description": text,
                "date": end_date or start_date,
                "start_date": start_date,
                "end_date": end_date,
                "technologies": _extract_technologies(text),
                "raw_text": "\n".join(item),
                "confidence": round(min(confidence, 0.82), 2),
            }
        )
    return entries


def _summary_entries(lines: list[str], confidence: float) -> list[dict[str, Any]]:
    text = "\n".join(lines).strip()
    if not text:
        return []
    return [
        {
            "text": " ".join(lines),
            "raw_text": text,
            "confidence": round(min(confidence, 0.9), 2),
        }
    ]


def _language_entries(lines: list[str], confidence: float) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for line in lines:
        clean = _strip_bullet(line)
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


def _contact_entries(lines: list[str], confidence: float) -> list[dict[str, Any]]:
    text = "\n".join(lines).strip()
    if not text:
        return []
    links = _URL_RE.findall(text)
    emails = _EMAIL_RE.findall(text)
    phones = _find_phones(text)
    name = None
    for line in lines:
        if (
            line
            and not _EMAIL_RE.search(line)
            and not _find_phones(line)
            and not _URL_RE.search(line)
            and len(line) <= 80
            and not line.lower().startswith(("linkedin", "github"))
        ):
            name = line.strip()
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


def extract_entries(
    canonical_name: str, lines: list[str], confidence: float
) -> list[dict[str, Any]]:
    """Deterministically group section lines into section-specific entry objects."""
    cleaned = _clean_lines(lines)
    if not cleaned:
        return []
    if canonical_name in {
        "work_experience",
        "leadership_experience",
        "internships",
        "volunteering",
        "positions_of_responsibility",
        "research_experience",
    }:
        return _experience_entries(cleaned, confidence)
    if canonical_name == "education":
        return _education_entries(cleaned, confidence)
    if canonical_name == "certifications":
        return _certification_entries(cleaned, confidence)
    if canonical_name == "projects":
        return _project_entries(cleaned, confidence)
    if canonical_name == "technical_skills":
        return _skill_entries(cleaned, confidence)
    if canonical_name == "achievements":
        return _list_entries(cleaned, confidence)
    if canonical_name == "professional_summary":
        return _summary_entries(cleaned, confidence)
    if canonical_name == "languages":
        return _language_entries(cleaned, confidence)
    if canonical_name == "contact_information":
        return _contact_entries(cleaned, confidence)
    return _list_entries(cleaned, confidence)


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

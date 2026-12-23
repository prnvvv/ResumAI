from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.parsers.base import ParsedBlock, ParsedDocument

# Structural resume headings. Matching is deterministic and keyword-based; it is
# not an AI classification of the candidate's qualifications.
SECTION_KEYWORDS: dict[str, str] = {
    "summary": "Summary",
    "professional summary": "Summary",
    "career summary": "Summary",
    "executive summary": "Summary",
    "profile": "Profile",
    "professional profile": "Profile",
    "objective": "Objective",
    "career objective": "Objective",
    "education": "Education",
    "academic background": "Education",
    "academics": "Education",
    "experience": "Experience",
    "work experience": "Experience",
    "professional experience": "Experience",
    "employment history": "Experience",
    "employment": "Experience",
    "work history": "Experience",
    "internships": "Internships",
    "internship experience": "Internships",
    "projects": "Projects",
    "personal projects": "Projects",
    "academic projects": "Projects",
    "key projects": "Projects",
    "skills": "Skills",
    "technical skills": "Skills",
    "core skills": "Skills",
    "skills & interests": "Skills",
    "technologies": "Skills",
    "certifications": "Certifications",
    "certificates": "Certifications",
    "licenses & certifications": "Certifications",
    "achievements": "Achievements",
    "awards": "Achievements",
    "honors & awards": "Achievements",
    "honors and awards": "Achievements",
    "publications": "Publications",
    "research": "Research",
    "patents": "Patents",
    "volunteer": "Volunteer",
    "volunteering": "Volunteer",
    "volunteer experience": "Volunteer",
    "extracurricular": "Extracurricular",
    "extracurricular activities": "Extracurricular",
    "leadership": "Leadership",
    "leadership experience": "Leadership",
    "activities": "Activities",
    "interests": "Interests",
    "hobbies": "Interests",
    "languages": "Languages",
    "references": "References",
    "contact": "Contact",
    "personal information": "Contact",
}

_HEADING_TRIM = re.compile(r"^[\s\-–—•*#]+|[\s\-–—:]+$")  # noqa: RUF001
_WHITESPACE = re.compile(r"\s+")
_SENTENCE_PUNCTUATION = re.compile(r"[.!?]$")
_PREAMBLE_HEADING = "Header"
_MAX_HEADING_LENGTH = 64


@dataclass(slots=True)
class NormalizedTable:
    page_number: int | None
    rows: list[list[str]]


@dataclass(slots=True)
class NormalizedSection:
    heading: str
    content: str
    page_number: int | None


@dataclass(slots=True)
class NormalizedExtraction:
    raw_text: str
    pages: list[dict[str, object]] = field(default_factory=list)
    sections: list[NormalizedSection] = field(default_factory=list)
    tables: list[NormalizedTable] = field(default_factory=list)


def _clean_heading_text(text: str) -> str:
    return _WHITESPACE.sub(" ", _HEADING_TRIM.sub("", text)).strip()


def match_section_heading(text: str) -> str | None:
    """Return the canonical heading when a line looks like a resume section title."""
    cleaned = _clean_heading_text(text)
    if not cleaned or len(cleaned) > _MAX_HEADING_LENGTH:
        return None
    if _SENTENCE_PUNCTUATION.search(cleaned):
        return None
    key = cleaned.lower().replace("&", "and")
    key = re.sub(r"[^a-z0-9 ]", "", key)
    key = _WHITESPACE.sub(" ", key).strip()
    direct = SECTION_KEYWORDS.get(key)
    if direct:
        return direct
    # Allow decorated headings such as "Education Background" only when the
    # line is a short all-caps or known keyword phrase with an extra word.
    return None


def _is_visually_heading(block: ParsedBlock) -> bool:
    cleaned = _clean_heading_text(block.text)
    if not cleaned:
        return False
    style = (block.style or "").lower()
    if style.startswith("heading") or style in {"title", "subtitle"}:
        return True
    if block.is_bold and len(cleaned) <= _MAX_HEADING_LENGTH:
        return True
    if (
        cleaned.isupper()
        and 3 <= len(cleaned) <= _MAX_HEADING_LENGTH
        and any(c.isalpha() for c in cleaned)
    ):
        return True
    return bool(block.font_size and block.font_size >= 13.0)


def _heading_for_block(block: ParsedBlock) -> str | None:
    canonical = match_section_heading(block.text)
    if not canonical:
        return None
    style = (block.style or "").lower()
    if style.startswith("heading") or style in {"title", "subtitle"}:
        return canonical
    if _is_visually_heading(block):
        return canonical
    # A bare keyword line on its own is still a strong structural signal.
    cleaned = _clean_heading_text(block.text)
    key = cleaned.lower().rstrip(":")
    if key in SECTION_KEYWORDS and len(cleaned) <= 40:
        return canonical
    return None


def _table_text(rows: list[list[str]]) -> str:
    return "\n".join(
        " | ".join(cell.strip() for cell in row) for row in rows if any(c.strip() for c in row)
    )


def _raw_text(blocks: list[ParsedBlock]) -> str:
    parts: list[str] = []
    for block in blocks:
        if block.kind == "table" and block.rows is not None:
            text = _table_text(block.rows)
        else:
            text = block.text.strip()
        if text:
            parts.append(text)
    return "\n\n".join(parts)


def normalize_document(document: ParsedDocument) -> NormalizedExtraction:
    """Convert parser output into the standardized extraction schema."""
    pages = [{"page_number": page.page_number, "text": page.text} for page in document.pages]
    tables: list[NormalizedTable] = []
    sections: list[NormalizedSection] = []

    preamble_lines: list[str] = []
    preamble_page: int | None = None
    current_heading: str | None = None
    current_lines: list[str] = []
    current_page: int | None = None

    def flush() -> None:
        nonlocal current_heading, current_lines, current_page
        if current_heading is None:
            return
        content = "\n".join(line for line in current_lines if line).strip()
        sections.append(
            NormalizedSection(heading=current_heading, content=content, page_number=current_page)
        )
        current_heading = None
        current_lines = []
        current_page = None

    for block in document.blocks:
        if block.kind == "table" and block.rows is not None:
            clean_rows = [[cell.strip() for cell in row] for row in block.rows]
            tables.append(NormalizedTable(page_number=block.page_number, rows=clean_rows))
            table_text = _table_text(clean_rows)
            if current_heading is not None:
                current_lines.append(table_text)
            elif table_text:
                preamble_lines.append(table_text)
                if preamble_page is None:
                    preamble_page = block.page_number
            continue

        text = _WHITESPACE.sub(" ", block.text).strip()
        if not text:
            continue
        heading = _heading_for_block(block)
        if heading:
            flush()
            current_heading = heading
            current_page = block.page_number
            continue
        if current_heading is not None:
            current_lines.append(text)
        else:
            preamble_lines.append(text)
            if preamble_page is None:
                preamble_page = block.page_number

    flush()

    if preamble_lines:
        sections.insert(
            0,
            NormalizedSection(
                heading=_PREAMBLE_HEADING,
                content="\n".join(preamble_lines).strip(),
                page_number=preamble_page,
            ),
        )

    return NormalizedExtraction(
        raw_text=_raw_text(document.blocks),
        pages=pages,
        sections=sections,
        tables=tables,
    )

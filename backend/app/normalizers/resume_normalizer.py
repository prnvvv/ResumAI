from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.normalizers.section_entries import (
    extract_entries,
    heuristic_section_for_line,
)
from app.normalizers.section_taxonomy import (
    SectionDefinition,
    clean_heading_text,
    definition_for,
    match_heading_line,
)
from app.parsers.base import ParsedBlock, ParsedDocument

_WHITESPACE = re.compile(r"\s+")
_SENTENCE_END = re.compile(r"[.!?]$")
_MAX_HEADING_LENGTH = 72
_ACTION_CONTINUATION_RE = re.compile(
    r"^(?:built|developed|implemented|designed|created|led|managed|improved|optimized|"
    r"reduced|increased|automated|maintained|collaborated|coordinated|organized|"
    r"architected|engineered|delivered|launched|achieved|won|published|presented|"
    r"authored|contributed|supported|assisted|analy[sz]ed|researched|mentored|"
    r"taught|volunteered|streamlined|migrated|deployed|tested|analyzed)\b",
    re.IGNORECASE,
)
_BULLET_START = re.compile(r"^\s*(?:[-\u2013\u2014•*●○▪▫](?:\s+|$)|(?:\d+|[a-z])[.)]\s+)", re.I)
_EXPERIENCE_LIKE = frozenset(
    {
        "work_experience",
        "leadership_experience",
        "internships",
        "volunteering",
        "positions_of_responsibility",
        "research_experience",
    }
)


@dataclass(slots=True)
class NormalizedTable:
    page_number: int | None
    rows: list[list[str]]


@dataclass(slots=True)
class NormalizedSection:
    heading: str
    content: str
    page_number: int | None
    canonical_name: str = "unclassified"
    raw_text: str = ""
    entries: list[dict[str, Any]] = field(default_factory=list)
    page_start: int | None = None
    page_end: int | None = None
    detection_method: str = "unknown"
    confidence: float = 0.0


@dataclass(slots=True)
class NormalizedExtraction:
    raw_text: str
    pages: list[dict[str, object]] = field(default_factory=list)
    sections: list[NormalizedSection] = field(default_factory=list)
    tables: list[NormalizedTable] = field(default_factory=list)
    unclassified_content: list[dict[str, Any]] = field(default_factory=list)
    candidate_headings: list[str] = field(default_factory=list)


@dataclass(slots=True)
class _Element:
    kind: str  # "line" or "table"
    text: str
    page_number: int | None
    style: str | None = None
    is_bold: bool = False
    font_size: float | None = None
    bbox: tuple[float, float, float, float] | None = None
    rows: list[list[str]] | None = None


@dataclass(slots=True)
class _DetectedHeading:
    definition: SectionDefinition
    heading: str
    inline_content: str | None
    detection_method: str
    confidence: float


def _clean_inline(text: str) -> str:
    return _WHITESPACE.sub(" ", text).strip()


def _is_visually_heading(element: _Element) -> bool:
    text = clean_heading_text(element.text)
    if not text or len(text) > _MAX_HEADING_LENGTH:
        return False
    style = (element.style or "").lower()
    if style.startswith("heading") or style in {"title", "subtitle"}:
        return True
    if element.is_bold and len(text) <= _MAX_HEADING_LENGTH:
        return True
    if (
        text.isupper()
        and 2 <= len(text) <= _MAX_HEADING_LENGTH
        and any(character.isalpha() for character in text)
    ):
        return True
    return bool(element.font_size is not None and element.font_size >= 13.0)


def _is_heading_style(element: _Element) -> bool:
    style = (element.style or "").lower()
    return style.startswith("heading") or style in {"title", "subtitle"}


def _match_single_heading(element: _Element) -> _DetectedHeading | None:
    cleaned = clean_heading_text(element.text)
    if not cleaned or len(cleaned) > _MAX_HEADING_LENGTH:
        return None
    if _SENTENCE_END.search(cleaned):
        return None
    matched = match_heading_line(cleaned)
    if matched is None:
        return None
    definition, heading, inline_content = matched
    if inline_content is not None:
        # Inline headings need a visual heading cue so ordinary content such as
        # "Languages: Python, SQL" inside a skills block is not promoted.
        if not _is_visually_heading(element):
            return None
        method = "inline_heading"
        confidence = 0.92
    elif _is_heading_style(element) or (element.style or "").lower() in {"title", "subtitle"}:
        method = "heading_match"
        confidence = 0.99
    elif _is_visually_heading(element):
        method = "heading_match"
        confidence = 0.95
    else:
        method = "heading_match"
        confidence = 0.88
    return _DetectedHeading(definition, heading, inline_content, method, confidence)


def _can_merge_heading_parts(first: _Element, second: _Element) -> bool:
    first_text = clean_heading_text(first.text)
    second_text = clean_heading_text(second.text)
    if not first_text or not second_text:
        return False
    if first_text.endswith((".", ",", ";")) or second_text.endswith((".", ",", ";")):
        return False
    if len(first_text) > 44 or len(second_text) > 44:
        return False
    if _is_visually_heading(first) or _is_visually_heading(second):
        return True
    if _match_single_heading(first) is not None or _match_single_heading(second) is not None:
        return True
    # Short title-cased fragments such as "Positions" / "of" / "Responsibility".
    return len(first_text.split()) <= 3 and len(second_text.split()) <= 3


def _detect_heading_at(
    elements: list[_Element], index: int
) -> tuple[_DetectedHeading | None, int]:
    element = elements[index]
    if element.kind != "line":
        return None, 1
    single = _match_single_heading(element)
    if single is not None and single.inline_content is not None:
        return single, 1

    # Merge headings split across multiple consecutive lines, for example
    # "Work" + "Experience" or "Positions" + "of" + "Responsibility".
    combined_text = clean_heading_text(element.text)
    consumed = 1
    best: _DetectedHeading | None = single
    for lookahead in range(1, 3):
        next_index = index + lookahead
        if next_index >= len(elements):
            break
        next_element = elements[next_index]
        if next_element.kind != "line":
            break
        if not _can_merge_heading_parts(element, next_element):
            break
        candidate_text = clean_heading_text(f"{combined_text} {next_element.text}")
        if len(candidate_text) > _MAX_HEADING_LENGTH:
            break
        if _SENTENCE_END.search(candidate_text):
            break
        combined_text = candidate_text
        combined_element = _Element(
            kind="line",
            text=candidate_text,
            page_number=element.page_number,
            style=element.style or next_element.style,
            is_bold=element.is_bold or next_element.is_bold,
            font_size=element.font_size or next_element.font_size,
            bbox=element.bbox,
        )
        matched = _match_single_heading(combined_element)
        if matched is not None and matched.inline_content is None:
            consumed = lookahead + 1
            best = _DetectedHeading(
                definition=matched.definition,
                heading=matched.heading,
                inline_content=None,
                detection_method=matched.detection_method,
                confidence=matched.confidence,
            )
            break
    return best, consumed


def _table_text(rows: list[list[str]]) -> str:
    return "\n".join(
        " | ".join(cell.strip() for cell in row)
        for row in rows
        if any(cell.strip() for cell in row)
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


def _flatten_blocks(blocks: list[ParsedBlock]) -> list[_Element]:
    elements: list[_Element] = []
    for block in blocks:
        if block.kind == "table" and block.rows is not None:
            rows = [[cell.strip() for cell in row] for row in block.rows]
            text = _table_text(rows)
            if text:
                elements.append(
                    _Element(
                        kind="table",
                        text=text,
                        page_number=block.page_number,
                        bbox=block.bbox,
                        rows=rows,
                    )
                )
            continue
        lines = block.text.splitlines() or [block.text]
        for raw_line in lines:
            text = _clean_inline(raw_line)
            if not text:
                continue
            elements.append(
                _Element(
                    kind="line",
                    text=text,
                    page_number=block.page_number,
                    style=block.style,
                    is_bold=block.is_bold,
                    font_size=block.font_size,
                    bbox=block.bbox,
                )
            )
    return elements


def _join_lines(lines: list[str]) -> str:
    return "\n".join(line for line in lines if line).strip()


def _page_bounds(pages: list[int | None]) -> tuple[int | None, int | None]:
    values = [page for page in pages if page is not None]
    if not values:
        return None, None
    return min(values), max(values)


def _make_section(
    *,
    heading: str,
    canonical_name: str,
    lines: list[str],
    pages: list[int | None],
    detection_method: str,
    confidence: float,
) -> NormalizedSection:
    raw = _join_lines(lines)
    page_start, page_end = _page_bounds(pages)
    entries = extract_entries(canonical_name, lines, confidence)
    return NormalizedSection(
        heading=heading,
        content=raw,
        page_number=page_start,
        canonical_name=canonical_name,
        raw_text=raw,
        entries=entries,
        page_start=page_start,
        page_end=page_end,
        detection_method=detection_method,
        confidence=round(max(0.0, min(confidence, 1.0)), 2),
    )


def _heuristic_should_continue(
    line: str,
    guess: tuple[str, float] | None,
    current_canonical: str | None,
) -> bool:
    if current_canonical is None:
        return False
    stripped = line.strip()
    if not stripped:
        return False
    if _BULLET_START.match(stripped):
        # A bullet normally belongs to the entry/section that precedes it.
        return True
    if (
        current_canonical in _EXPERIENCE_LIKE
        and _ACTION_CONTINUATION_RE.match(stripped)
        and (guess is None or guess[0] == "projects")
    ):
        return True
    return bool(stripped[:1].islower() and guess is None)


def _normalize_heuristic(elements: list[_Element]) -> tuple[list[NormalizedSection], list[dict[str, Any]]]:
    sections: list[NormalizedSection] = []
    unclassified: list[dict[str, Any]] = []

    current_canonical: str | None = None
    current_lines: list[str] = []
    current_pages: list[int | None] = []
    current_confidences: list[float] = []

    def flush() -> None:
        nonlocal current_canonical, current_lines, current_pages, current_confidences
        if current_canonical is None or not current_lines:
            current_canonical = None
            current_lines = []
            current_pages = []
            current_confidences = []
            return
        confidence = round(min(max(current_confidences, default=0.55), 0.68), 2)
        definition = definition_for(current_canonical)
        sections.append(
            _make_section(
                heading=definition.label,
                canonical_name=current_canonical,
                lines=current_lines,
                pages=current_pages,
                detection_method="heuristic",
                confidence=confidence,
            )
        )
        current_canonical = None
        current_lines = []
        current_pages = []
        current_confidences = []

    for element in elements:
        if element.kind == "table":
            flush()
            unclassified.append(
                {
                    "raw_text": element.text,
                    "page_number": element.page_number,
                    "reason": "no_section_match",
                }
            )
            continue
        line = element.text
        guess = heuristic_section_for_line(line)
        if current_canonical is not None and (
            (guess is None or guess[0] != current_canonical)
            and _heuristic_should_continue(line, guess, current_canonical)
        ):
            current_lines.append(line)
            current_pages.append(element.page_number)
            current_confidences.append(guess[1] if guess is not None else 0.6)
            continue
        if guess is None:
            flush()
            unclassified.append(
                {
                    "raw_text": line,
                    "page_number": element.page_number,
                    "reason": "no_section_match",
                }
            )
            continue
        canonical, confidence = guess
        if canonical != current_canonical:
            flush()
            current_canonical = canonical
        current_lines.append(line)
        current_pages.append(element.page_number)
        current_confidences.append(confidence)

    flush()
    return sections, unclassified


def normalize_document(document: ParsedDocument) -> NormalizedExtraction:
    """Convert parser output into the standardized structured extraction schema."""
    pages = [{"page_number": page.page_number, "text": page.text} for page in document.pages]
    tables: list[NormalizedTable] = []
    elements = _flatten_blocks(document.blocks)
    for element in elements:
        if element.kind == "table" and element.rows is not None:
            tables.append(NormalizedTable(page_number=element.page_number, rows=element.rows))

    # Detect explicit headings and segment content without reordering anything.
    preamble_elements: list[_Element] = []
    raw_sections: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    candidate_headings: list[str] = []

    index = 0
    while index < len(elements):
        element = elements[index]
        if element.kind == "table":
            if current is None:
                preamble_elements.append(element)
            else:
                current["elements"].append(element)
            index += 1
            continue
        detected, consumed = _detect_heading_at(elements, index)
        if detected is not None:
            if current is not None:
                raw_sections.append(current)
            candidate_headings.append(detected.heading)
            current = {
                "definition": detected.definition,
                "heading": detected.heading,
                "detection_method": detected.detection_method,
                "confidence": detected.confidence,
                "heading_page": element.page_number,
                "elements": [],
            }
            if detected.inline_content:
                current["elements"].append(
                    _Element(
                        kind="line",
                        text=_clean_inline(detected.inline_content),
                        page_number=element.page_number,
                    )
                )
            index += consumed
            continue
        if current is None:
            preamble_elements.append(element)
        else:
            current["elements"].append(element)
        index += 1
    if current is not None:
        raw_sections.append(current)

    sections: list[NormalizedSection] = []
    unclassified_content: list[dict[str, Any]] = []

    if not raw_sections:
        sections, unclassified_content = _normalize_heuristic(elements)
    else:
        if preamble_elements:
            preamble_lines = [element.text for element in preamble_elements]
            preamble_pages = [element.page_number for element in preamble_elements]
            if any(line.strip() for line in preamble_lines):
                sections.append(
                    _make_section(
                        heading="Header",
                        canonical_name="contact_information",
                        lines=preamble_lines,
                        pages=preamble_pages,
                        detection_method="preamble",
                        confidence=0.85,
                    )
                )
        for raw_section in raw_sections:
            section_elements: list[_Element] = raw_section["elements"]
            lines = [element.text for element in section_elements]
            section_pages = [raw_section["heading_page"], *(e.page_number for e in section_elements)]
            sections.append(
                _make_section(
                    heading=raw_section["heading"],
                    canonical_name=raw_section["definition"].canonical_name,
                    lines=lines,
                    pages=section_pages,
                    detection_method=raw_section["detection_method"],
                    confidence=raw_section["confidence"],
                )
            )

    return NormalizedExtraction(
        raw_text=_raw_text(document.blocks),
        pages=pages,
        sections=sections,
        tables=tables,
        unclassified_content=unclassified_content,
        candidate_headings=candidate_headings,
    )

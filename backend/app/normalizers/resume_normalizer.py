from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.normalizers.section_entries import (
    LineFeature,
    build_subsections,
    extract_entries,
    has_contact_details,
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
_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
_MAX_HEADING_LENGTH = 96
_ACTION_CONTINUATION_RE = re.compile(
    r"^(?:built|developed|implemented|designed|created|led|managed|improved|optimized|"
    r"reduced|increased|automated|maintained|collaborated|coordinated|organized|"
    r"architected|engineered|delivered|launched|achieved|won|published|presented|"
    r"authored|contributed|supported|assisted|analy[sz]ed|researched|mentored|"
    r"taught|volunteered|streamlined|migrated|deployed|tested|analyzed)\b",
    re.IGNORECASE,
)
_BULLET_START = re.compile(r"^\s*(?:[-\u2013\u2014•*●○▪▫](?:\s+|$)|(?:\d+|[a-z])[.)]\s+)", re.I)
_HEADER_TITLE_RE = re.compile(
    r"\b(?:engineer|developer|programmer|scientist|analyst|designer|architect|"
    r"administrator|consultant|intern|student|researcher|manager|lead|director|"
    r"specialist|coordinator|associate|assistant|fellow|scholar|undergraduate|"
    r"graduate|candidate|professional|technologist|strategist|educator|founder|"
    r"co-founder|owner|officer|executive|technician|writer|editor|instructor|"
    r"mentor|tutor)\b",
    re.IGNORECASE,
)
_NON_NAME_PARTICLES = frozenset(
    {"de", "del", "della", "der", "di", "da", "dos", "van", "von", "bin", "al", "el", "la", "le"}
)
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
    subsections: list[dict[str, Any]] = field(default_factory=list)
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
    column_index: int | None = None


@dataclass(slots=True)
class _DetectedHeading:
    definition: SectionDefinition
    heading: str
    inline_content: str | None
    detection_method: str
    confidence: float


def _clean_inline(text: str) -> str:
    return _WHITESPACE.sub(" ", text).strip()


def _estimate_body_font_size(elements: list[_Element]) -> float | None:
    weighted: list[tuple[float, int]] = []
    for element in elements:
        if (
            element.kind == "line"
            and element.font_size is not None
            and element.font_size > 0
            and element.text.strip()
        ):
            weighted.append((round(element.font_size, 2), len(element.text.strip())))
    if not weighted:
        return None
    weighted.sort(key=lambda item: item[0])
    total = sum(weight for _, weight in weighted)
    running = 0
    for size, weight in weighted:
        running += weight
        if running >= total / 2:
            return size
    return weighted[-1][0]


def _is_strong_heading_cue(element: _Element, body_font_size: float | None) -> bool:
    style = (element.style or "").lower()
    if style.startswith("heading") or style in {"title", "subtitle"}:
        return True
    if element.font_size is not None:
        if body_font_size is not None and body_font_size > 0:
            if element.font_size >= body_font_size * 1.15:
                return True
        elif element.font_size >= 13.0:
            return True
    text = clean_heading_text(element.text)
    return bool(
        text
        and text.isupper()
        and 2 <= len(text) <= _MAX_HEADING_LENGTH
        and any(character.isalpha() for character in text)
    )


def _is_visually_heading(element: _Element, body_font_size: float | None = None) -> bool:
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
    if element.font_size is not None:
        if body_font_size is not None and body_font_size > 0:
            return element.font_size >= body_font_size * 1.15
        return element.font_size >= 13.0
    return False


def _is_heading_style(element: _Element) -> bool:
    style = (element.style or "").lower()
    return style.startswith("heading") or style in {"title", "subtitle"}


def _match_single_heading(
    element: _Element, body_font_size: float | None = None
) -> _DetectedHeading | None:
    cleaned = clean_heading_text(element.text)
    if not cleaned or len(cleaned) > _MAX_HEADING_LENGTH:
        return None
    matched = match_heading_line(cleaned)
    if matched is None:
        return None
    definition, heading, inline_content = matched
    if inline_content is not None:
        # Inline headings need a visual heading cue so ordinary content such as
        # "Languages: Python, SQL" inside a skills block is not promoted.
        if not _is_visually_heading(element, body_font_size):
            return None
        method = "inline_heading"
        confidence = 0.92
    elif _is_heading_style(element) or (element.style or "").lower() in {"title", "subtitle"}:
        method = "heading_match"
        confidence = 0.99
    elif _is_visually_heading(element, body_font_size):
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
    if first_text.endswith((",", ";")) or second_text.endswith((",", ";")):
        return False
    if len(first_text) > 44 or len(second_text) > 44:
        return False
    if _is_visually_heading(first) or _is_visually_heading(second):
        return True
    if _match_single_heading(first) is not None or _match_single_heading(second) is not None:
        return True
    # Short title-cased fragments such as "Positions" / "of" / "Responsibility".
    return len(first_text.split()) <= 3 and len(second_text.split()) <= 3


def _heading_parts_adjacent(first: _Element, second: _Element) -> bool:
    if first.page_number != second.page_number:
        return False
    if first.column_index != second.column_index:
        return False
    if first.bbox is not None and second.bbox is not None:
        gap = second.bbox[1] - first.bbox[3]
        line_height = max(
            first.bbox[3] - first.bbox[1],
            second.bbox[3] - second.bbox[1],
            1.0,
        )
        return -line_height <= gap <= line_height * 3.0
    return True


def _detect_heading_at(
    elements: list[_Element],
    index: int,
    body_font_size: float | None = None,
) -> tuple[_DetectedHeading | None, int]:
    element = elements[index]
    if element.kind != "line":
        return None, 1
    single = _match_single_heading(element, body_font_size)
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
        if not _heading_parts_adjacent(element, next_element):
            break
        if not _can_merge_heading_parts(element, next_element):
            break
        candidate_text = clean_heading_text(f"{combined_text} {next_element.text}")
        if len(candidate_text) > _MAX_HEADING_LENGTH:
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
            column_index=element.column_index,
        )
        matched = _match_single_heading(combined_element, body_font_size)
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


def _is_layout_table(rows: list[list[str]]) -> bool:
    """Detect multi-column page layout tables rather than data tables."""
    if len(rows) < 2 or max((len(row) for row in rows), default=0) < 2:
        return False
    heading_cells = 0
    heading_columns: set[int] = set()
    for row in rows:
        for column, cell in enumerate(row):
            for raw_line in cell.splitlines():
                cleaned = clean_heading_text(raw_line)
                if (
                    cleaned
                    and len(cleaned) <= _MAX_HEADING_LENGTH
                    and match_heading_line(cleaned) is not None
                ):
                    heading_cells += 1
                    heading_columns.add(column)
                    break
    return heading_cells >= 2 and len(heading_columns) >= 2


def _expand_layout_table(block: ParsedBlock, rows: list[list[str]]) -> list[_Element]:
    expanded: list[_Element] = []
    column_count = max((len(row) for row in rows), default=0)
    for column in range(column_count):
        for row in rows:
            if column >= len(row):
                continue
            cell = row[column]
            for raw_line in cell.splitlines() or [cell]:
                text = _clean_inline(raw_line)
                if not text:
                    continue
                column_index = (
                    column
                    if block.column_index is None
                    else column_count * block.column_index + column
                )
                expanded.append(
                    _Element(
                        kind="line",
                        text=text,
                        page_number=block.page_number,
                        bbox=block.bbox,
                        column_index=column_index,
                    )
                )
    return expanded


def _flatten_blocks(blocks: list[ParsedBlock]) -> list[_Element]:
    elements: list[_Element] = []
    for block in blocks:
        if block.kind == "table" and block.rows is not None:
            rows = [[cell.strip() for cell in row] for row in block.rows]
            if _is_layout_table(rows):
                elements.extend(_expand_layout_table(block, rows))
                continue
            text = _table_text(rows)
            if text:
                elements.append(
                    _Element(
                        kind="table",
                        text=text,
                        page_number=block.page_number,
                        bbox=block.bbox,
                        rows=rows,
                        column_index=block.column_index,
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
                    column_index=block.column_index,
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
    elements: list[_Element] | None = None,
) -> NormalizedSection:
    raw = _join_lines(lines)
    page_start, page_end = _page_bounds(pages)
    features: list[LineFeature] | None = None
    if elements is not None and len(elements) == len(lines):
        features = [
            LineFeature(
                text=element.text,
                page_number=element.page_number,
                bbox=element.bbox,
                column_index=element.column_index,
                style=element.style,
                is_bold=element.is_bold,
                font_size=element.font_size,
            )
            for element in elements
        ]
    entries = extract_entries(canonical_name, lines, confidence, features=features)
    return NormalizedSection(
        heading=heading,
        content=raw,
        page_number=page_start,
        canonical_name=canonical_name,
        raw_text=raw,
        entries=entries,
        subsections=build_subsections(canonical_name, entries),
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


@dataclass(slots=True)
class _HeadingOccurrence:
    index: int
    consumed: int
    detected: _DetectedHeading


def _should_suppress_subsection_heading(
    detected: _DetectedHeading,
    element: _Element,
    current_canonical: str | None,
    body_font_size: float | None,
) -> bool:
    if current_canonical != "technical_skills":
        return False
    if detected.definition.canonical_name not in {"languages", "technical_skills"}:
        return False
    return not _is_strong_heading_cue(element, body_font_size)


def _find_heading_occurrences(
    elements: list[_Element],
    body_font_size: float | None = None,
) -> list[_HeadingOccurrence]:
    occurrences: list[_HeadingOccurrence] = []
    index = 0
    current_canonical: str | None = None
    while index < len(elements):
        element = elements[index]
        if element.kind == "line":
            detected, consumed = _detect_heading_at(elements, index, body_font_size)
            if detected is not None and _should_suppress_subsection_heading(
                detected, element, current_canonical, body_font_size
            ):
                detected = None
            if detected is not None:
                occurrences.append(
                    _HeadingOccurrence(index=index, consumed=consumed, detected=detected)
                )
                current_canonical = detected.definition.canonical_name
                index += consumed
                continue
        index += 1
    return occurrences


def _element_layout_key(
    indexed_element: tuple[int, _Element],
) -> tuple[int, float, float, int]:
    index, element = indexed_element
    page_number = element.page_number if element.page_number is not None else 0
    if element.bbox is not None:
        center_y = (element.bbox[1] + element.bbox[3]) / 2.0
        return (page_number, round(center_y, 1), round(element.bbox[0], 1), index)
    return (page_number, float(index), 0.0, index)


def _is_header_name_like(text: str) -> bool:
    cleaned = clean_heading_text(text)
    if not cleaned or len(cleaned) > 90 or _BULLET_START.match(cleaned):
        return False
    if _SENTENCE_END.search(cleaned) or _YEAR_RE.search(cleaned):
        return False
    if any(marker in cleaned for marker in (",", ";", ":", "|", "@", "/")):
        return False
    words = cleaned.split()
    if not 1 <= len(words) <= 6:
        return False
    if any(character.isdigit() for character in cleaned):
        return False
    # Names are either ALL CAPS or title-cased (allowing name particles/initials).
    for word in words:
        stripped = word.strip(".-'")
        if not stripped:
            return False
        if word.lower() in _NON_NAME_PARTICLES:
            continue
        if stripped.startswith("(") or stripped.endswith(")"):
            return False
        if not stripped[0].isupper():
            return False
    guess = heuristic_section_for_line(cleaned)
    return not (guess is not None and guess[0] != "contact_information")


def _is_header_title_like(text: str) -> bool:
    cleaned = clean_heading_text(text)
    if not cleaned or len(cleaned) > 90 or _BULLET_START.match(cleaned):
        return False
    if _SENTENCE_END.search(cleaned) or _YEAR_RE.search(cleaned):
        return False
    if any(marker in cleaned for marker in ("|", " at ", " @ ", ":", ",", ";", "/")):
        return False
    words = cleaned.split()
    if not 1 <= len(words) <= 5:
        return False
    if not _HEADER_TITLE_RE.search(cleaned):
        return False
    if re.search(r"\b(?!engineering\b)[A-Za-z]+ing\b", cleaned, re.IGNORECASE):
        return False
    guess = heuristic_section_for_line(cleaned)
    return not (guess is not None and guess[0] != "contact_information")


def _is_location_like(text: str) -> bool:
    cleaned = clean_heading_text(text)
    if not cleaned or len(cleaned) > 80 or "," not in cleaned:
        return False
    if _SENTENCE_END.search(cleaned) or _YEAR_RE.search(cleaned) or _BULLET_START.match(cleaned):
        return False
    if has_contact_details(cleaned):
        return False
    if _HEADER_TITLE_RE.search(cleaned):
        return False
    if any(marker in cleaned for marker in ("|", ";", ":", "@", "/")):
        return False
    words = [word.strip(".-'") for word in re.split(r"[,\s]+", cleaned) if word.strip(".-'")]
    if not 1 <= len(words) <= 5:
        return False
    for word in words:
        if not word:
            return False
        if word.isupper() and len(word) <= 3:
            continue
        if not word[:1].isupper() or not word[1:].islower():
            return False
    return True


def _is_contact_placeholder(text: str) -> bool:
    cleaned = clean_heading_text(text)
    if not cleaned or len(cleaned) > 80 or _SENTENCE_END.search(cleaned) or _YEAR_RE.search(cleaned):
        return False
    words = cleaned.lower().split()
    return 1 <= len(words) <= 5 and any(
        keyword in words
        for keyword in ("portfolio", "website", "link", "homepage", "website-link")
    )


def _classify_preamble_elements(
    elements: list[_Element],
) -> tuple[list[_Element], list[_Element]]:
    """Split top-of-resume content into header fields and unclassified content."""
    header_elements: list[_Element] = []
    unclassified_elements: list[_Element] = []
    seen_name = False
    for element in elements:
        if element.kind != "line":
            unclassified_elements.append(element)
            continue
        if (
            has_contact_details(element.text)
            or _is_location_like(element.text)
            or _is_contact_placeholder(element.text)
        ):
            header_elements.append(element)
            continue
        if not seen_name and _is_header_name_like(element.text):
            seen_name = True
            header_elements.append(element)
            continue
        if _is_header_title_like(element.text):
            header_elements.append(element)
            continue
        unclassified_elements.append(element)
    return header_elements, unclassified_elements


def normalize_document(document: ParsedDocument) -> NormalizedExtraction:
    """Convert parser output into the standardized structured extraction schema."""
    pages = [{"page_number": page.page_number, "text": page.text} for page in document.pages]
    tables: list[NormalizedTable] = []
    elements = _flatten_blocks(document.blocks)
    for block in document.blocks:
        if block.kind != "table" or block.rows is None:
            continue
        rows = [[cell.strip() for cell in row] for row in block.rows]
        if _is_layout_table(rows):
            continue
        tables.append(NormalizedTable(page_number=block.page_number, rows=rows))

    body_font_size = _estimate_body_font_size(elements)
    heading_occurrences = _find_heading_occurrences(elements, body_font_size)
    if not heading_occurrences:
        heuristic_sections, heuristic_unclassified = _normalize_heuristic(elements)
        return NormalizedExtraction(
            raw_text=_raw_text(document.blocks),
            pages=pages,
            sections=heuristic_sections,
            tables=tables,
            unclassified_content=heuristic_unclassified,
            candidate_headings=[],
        )

    # Pull header/contact blocks from the top of every column on the first page,
    # even when a narrow column would otherwise place them after another column's
    # first section heading in column-major reading order.
    first_page = min(
        (element.page_number for element in elements if element.page_number is not None),
        default=None,
    )

    def is_first_page(element: _Element) -> bool:
        return first_page is None or element.page_number in (None, first_page)

    first_heading_by_column: dict[int | None, int] = {}
    global_first_heading = min(
        (occurrence.index for occurrence in heading_occurrences),
        default=len(elements),
    )
    global_heading_element = (
        elements[global_first_heading] if global_first_heading < len(elements) else None
    )
    for occurrence in heading_occurrences:
        heading_element = elements[occurrence.index]
        if not is_first_page(heading_element):
            continue
        column = heading_element.column_index
        existing_index = first_heading_by_column.get(column)
        if existing_index is None or occurrence.index < existing_index:
            first_heading_by_column[column] = occurrence.index

    candidate_indices: set[int] = set()
    for element_index, element in enumerate(elements):
        if not is_first_page(element):
            continue
        if element.column_index in first_heading_by_column:
            threshold = first_heading_by_column[element.column_index]
            if element_index < threshold:
                candidate_indices.add(element_index)
            continue
        # A narrow side column may contain no heading of its own. Only lines
        # lying above the first global heading are preamble there; later
        # right-aligned annotations belong to sections in the main column.
        if (
            global_heading_element is not None
            and element.bbox is not None
            and global_heading_element.bbox is not None
            and element.page_number == global_heading_element.page_number
        ):
            if element.bbox[1] < global_heading_element.bbox[1] - 1.0:
                candidate_indices.add(element_index)
            continue
        if element_index < global_first_heading:
            candidate_indices.add(element_index)

    candidate_elements = [
        elements[index]
        for index in sorted(
            candidate_indices,
            key=lambda index: _element_layout_key((index, elements[index])),
        )
    ]
    remaining_elements = [
        element for index, element in enumerate(elements) if index not in candidate_indices
    ]
    remaining_occurrences = _find_heading_occurrences(remaining_elements, body_font_size)

    raw_sections: list[dict[str, Any]] = []
    current_raw_section: dict[str, Any] | None = None
    active_by_column: dict[int, dict[str, Any]] = {}
    leftover_preamble: list[_Element] = []
    candidate_headings: list[str] = []
    occurrence_by_index = {
        heading_occurrence.index: heading_occurrence
        for heading_occurrence in remaining_occurrences
    }
    multi_column_pages = {
        element.page_number
        for element in remaining_elements
        if element.column_index is not None and element.column_index > 0
    }
    index = 0
    while index < len(remaining_elements):
        element = remaining_elements[index]
        next_occurrence = occurrence_by_index.get(index)
        if next_occurrence is not None:
            detected = next_occurrence.detected
            section_data: dict[str, Any] = {
                "definition": detected.definition,
                "heading": detected.heading,
                "detection_method": detected.detection_method,
                "confidence": detected.confidence,
                "heading_page": element.page_number,
                "elements": [],
            }
            raw_sections.append(section_data)
            candidate_headings.append(detected.heading)
            current_raw_section = section_data
            if element.column_index is None:
                active_by_column.clear()
            elif element.page_number in multi_column_pages:
                active_by_column[element.column_index] = section_data
            if detected.inline_content:
                section_elements: list[_Element] = section_data["elements"]
                section_elements.append(
                    _Element(
                        kind="line",
                        text=_clean_inline(detected.inline_content),
                        page_number=element.page_number,
                        column_index=element.column_index,
                    )
                )
            index += next_occurrence.consumed
            continue
        target_section = current_raw_section
        if (
            element.page_number in multi_column_pages
            and element.column_index is not None
        ):
            target_section = active_by_column.get(element.column_index, current_raw_section)
        if target_section is None:
            leftover_preamble.append(element)
        else:
            section_elements = target_section["elements"]
            section_elements.append(element)
        index += 1

    preamble_elements = [*candidate_elements, *leftover_preamble]
    header_elements, unclassified_preamble = _classify_preamble_elements(preamble_elements)

    final_sections: list[NormalizedSection] = []
    final_unclassified: list[dict[str, Any]] = []

    if header_elements:
        layout_order = [
            element
            for _, element in sorted(
                enumerate(header_elements),
                key=lambda pair: _element_layout_key((pair[0], pair[1])),
            )
        ]
        final_sections.append(
            _make_section(
                heading="Header",
                canonical_name="contact_information",
                lines=[element.text for element in layout_order],
                pages=[element.page_number for element in layout_order],
                detection_method="preamble",
                confidence=0.85,
                elements=layout_order,
            )
        )
    for element in unclassified_preamble:
        final_unclassified.append(
            {
                "raw_text": element.text,
                "page_number": element.page_number,
                "reason": "no_section_match",
            }
        )

    for raw_section in raw_sections:
        raw_section_elements: list[_Element] = raw_section["elements"]
        lines = [element.text for element in raw_section_elements]
        section_pages = [
            raw_section["heading_page"],
            *(element.page_number for element in raw_section_elements),
        ]
        final_sections.append(
            _make_section(
                heading=raw_section["heading"],
                canonical_name=raw_section["definition"].canonical_name,
                lines=lines,
                pages=section_pages,
                detection_method=raw_section["detection_method"],
                confidence=raw_section["confidence"],
                elements=raw_section_elements,
            )
        )

    return NormalizedExtraction(
        raw_text=_raw_text(document.blocks),
        pages=pages,
        sections=final_sections,
        tables=tables,
        unclassified_content=final_unclassified,
        candidate_headings=candidate_headings,
    )

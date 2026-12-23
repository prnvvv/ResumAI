from __future__ import annotations

import itertools
import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from app.domain.errors import (
    CorruptedDocumentError,
    PasswordProtectedPdfError,
    ResumeIngestionError,
)
from app.domain.resume_status import ExtractionWarning
from app.normalizers.section_taxonomy import match_heading_line
from app.parsers.base import ParsedBlock, ParsedDocument, ParsedPage

pymupdf.no_recommend_layout()

_BOLD_FLAG = 16
_MIN_TEXT_CHARS = 5


@dataclass(slots=True)
class _PageItem:
    kind: str  # "line" or "table"
    text: str
    bbox: tuple[float, float, float, float]
    is_bold: bool = False
    font_size: float | None = None
    rows: list[list[str]] | None = None
    column_index: int | None = None


@dataclass(slots=True)
class _ColumnNode:
    split: float | None = None
    left: _ColumnNode | None = None
    right: _ColumnNode | None = None
    column_index: int | None = None


def _bbox_tuple(value: object) -> tuple[float, float, float, float] | None:
    if isinstance(value, (list, tuple)) and len(value) == 4:
        return (float(value[0]), float(value[1]), float(value[2]), float(value[3]))
    return None


def _center_inside(
    bbox: tuple[float, float, float, float],
    container: tuple[float, float, float, float],
) -> bool:
    cx = (bbox[0] + bbox[2]) / 2.0
    cy = (bbox[1] + bbox[3]) / 2.0
    return container[0] - 1 <= cx <= container[2] + 1 and container[1] - 1 <= cy <= container[3] + 1


def _extract_lines(page: pymupdf.Page) -> list[_PageItem]:
    page_dict = page.get_text("dict")
    items: list[_PageItem] = []
    for raw_block in page_dict.get("blocks", []):
        if raw_block.get("type") != 0:
            continue
        for line in raw_block.get("lines", []):
            spans = line.get("spans", [])
            line_text = "".join(str(span.get("text", "")) for span in spans).strip()
            if not line_text:
                continue
            bold = False
            bold_chars = 0
            weighted_size = 0.0
            total_chars = 0
            for span in spans:
                text = str(span.get("text", ""))
                stripped_text = text.strip()
                if not stripped_text:
                    continue
                flags = int(span.get("flags", 0))
                font_name = str(span.get("font", "")).lower()
                if flags & _BOLD_FLAG or "bold" in font_name:
                    bold_chars += len(stripped_text)
                size = span.get("size")
                if isinstance(size, (int, float)) and size > 0:
                    weighted_size += float(size) * max(len(stripped_text), 1)
                    total_chars += max(len(stripped_text), 1)
            # Mixed-span body lines often contain one or two emphasized phrases; treat
            # a line as bold only when bold spans cover essentially the whole line.
            bold = total_chars > 0 and bold_chars / total_chars >= 0.9
            bbox = _bbox_tuple(line.get("bbox")) or _bbox_tuple(raw_block.get("bbox"))
            if bbox is None:
                bbox = (0.0, 0.0, 0.0, 0.0)
            font_size = round(weighted_size / total_chars, 2) if total_chars else None
            items.append(
                _PageItem(
                    kind="line",
                    text=line_text,
                    bbox=bbox,
                    is_bold=bold,
                    font_size=font_size,
                )
            )
    return items


def _extract_tables(page: pymupdf.Page) -> list[_PageItem]:
    items: list[_PageItem] = []
    try:
        finder = page.find_tables()
        tables = list(getattr(finder, "tables", []))
    except Exception:
        return items
    for table in tables:
        try:
            raw_rows = table.extract()
        except Exception:
            continue
        rows: list[list[str]] = []
        for raw_row in raw_rows or []:
            row = [
                " ".join(str(cell or "").split())
                for cell in raw_row
            ]
            if any(cell for cell in row):
                rows.append(row)
        if not rows:
            continue
        bbox = _bbox_tuple(getattr(table, "bbox", None))
        if bbox is None:
            continue
        text = "\n".join(" | ".join(row) for row in rows)
        items.append(_PageItem(kind="table", text=text, bbox=bbox, rows=rows))
    return items


_DATE_OR_MARKER_RE = re.compile(
    r"^(?:[\s\d.,:/\-\u2013\u2014()+]|"
    r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?|"
    r"present|current|now|ongoing|page|of)+$",
    re.IGNORECASE,
)


def _looks_like_date_or_marker(text: str) -> bool:
    stripped = text.strip()
    if not stripped or not any(character.isdigit() for character in stripped):
        return False
    return bool(_DATE_OR_MARKER_RE.match(stripped))


_CONTACT_RE = re.compile(
    r"[\w.+-]+@[\w-]+\.[\w.-]+|https?://\S+|\b(?:linkedin|github|leetcode)\.com\b",
    re.IGNORECASE,
)
_ANNOTATION_ACTION_RE = re.compile(
    r"\b(?:built|developed|implemented|designed|created|led|managed|improved|optimized|"
    r"analy[sz]ed|integrated|achieved|organized|maintained|collaborated|published|"
    r"engineered|launched|delivered)\b",
    re.IGNORECASE,
)


def _looks_like_annotation(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return False
    if _looks_like_date_or_marker(stripped) or _CONTACT_RE.search(stripped):
        return True
    if len(stripped) > 40 or any(marker in stripped for marker in (";", "!", "?")):
        return False
    if match_heading_line(stripped) is not None:
        return False
    if stripped.endswith(".") and _ANNOTATION_ACTION_RE.search(stripped):
        return False
    if ":" in stripped:
        return not _ANNOTATION_ACTION_RE.search(stripped)
    words = stripped.split()
    if not 1 <= len(words) <= 5:
        return False
    if _ANNOTATION_ACTION_RE.search(stripped):
        return False
    # Right-aligned roles, dates, locations, awards and metrics such as
    # "SDE Intern - 2026", "Vashisht Hackathon - 1st Place" or "CGPA: 9.08/10".
    return all(
        word[:1].isupper()
        or word[:1].isdigit()
        or word.lower() in {"of", "in", "on", "at", "de", "la"}
        or any(character.isdigit() for character in word)
        for word in words
        if word[:1].isalpha() or word[:1].isdigit()
    )


def _detect_column_split(items: list[_PageItem], page_width: float) -> float | None:
    if page_width <= 0 or len(items) < 4:
        return None
    tolerance = max(page_width * 0.015, 4.0)
    coordinates = sorted(
        {
            *[round(item.bbox[0], 1) for item in items],
            *[round(item.bbox[2], 1) for item in items],
        }
    )
    best_score = 0.0
    best_split: float | None = None
    for left_edge, right_edge in itertools.pairwise(coordinates):
        gap = right_edge - left_edge
        if gap < page_width * 0.02:
            continue
        split = (left_edge + right_edge) / 2.0
        left = [item for item in items if item.bbox[2] <= split + tolerance]
        right = [item for item in items if item.bbox[0] >= split - tolerance]
        if len(left) < 2 or len(right) < 2:
            continue
        # Right-aligned dates, locations, or page numbers are not a second column.
        for side in (left, right):
            side_width = max(item.bbox[2] for item in side) - min(
                item.bbox[0] for item in side
            )
            if side_width < page_width * 0.25 and all(
                _looks_like_annotation(item.text) for item in side
            ):
                break
        else:
            spanning = len(items) - len(left) - len(right)
            # Favor splits that explain more items while penalizing items that cross
            # the gutter (usually full-width title/contact lines).
            score = (
                float(min(len(left), len(right)))
                + 0.25 * (len(left) + len(right))
                - 0.6 * spanning
            )
            if score > best_score:
                best_score = score
                best_split = split
    return best_split


def _build_column_tree(
    items: list[_PageItem],
    page_width: float,
    *,
    depth: int = 0,
) -> _ColumnNode:
    if depth >= 3 or len(items) < 4:
        return _ColumnNode()
    split = _detect_column_split(items, page_width)
    if split is None:
        return _ColumnNode()
    tolerance = max(page_width * 0.015, 4.0)
    left_items = [item for item in items if item.bbox[2] <= split + tolerance]
    right_items = [item for item in items if item.bbox[0] >= split - tolerance]
    if len(left_items) < 2 or len(right_items) < 2:
        return _ColumnNode()
    return _ColumnNode(
        split=split,
        left=_build_column_tree(left_items, page_width, depth=depth + 1),
        right=_build_column_tree(right_items, page_width, depth=depth + 1),
    )


def _number_column_leaves(node: _ColumnNode, start: int = 0) -> int:
    if node.split is None:
        node.column_index = start
        return start + 1
    assert node.left is not None and node.right is not None
    next_index = _number_column_leaves(node.left, start)
    return _number_column_leaves(node.right, next_index)


def _assign_column(
    item: _PageItem,
    node: _ColumnNode,
    page_width: float,
) -> int | None:
    if node.split is None:
        return node.column_index
    tolerance = max(page_width * 0.015, 4.0)
    bbox = item.bbox
    crosses_split = bbox[0] < node.split - tolerance and bbox[2] > node.split + tolerance
    if crosses_split:
        return None
    if node.left is not None and bbox[2] <= node.split + tolerance:
        return _assign_column(item, node.left, page_width)
    if node.right is not None and bbox[0] >= node.split - tolerance:
        return _assign_column(item, node.right, page_width)
    return None


def _layout_row_order(items: list[_PageItem]) -> list[_PageItem]:
    """Sort lines top-to-bottom and cluster same visual rows left-to-right."""
    ordered = sorted(items, key=lambda item: (round(item.bbox[1], 1), round(item.bbox[0], 1)))
    if len(ordered) < 2:
        return ordered
    rows: list[list[_PageItem]] = []
    row_center = 0.0
    row_tolerance = 0.0
    for item in ordered:
        height = max(item.bbox[3] - item.bbox[1], 1.0)
        center = (item.bbox[1] + item.bbox[3]) / 2.0
        tolerance = max(height * 0.6, 3.0)
        if rows and abs(center - row_center) <= min(tolerance, row_tolerance):
            rows[-1].append(item)
            row_center = sum((it.bbox[1] + it.bbox[3]) / 2.0 for it in rows[-1]) / len(rows[-1])
            row_tolerance = max(row_tolerance, tolerance)
        else:
            rows.append([item])
            row_center = center
            row_tolerance = tolerance
    return [item for row in rows for item in sorted(row, key=lambda it: (it.bbox[0], it.bbox[1]))]


def _order_page_items(items: list[_PageItem], page_width: float) -> list[_PageItem]:
    if not items:
        return []
    lines = [item for item in items if item.kind == "line"]
    if not lines:
        for item in items:
            item.column_index = 0
        return sorted(items, key=lambda item: (round(item.bbox[1], 1), round(item.bbox[0], 1)))

    tree = _build_column_tree(items, page_width)
    if tree.split is None:
        for item in items:
            item.column_index = 0
        # Tables are rare in single-column documents; keep lines in row order.
        non_lines = [item for item in items if item.kind != "line"]
        return [*_layout_row_order(lines), *non_lines]

    column_count = _number_column_leaves(tree)
    columns: dict[int, list[_PageItem]] = {index: [] for index in range(column_count)}
    full_width: list[_PageItem] = []
    for item in items:
        column_index = _assign_column(item, tree, page_width)
        item.column_index = column_index
        if column_index is None:
            full_width.append(item)
        else:
            columns[column_index].append(item)

    def position_key(item: _PageItem) -> tuple[float, float]:
        return (round(item.bbox[1], 1), round(item.bbox[0], 1))

    for column_items in columns.values():
        column_items.sort(key=position_key)
    full_width.sort(key=position_key)

    if not full_width:
        return [
            item
            for column_index in sorted(columns)
            for item in columns[column_index]
        ]

    ordered: list[_PageItem] = []
    last_y = float("-inf")
    for boundary in full_width:
        boundary_y = (boundary.bbox[1] + boundary.bbox[3]) / 2.0
        for column_index in sorted(columns):
            zone: list[_PageItem] = []
            remaining: list[_PageItem] = []
            for item in columns[column_index]:
                center_y = (item.bbox[1] + item.bbox[3]) / 2.0
                if last_y < center_y <= boundary_y:
                    zone.append(item)
                else:
                    remaining.append(item)
            ordered.extend(zone)
            columns[column_index] = remaining
        ordered.append(boundary)
        last_y = boundary_y
    for column_index in sorted(columns):
        ordered.extend(columns[column_index])
    return ordered


def _extract_page_blocks(page: pymupdf.Page, page_number: int) -> tuple[list[ParsedBlock], str]:
    lines = _extract_lines(page)
    tables = _extract_tables(page)

    if lines:
        filtered_lines = [
            line
            for line in lines
            if not any(
                table.kind == "table" and _center_inside(line.bbox, table.bbox)
                for table in tables
            )
        ]
    else:
        filtered_lines = []

    items = [*filtered_lines, *tables]
    ordered = _order_page_items(items, float(page.rect.width))

    if not ordered:
        fallback = page.get_text("text", sort=True).strip()
        if fallback:
            return [], fallback
        return [], ""

    blocks: list[ParsedBlock] = []
    for item in ordered:
        if item.kind == "table":
            blocks.append(
                ParsedBlock(
                    text=item.text,
                    kind="table",
                    page_number=page_number,
                    bbox=item.bbox,
                    rows=item.rows,
                    column_index=item.column_index,
                )
            )
        else:
            blocks.append(
                ParsedBlock(
                    text=item.text,
                    kind="paragraph",
                    page_number=page_number,
                    style=None,
                    is_bold=item.is_bold,
                    font_size=item.font_size,
                    bbox=item.bbox,
                    column_index=item.column_index,
                )
            )
    page_text = "\n".join(block.text for block in blocks).strip()
    return blocks, page_text


class PdfParser:
    """PDF parser backed by PyMuPDF (MuPDF)."""

    format = "pdf"
    extraction_method = "pymupdf"

    def parse(self, file_path: Path) -> ParsedDocument:
        """Extract text, page text, layout blocks, and metadata from a PDF."""
        try:
            document = pymupdf.open(stream=file_path.read_bytes(), filetype="pdf")
        except Exception as exc:  # PyMuPDF raises several internal error types
            raise CorruptedDocumentError("The PDF could not be opened or is corrupted.") from exc

        try:
            if document.needs_pass:
                raise PasswordProtectedPdfError()
            if document.page_count <= 0:
                raise CorruptedDocumentError("The PDF contains no readable pages.")

            pages: list[ParsedPage] = []
            blocks: list[ParsedBlock] = []
            empty_pages: list[int] = []
            for index in range(document.page_count):
                try:
                    page = document.load_page(index)
                    page_blocks, page_text = _extract_page_blocks(page, index + 1)
                except ResumeIngestionError:
                    raise
                except Exception as exc:
                    raise CorruptedDocumentError(
                        f"The PDF could not be read on page {index + 1}."
                    ) from exc
                if not page_text.strip():
                    empty_pages.append(index + 1)
                pages.append(ParsedPage(page_number=index + 1, text=page_text))
                blocks.extend(page_blocks)

            metadata = dict(document.metadata or {})
            source_metadata = {
                key: value
                for key, value in {
                    "title": metadata.get("title"),
                    "author": metadata.get("author"),
                    "subject": metadata.get("subject"),
                    "creator": metadata.get("creator"),
                    "producer": metadata.get("producer"),
                    "creation_date": metadata.get("creationDate"),
                }.items()
                if isinstance(value, str) and value.strip()
            }
            warnings: list[str] = []
            total_chars = sum(len(page.text.strip()) for page in pages)
            if total_chars < _MIN_TEXT_CHARS:
                warnings.append(ExtractionWarning.SCANNED_PDF_NO_TEXT.value)
            elif empty_pages and len(empty_pages) < len(pages):
                warnings.append(ExtractionWarning.EMPTY_PAGES_PRESENT.value)

            return ParsedDocument(
                format="pdf",
                pages=pages,
                blocks=blocks,
                extraction_method=self.extraction_method,
                page_count=document.page_count,
                warnings=warnings,
                source_metadata=source_metadata,
            )
        finally:
            document.close()

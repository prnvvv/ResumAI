from __future__ import annotations

import itertools
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from app.domain.errors import (
    CorruptedDocumentError,
    PasswordProtectedPdfError,
    ResumeIngestionError,
)
from app.domain.resume_status import ExtractionWarning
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
            weighted_size = 0.0
            total_chars = 0
            for span in spans:
                text = str(span.get("text", ""))
                if not text.strip():
                    continue
                flags = int(span.get("flags", 0))
                font_name = str(span.get("font", "")).lower()
                if flags & _BOLD_FLAG or "bold" in font_name:
                    bold = True
                size = span.get("size")
                if isinstance(size, (int, float)) and size > 0:
                    weighted_size += float(size) * max(len(text.strip()), 1)
                    total_chars += max(len(text.strip()), 1)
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


def _detect_column_split(lines: list[_PageItem], page_width: float) -> float | None:
    if page_width <= 0 or len(lines) < 4:
        return None
    tolerance = max(page_width * 0.015, 4.0)
    coordinates = sorted(
        {
            *[round(item.bbox[0], 1) for item in lines],
            *[round(item.bbox[2], 1) for item in lines],
        }
    )
    best_score = 0.0
    best_split: float | None = None
    for left_edge, right_edge in itertools.pairwise(coordinates):
        gap = right_edge - left_edge
        if gap < page_width * 0.02:
            continue
        split = (left_edge + right_edge) / 2.0
        left = [item for item in lines if item.bbox[2] <= split + tolerance]
        right = [item for item in lines if item.bbox[0] >= split - tolerance]
        if len(left) < 2 or len(right) < 2:
            continue
        spanning = len(lines) - len(left) - len(right)
        # Favor splits that explain more lines while penalizing lines that cross
        # the gutter (usually full-width title/contact lines).
        score = float(min(len(left), len(right))) + 0.25 * (len(left) + len(right)) - 0.6 * spanning
        if score > best_score:
            best_score = score
            best_split = split
    return best_split


def _order_page_items(items: list[_PageItem], page_width: float) -> list[_PageItem]:
    if not items:
        return []
    lines = [item for item in items if item.kind == "line"]
    split = _detect_column_split(lines, page_width)
    if split is None:
        return sorted(items, key=lambda item: (round(item.bbox[1], 1), round(item.bbox[0], 1)))

    tolerance = page_width * 0.02
    full_width: list[_PageItem] = []
    left_items: list[_PageItem] = []
    right_items: list[_PageItem] = []
    for item in items:
        if item.kind == "table" or (item.bbox[0] < split - tolerance and item.bbox[2] > split + tolerance):
            full_width.append(item)
        elif item.bbox[2] <= split + tolerance:
            left_items.append(item)
        elif item.bbox[0] >= split - tolerance:
            right_items.append(item)
        else:
            full_width.append(item)

    left_items.sort(key=lambda item: (round(item.bbox[1], 1), round(item.bbox[0], 1)))
    right_items.sort(key=lambda item: (round(item.bbox[1], 1), round(item.bbox[0], 1)))
    full_width.sort(key=lambda item: (round(item.bbox[1], 1), round(item.bbox[0], 1)))

    if not full_width:
        return [*left_items, *right_items]

    ordered: list[_PageItem] = []
    remaining = [*left_items, *right_items]
    last_y = float("-inf")
    for boundary in full_width:
        boundary_y = (boundary.bbox[1] + boundary.bbox[3]) / 2.0
        zone = [
            item
            for item in remaining
            if last_y < (item.bbox[1] + item.bbox[3]) / 2.0 <= boundary_y
        ]
        zone_left = [item for item in zone if item in left_items]
        zone_right = [item for item in zone if item in right_items]
        ordered.extend(zone_left)
        ordered.extend(zone_right)
        ordered.append(boundary)
        remaining = [item for item in remaining if item not in zone]
        last_y = boundary_y
    if remaining:
        ordered.extend([item for item in remaining if item in left_items])
        ordered.extend([item for item in remaining if item in right_items])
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

from __future__ import annotations

import io
import zipfile
from pathlib import Path

from docx import Document as DocxDocument
from docx.document import Document as DocxDocumentType
from docx.table import Table
from docx.text.paragraph import Paragraph

from app.domain.errors import CorruptedDocumentError
from app.domain.resume_status import ExtractionWarning
from app.parsers.base import ParsedBlock, ParsedDocument

_CORRUPT_EXCEPTIONS = (
    zipfile.BadZipFile,
    KeyError,
    ValueError,
    OSError,
    RuntimeError,
)


def _iter_body_items(document: DocxDocumentType) -> list[Paragraph | Table]:
    """Return paragraphs and tables in body order."""
    items: list[Paragraph | Table] = []
    body = document.element.body
    for child in body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            items.append(Paragraph(child, document))
        elif tag == "tbl":
            items.append(Table(child, document))
    return items


def _extract_table_rows(table: Table) -> list[list[str]]:
    rows: list[list[str]] = []
    for row in table.rows:
        cells: list[str] = []
        seen_cells: set[int] = set()
        for cell in row.cells:
            # python-docx repeats the same underlying cell for merged grid spans.
            underlying = getattr(cell, "_tc", None)
            if underlying is not None:
                cell_id = id(underlying)
                if cell_id in seen_cells:
                    continue
                seen_cells.add(cell_id)
            cells.append(" ".join(cell.text.split()))
        rows.append(cells)
    return rows


def _paragraph_metadata(paragraph: Paragraph) -> tuple[str | None, bool, float | None]:
    style = paragraph.style
    style_name = style.name if style is not None else None
    is_bold = bool(style is not None and style.font is not None and style.font.bold)
    font_size: float | None = None
    if style is not None and style.font is not None and style.font.size is not None:
        font_size = round(float(style.font.size.pt), 2)
    for run in paragraph.runs:
        if run.text.strip() and run.bold:
            is_bold = True
        if (
            font_size is None
            and run.font is not None
            and run.font.size is not None
            and run.text.strip()
        ):
            font_size = round(float(run.font.size.pt), 2)
    return style_name, is_bold, font_size


class DocxParser:
    """DOCX parser backed by python-docx."""

    format = "docx"
    extraction_method = "python-docx"

    def parse(self, file_path: Path) -> ParsedDocument:
        """Extract paragraphs, headings, tables, and metadata from a DOCX file."""
        try:
            document = DocxDocument(io.BytesIO(file_path.read_bytes()))
        except _CORRUPT_EXCEPTIONS as exc:
            raise CorruptedDocumentError(
                "The DOCX file is malformed or could not be opened."
            ) from exc
        except Exception as exc:
            raise CorruptedDocumentError(
                "The DOCX file is malformed or could not be opened."
            ) from exc

        blocks: list[ParsedBlock] = []
        for item in _iter_body_items(document):
            if isinstance(item, Paragraph):
                text = item.text.strip()
                if not text:
                    continue
                style_name, is_bold, font_size = _paragraph_metadata(item)
                blocks.append(
                    ParsedBlock(
                        text=text,
                        kind="paragraph",
                        page_number=None,
                        style=style_name,
                        is_bold=is_bold,
                        font_size=font_size,
                    )
                )
            else:
                rows = _extract_table_rows(item)
                if not rows or not any(cell for row in rows for cell in row):
                    continue
                blocks.append(
                    ParsedBlock(
                        text="\n".join(" | ".join(row) for row in rows),
                        kind="table",
                        page_number=None,
                        rows=rows,
                    )
                )

        core = document.core_properties
        source_metadata: dict[str, str] = {}
        for field_name in (
            "title",
            "author",
            "subject",
            "keywords",
            "category",
            "last_modified_by",
        ):
            value = getattr(core, field_name, None)
            if isinstance(value, str) and value.strip():
                source_metadata[field_name] = value.strip()

        warnings: list[str] = []
        if not blocks:
            warnings.append(ExtractionWarning.EMPTY_DOCUMENT.value)
        elif not any(block.kind == "paragraph" for block in blocks):
            warnings.append(ExtractionWarning.DOCX_NO_PARAGRAPHS.value)

        return ParsedDocument(
            format="docx",
            pages=[],
            blocks=blocks,
            extraction_method=self.extraction_method,
            page_count=None,
            warnings=warnings,
            source_metadata=source_metadata,
        )

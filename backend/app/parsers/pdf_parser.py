from __future__ import annotations

from pathlib import Path
from typing import Any

import pymupdf

from app.domain.errors import (
    CorruptedDocumentError,
    PasswordProtectedPdfError,
    ResumeIngestionError,
)
from app.domain.resume_status import ExtractionWarning
from app.parsers.base import ParsedBlock, ParsedDocument, ParsedPage

_BOLD_FLAG = 16
_MIN_TEXT_CHARS = 5


def _extract_page_blocks(page: pymupdf.Page, page_number: int) -> tuple[list[ParsedBlock], str]:
    blocks: list[ParsedBlock] = []
    page_dict = page.get_text("dict")
    raw_blocks: list[dict[str, Any]] = page_dict.get("blocks", [])
    text_blocks: list[tuple[tuple[float, float], ParsedBlock]] = []

    for raw_block in raw_blocks:
        if raw_block.get("type") != 0:
            continue
        lines = raw_block.get("lines", [])
        line_texts: list[str] = []
        font_sizes: list[float] = []
        bold = False
        for line in lines:
            spans = line.get("spans", [])
            line_text = "".join(str(span.get("text", "")) for span in spans).strip()
            if not line_text:
                continue
            line_texts.append(line_text)
            for span in spans:
                text = str(span.get("text", "")).strip()
                if not text:
                    continue
                size = span.get("size")
                if isinstance(size, (int, float)) and size > 0:
                    font_sizes.append(float(size) * max(len(text), 1))
                flags = int(span.get("flags", 0))
                font_name = str(span.get("font", "")).lower()
                if flags & _BOLD_FLAG or "bold" in font_name:
                    bold = True
        text = "\n".join(line_texts).strip()
        if not text:
            continue
        bbox = raw_block.get("bbox")
        bbox_tuple: tuple[float, float, float, float] | None = None
        if isinstance(bbox, (list, tuple)) and len(bbox) == 4:
            bbox_tuple = (float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]))
        weighted_size = (
            (sum(font_sizes) / max(sum(len(t) for t in line_texts), 1)) if font_sizes else None
        )
        parsed_block = ParsedBlock(
            text=text,
            kind="paragraph",
            page_number=page_number,
            style=None,
            is_bold=bold,
            font_size=round(weighted_size, 2) if weighted_size is not None else None,
            bbox=bbox_tuple,
        )
        sort_key = (round(bbox_tuple[1], 1), round(bbox_tuple[0], 1)) if bbox_tuple else (0.0, 0.0)
        text_blocks.append((sort_key, parsed_block))

    text_blocks.sort(key=lambda item: item[0])
    if not text_blocks:
        fallback = page.get_text("text", sort=True).strip()
        if fallback:
            return [], fallback
        return [], ""

    for _, block in text_blocks:
        blocks.append(block)
    page_text = "\n".join(block.text for _, block in text_blocks).strip()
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

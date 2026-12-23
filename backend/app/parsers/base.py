from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Protocol

BlockKind = Literal["paragraph", "table"]


@dataclass(frozen=True, slots=True)
class ParsedBlock:
    """A parser-neutral block of document content."""

    text: str
    kind: BlockKind = "paragraph"
    page_number: int | None = None
    style: str | None = None
    is_bold: bool = False
    font_size: float | None = None
    bbox: tuple[float, float, float, float] | None = None
    rows: list[list[str]] | None = None
    column_index: int | None = None


@dataclass(slots=True)
class ParsedPage:
    """Extracted text for a single physical page (PDF only)."""

    page_number: int
    text: str


@dataclass(slots=True)
class ParsedDocument:
    """Raw parser output before normalization."""

    format: Literal["pdf", "docx"]
    pages: list[ParsedPage]
    blocks: list[ParsedBlock]
    extraction_method: str
    page_count: int | None = None
    warnings: list[str] = field(default_factory=list)
    source_metadata: dict[str, Any] = field(default_factory=dict)


class DocumentParser(Protocol):
    """Common interface implemented by every document parser."""

    format: str
    extraction_method: str

    def parse(self, file_path: Path) -> ParsedDocument:
        """Parse a validated file into parser-neutral blocks and pages."""
        ...

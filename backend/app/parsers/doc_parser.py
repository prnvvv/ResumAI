from __future__ import annotations

from pathlib import Path

from app.domain.errors import LegacyDocUnsupportedError
from app.parsers.base import ParsedDocument


class DocParser:
    """Explicitly unsupported legacy .doc parser.

    Legacy binary Word documents require an isolated conversion service (for
    example LibreOffice with a strict timeout and restricted permissions). Until
    that exists, this parser rejects .doc files with a user-facing message so
    the API never claims support it cannot deliver.
    """

    format = "doc"
    extraction_method = "unsupported"

    def parse(self, file_path: Path) -> ParsedDocument:
        """Always raise LegacyDocUnsupportedError."""
        raise LegacyDocUnsupportedError()

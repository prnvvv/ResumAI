from __future__ import annotations

from app.domain.errors import UnsupportedExtensionError
from app.parsers.base import DocumentParser
from app.parsers.doc_parser import DocParser
from app.parsers.docx_parser import DocxParser
from app.parsers.pdf_parser import PdfParser


class ParserFactory:
    """Registry mapping a detected document format to a parser implementation."""

    def __init__(self) -> None:
        self._parsers: dict[str, DocumentParser] = {}

    def register(self, file_format: str, parser: DocumentParser) -> None:
        self._parsers[file_format] = parser

    def get_parser(self, file_format: str) -> DocumentParser:
        parser = self._parsers.get(file_format)
        if parser is None:
            raise UnsupportedExtensionError(
                f"No parser is registered for format '{file_format}'.",
                details={"format": file_format, "supported_formats": sorted(self._parsers)},
            )
        return parser


def create_default_factory() -> ParserFactory:
    """Create the default parser registry for the supported formats."""
    factory = ParserFactory()
    factory.register("pdf", PdfParser())
    factory.register("docx", DocxParser())
    factory.register("doc", DocParser())
    return factory


parser_factory = create_default_factory()

__all__ = [
    "DocParser",
    "DocxParser",
    "ParserFactory",
    "PdfParser",
    "create_default_factory",
    "parser_factory",
]

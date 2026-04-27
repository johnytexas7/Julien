"""Extractor registry."""

from __future__ import annotations

from julien_ia.core.exceptions import UnsupportedFileTypeError
from julien_ia.extractors.base import BaseExtractor
from julien_ia.extractors.csv import CsvExtractor
from julien_ia.extractors.docx import DocxExtractor
from julien_ia.extractors.pdf import PdfExtractor
from julien_ia.extractors.text import TextExtractor
from julien_ia.extractors.xlsx import XlsxExtractor
from julien_ia.models.document import DocumentKind, IngestedDocument


class ExtractorRegistry:
    def __init__(self) -> None:
        text = TextExtractor()
        self._extractors: dict[DocumentKind, BaseExtractor] = {
            DocumentKind.TXT: text,
            DocumentKind.RAW_TEXT: text,
            DocumentKind.CSV: CsvExtractor(),
            DocumentKind.XLSX: XlsxExtractor(),
            DocumentKind.DOCX: DocxExtractor(),
            DocumentKind.PDF: PdfExtractor(),
        }

    def extract(self, document: IngestedDocument):
        extractor = self._extractors.get(document.kind)
        if not extractor:
            raise UnsupportedFileTypeError(
                f"No extractor registered for {document.kind}."
            )
        return extractor.extract(document)

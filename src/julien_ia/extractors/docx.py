"""DOCX extraction."""

from __future__ import annotations

from julien_ia.extractors.base import BaseExtractor
from julien_ia.models.document import ExtractedDocument, IngestedDocument


class DocxExtractor(BaseExtractor):
    def extract(self, document: IngestedDocument) -> ExtractedDocument:
        if not document.path:
            return ExtractedDocument(
                source_name=document.source_name,
                kind=document.kind,
                text="",
                confidence=0.0,
            )

        try:
            from docx import Document
        except ImportError as exc:  # pragma: no cover - dependency declared
            raise RuntimeError("python-docx is required for DOCX extraction.") from exc

        doc = Document(str(document.path))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        table_lines: list[str] = []
        for table in doc.tables:
            for row in table.rows:
                table_lines.append(" | ".join(cell.text.strip() for cell in row.cells))
        text = "\n".join(paragraphs + table_lines)
        return ExtractedDocument(
            source_name=document.source_name,
            kind=document.kind,
            file_path=str(document.path),
            text=text,
            structured_content={
                "paragraphs": paragraphs,
                "tables": [
                    [[cell.text.strip() for cell in row.cells] for row in table.rows]
                    for table in doc.tables
                ],
            },
            metadata={
                "paragraphs": len(paragraphs),
                "tables": len(doc.tables),
            },
            approximate_lines=len(text.splitlines()),
            confidence=0.95 if text.strip() else 0.3,
        )

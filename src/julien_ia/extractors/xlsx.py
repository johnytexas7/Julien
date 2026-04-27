"""XLSX extraction."""

from __future__ import annotations

from julien_ia.extractors.base import BaseExtractor
from julien_ia.models.document import ExtractedDocument, ExtractionIssue, IngestedDocument


class XlsxExtractor(BaseExtractor):
    def extract(self, document: IngestedDocument) -> ExtractedDocument:
        if not document.path:
            return ExtractedDocument(
                source_name=document.source_name,
                kind=document.kind,
                issues=[
                    ExtractionIssue(
                        code="missing_path", message="XLSX document has no file path."
                    )
                ],
                confidence=0.0,
            )

        try:
            from openpyxl import load_workbook
        except ImportError as exc:  # pragma: no cover - dependency declared
            raise RuntimeError("openpyxl is required for XLSX extraction.") from exc

        workbook = load_workbook(document.path, read_only=True, data_only=True)
        text_blocks: list[str] = []
        sheets: dict[str, list[list[str]]] = {}
        row_count = 0
        for sheet in workbook.worksheets:
            text_blocks.append(f"# Sheet: {sheet.title}")
            sheet_rows: list[list[str]] = []
            for row in sheet.iter_rows(values_only=True):
                values = ["" if cell is None else str(cell).strip() for cell in row]
                if any(values):
                    sheet_rows.append(values)
                    text_blocks.append(" | ".join(values))
                    row_count += 1
            sheets[sheet.title] = sheet_rows

        issues = []
        if row_count == 0:
            issues.append(
                ExtractionIssue(code="empty_xlsx", message="XLSX workbook is empty.")
            )
        return ExtractedDocument(
            source_name=document.source_name,
            kind=document.kind,
            file_path=str(document.path),
            text="\n".join(text_blocks),
            structured_content={"sheets": sheets},
            metadata={"sheets": [sheet.title for sheet in workbook.worksheets]},
            issues=issues,
            approximate_lines=row_count,
            confidence=0.95 if row_count else 0.2,
        )

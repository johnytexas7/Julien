"""CSV extraction."""

from __future__ import annotations

import csv
from csv import Error as CsvError

from julien_ia.extractors.base import BaseExtractor
from julien_ia.models.document import ExtractedDocument, ExtractionIssue, IngestedDocument


class CsvExtractor(BaseExtractor):
    ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")

    def extract(self, document: IngestedDocument) -> ExtractedDocument:
        if not document.path:
            return ExtractedDocument(
                source_name=document.source_name,
                kind=document.kind,
                issues=[
                    ExtractionIssue(
                        code="missing_path", message="CSV document has no file path."
                    )
                ],
                confidence=0.0,
            )

        rows: list[list[str]] = []
        selected_encoding = "utf-8-sig"
        for encoding in self.ENCODINGS:
            try:
                with document.path.open("r", encoding=encoding, newline="") as handle:
                    sample = handle.read(4096)
                    handle.seek(0)
                    try:
                        dialect = csv.Sniffer().sniff(sample) if sample.strip() else csv.excel
                    except CsvError:
                        dialect = csv.excel
                    reader = csv.reader(handle, dialect)
                    rows = [[cell.strip() for cell in row] for row in reader]
                selected_encoding = encoding
                break
            except UnicodeDecodeError:
                continue
        else:
            with document.path.open(
                "r", encoding="utf-8", errors="replace", newline=""
            ) as handle:
                sample = handle.read(4096)
                handle.seek(0)
                try:
                    dialect = csv.Sniffer().sniff(sample) if sample.strip() else csv.excel
                except CsvError:
                    dialect = csv.excel
                reader = csv.reader(handle, dialect)
                rows = [[cell.strip() for cell in row] for row in reader]
            selected_encoding = "utf-8-replace"

        lines = [" | ".join(row) for row in rows]
        issues = []
        if not rows:
            issues.append(
                ExtractionIssue(code="empty_csv", message="CSV file is empty.")
            )
        return ExtractedDocument(
            source_name=document.source_name,
            kind=document.kind,
            file_path=str(document.path),
            text="\n".join(lines),
            structured_content={"rows": rows},
            metadata={
                "rows": len(rows),
                "columns": max((len(r) for r in rows), default=0),
                "delimiter": getattr(dialect, "delimiter", ","),
                "encoding": selected_encoding,
            },
            issues=issues,
            approximate_lines=len(rows),
            confidence=0.95 if rows else 0.2,
        )

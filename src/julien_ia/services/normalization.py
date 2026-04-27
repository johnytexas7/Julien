"""Normalize extracted documents into a common structure."""

from __future__ import annotations

import re

from julien_ia.models.document import DocumentSection, ExtractedDocument, NormalizedDocument


class DocumentNormalizer:
    SECTION_PATTERN = re.compile(r"^\s*(#{1,3}\s+|[A-Z][A-Z0-9\s'/-]{5,}:)\s*(.+)?$")

    def normalize(self, document: ExtractedDocument) -> NormalizedDocument:
        text = self._clean_text(document.text)
        warnings = [
            issue.message for issue in document.issues if issue.severity != "error"
        ]
        errors = [
            issue.message for issue in document.issues if issue.severity == "error"
        ]
        status = "success"
        if document.requires_ocr:
            status = "requires_ocr"
        elif errors:
            status = "failed"
        elif not text.strip():
            status = "empty"
            warnings.append("Aucun texte exploitable extrait du document.")
        elif document.issues:
            status = "warning"
        return NormalizedDocument(
            file_name=document.source_name,
            file_path=document.file_path,
            file_type=document.kind,
            extracted_text=text,
            text_content=text,
            structured_content=document.structured_content,
            metadata=document.metadata,
            extraction_status=status,
            warnings=warnings,
            errors=errors,
            extraction_errors=document.issues,
            confidence=document.confidence,
            confidence_score=document.confidence,
            approximate_pages=document.approximate_pages,
            approximate_lines=document.approximate_lines or len(text.splitlines()),
            sections=self._detect_sections(text),
            requires_ocr=document.requires_ocr,
        )

    def _clean_text(self, text: str) -> str:
        text = text.replace("\x00", "")
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
        return "\n".join(line for line in lines if line)

    def _detect_sections(self, text: str) -> list[DocumentSection]:
        sections: list[DocumentSection] = []
        current_title: str | None = None
        current_lines: list[str] = []
        current_start: int | None = None

        for idx, line in enumerate(text.splitlines(), start=1):
            is_heading = bool(self.SECTION_PATTERN.match(line)) or (
                len(line) <= 80 and line.endswith(":")
            )
            if is_heading:
                if current_title:
                    sections.append(
                        DocumentSection(
                            title=current_title,
                            content="\n".join(current_lines).strip(),
                            start_line=current_start,
                        )
                    )
                current_title = line.strip("# :")
                current_lines = []
                current_start = idx
            elif current_title:
                current_lines.append(line)

        if current_title:
            sections.append(
                DocumentSection(
                    title=current_title,
                    content="\n".join(current_lines).strip(),
                    start_line=current_start,
                )
            )
        return sections

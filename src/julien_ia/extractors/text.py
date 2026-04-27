"""Plain text extraction."""

from __future__ import annotations

from julien_ia.extractors.base import BaseExtractor
from julien_ia.models.document import ExtractedDocument, IngestedDocument


class TextExtractor(BaseExtractor):
    def extract(self, document: IngestedDocument) -> ExtractedDocument:
        if document.raw_text is not None:
            text = document.raw_text
        elif document.path:
            text = self._read_text(document.path)
        else:
            text = ""
        return ExtractedDocument(
            source_name=document.source_name,
            kind=document.kind,
            file_path=str(document.path) if document.path else None,
            text=text,
            structured_content={"lines": text.splitlines()},
            metadata={"encoding": "utf-8-sig"},
            approximate_lines=len(text.splitlines()),
            confidence=1.0 if text.strip() else 0.2,
        )

    def _read_text(self, path):
        for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
            try:
                return path.read_text(encoding=encoding)
            except UnicodeDecodeError:
                continue
        return path.read_text(encoding="utf-8", errors="replace")

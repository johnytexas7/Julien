"""PDF text extraction with scanned-PDF detection."""

from __future__ import annotations

from julien_ia.extractors.base import BaseExtractor
from julien_ia.models.document import ExtractedDocument, ExtractionIssue, IngestedDocument


class PdfExtractor(BaseExtractor):
    def extract(self, document: IngestedDocument) -> ExtractedDocument:
        if not document.path:
            return ExtractedDocument(
                source_name=document.source_name,
                kind=document.kind,
                confidence=0.0,
            )

        try:
            from pypdf import PdfReader
        except ImportError as exc:  # pragma: no cover - dependency declared
            raise RuntimeError("pypdf is required for PDF extraction.") from exc

        reader = PdfReader(str(document.path))
        pages = []
        for page in reader.pages:
            pages.append(page.extract_text() or "")
        text = "\n".join(pages).strip()
        requires_ocr = not bool(text)
        issues = []
        confidence = 0.9
        if requires_ocr:
            confidence = 0.1
            issues.append(
                ExtractionIssue(
                    code="pdf_requires_ocr",
                    message="PDF contains no extractable text; OCR is required.",
                )
            )
        return ExtractedDocument(
            source_name=document.source_name,
            kind=document.kind,
            file_path=str(document.path),
            text=text,
            structured_content={"pages": pages},
            metadata={"pages": len(reader.pages)},
            issues=issues,
            confidence=confidence,
            approximate_pages=len(reader.pages),
            approximate_lines=len(text.splitlines()),
            requires_ocr=requires_ocr,
        )

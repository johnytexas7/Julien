"""Document models used across ingestion, extraction, and normalization."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, model_validator


class DocumentKind(StrEnum):
    PDF = "pdf"
    DOCX = "docx"
    XLSX = "xlsx"
    CSV = "csv"
    TXT = "txt"
    RAW_TEXT = "raw_text"
    UNKNOWN = "unknown"


SUPPORTED_EXTENSIONS = {
    ".pdf": DocumentKind.PDF,
    ".docx": DocumentKind.DOCX,
    ".xlsx": DocumentKind.XLSX,
    ".csv": DocumentKind.CSV,
    ".txt": DocumentKind.TXT,
}


class IngestedDocument(BaseModel):
    source_name: str
    path: Path | None = None
    kind: DocumentKind
    original_extension: str | None = None
    size_bytes: int | None = None
    source_container: str | None = None
    raw_text: str | None = None


class ExtractionIssue(BaseModel):
    code: str
    message: str
    severity: str = "warning"


class ExtractedDocument(BaseModel):
    source_name: str
    kind: DocumentKind
    file_path: str | None = None
    text: str = ""
    structured_content: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    issues: list[ExtractionIssue] = Field(default_factory=list)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    approximate_pages: int | None = None
    approximate_lines: int | None = None
    requires_ocr: bool = False


class DocumentSection(BaseModel):
    title: str
    content: str
    start_line: int | None = None


class NormalizedDocument(BaseModel):
    file_name: str
    file_path: str | None = None
    file_type: DocumentKind
    extracted_text: str
    text_content: str = ""
    structured_content: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    extraction_status: str = "success"
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    extraction_errors: list[ExtractionIssue] = Field(default_factory=list)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    confidence_score: float = Field(default=1.0, ge=0.0, le=1.0)
    approximate_pages: int | None = None
    approximate_lines: int | None = None
    sections: list[DocumentSection] = Field(default_factory=list)
    requires_ocr: bool = False

    @model_validator(mode="after")
    def sync_compatibility_fields(self) -> "NormalizedDocument":
        if not self.text_content and self.extracted_text:
            self.text_content = self.extracted_text
        if "confidence_score" not in self.model_fields_set:
            self.confidence_score = self.confidence
        return self


class DocumentBatch(BaseModel):
    session_id: str
    documents: list[NormalizedDocument]
    ingestion_warnings: list[str] = Field(default_factory=list)
    detected_files: int = 0

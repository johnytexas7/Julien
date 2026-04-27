"""Extractor protocol."""

from __future__ import annotations

from abc import ABC, abstractmethod

from julien_ia.models.document import ExtractedDocument, IngestedDocument


class BaseExtractor(ABC):
    @abstractmethod
    def extract(self, document: IngestedDocument) -> ExtractedDocument:
        """Extract text from an ingested document."""

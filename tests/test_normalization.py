from __future__ import annotations

from julien_ia.models.document import DocumentKind, ExtractedDocument
from julien_ia.services.normalization import DocumentNormalizer


def test_normalizes_document_and_detects_sections():
    extracted = ExtractedDocument(
        source_name="ao.txt",
        kind=DocumentKind.TXT,
        text="EXIGENCES OBLIGATOIRES:\n- Assurance\n\nCriteres:\nPrix",
        confidence=0.8,
    )

    normalized = DocumentNormalizer().normalize(extracted)

    assert normalized.file_name == "ao.txt"
    assert normalized.confidence == 0.8
    assert normalized.text_content == normalized.extracted_text
    assert normalized.confidence_score == 0.8
    assert normalized.extraction_status == "success"
    assert normalized.sections
    assert normalized.sections[0].title.startswith("EXIGENCES")


def test_empty_extraction_is_not_reported_as_success():
    extracted = ExtractedDocument(
        source_name="vide.txt",
        kind=DocumentKind.TXT,
        text="   \n\t",
        confidence=0.2,
    )

    normalized = DocumentNormalizer().normalize(extracted)

    assert normalized.extraction_status == "empty"
    assert normalized.warnings == ["Aucun texte exploitable extrait du document."]
    assert normalized.extracted_text == ""

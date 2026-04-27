from __future__ import annotations

from julien_ia.models.document import DocumentKind, NormalizedDocument
from julien_ia.models.analysis import DocumentType


def test_normalized_document_supports_required_pipeline_fields():
    document = NormalizedDocument(
        file_name="ao.txt",
        file_path="/tmp/ao.txt",
        file_type=DocumentKind.TXT,
        extracted_text="texte",
        text_content="texte",
        structured_content={"lines": ["texte"]},
        extraction_status="success",
        warnings=[],
        errors=[],
        confidence_score=0.9,
    )

    assert document.file_name == "ao.txt"
    assert document.text_content == "texte"
    assert document.structured_content["lines"] == ["texte"]
    assert document.confidence_score == 0.9


def test_document_type_values_are_unique_and_expected():
    values = [item.value for item in DocumentType]

    assert len(values) == len(set(values))
    assert set(values) == {
        "appel_offres",
        "soumission",
        "devis",
        "addenda",
        "contrat",
        "grille_prix",
        "document_support_pertinent",
        "document_non_pertinent",
        "inconnu",
    }

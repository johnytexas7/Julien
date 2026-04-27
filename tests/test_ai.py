from __future__ import annotations

import pytest

from julien_ia.ai.base import AIRequest
from julien_ia.ai.mock_provider import MockAIProvider
from julien_ia.ai.prompt_builder import TenderPromptBuilder
from julien_ia.ai.provider_factory import AIProviderFactory
from julien_ia.ai.response_parser import AIResponseParser
from julien_ia.core.config import JulienSettings
from julien_ia.core.exceptions import MissingApiKeyError
from julien_ia.models.document import DocumentKind, NormalizedDocument


def test_response_parser_extracts_json_surrounded_by_text():
    parsed = AIResponseParser().parse('intro {"project_summary": {"title": "A"}} outro')

    assert parsed.ok
    assert parsed.payload["project_summary"]["title"] == "A"


def test_response_parser_reports_invalid_response():
    parsed = AIResponseParser().parse("aucun json")

    assert not parsed.ok
    assert parsed.error


def test_prompt_builder_includes_uncertainty_rules_and_document_context():
    document = NormalizedDocument(
        file_name="ao.txt",
        file_type=DocumentKind.TXT,
        extracted_text="Exigence",
        text_content="Exigence",
    )
    builder = TenderPromptBuilder()

    system = builder.build_system_prompt()
    user = builder.build_user_prompt([document])

    assert "N'invente jamais" in system
    assert "document_non_pertinent" in builder.build_classification_user_prompt([document])
    assert "missing_information" in user
    assert "ao.txt" in user


def test_prompt_builder_names_the_business_report_sections_in_french():
    builder = TenderPromptBuilder()
    prompt = builder.build_user_prompt(
        [
            NormalizedDocument(
                file_name="ao.txt",
                file_type=DocumentKind.TXT,
                extracted_text="APPEL D'OFFRES - Services",
                text_content="APPEL D'OFFRES - Services",
            )
        ]
    )

    for expected in [
        "résumé",
        "dates importantes",
        "exigences obligatoires",
        "documents requis",
        "risques",
        "informations manquantes",
        "questions à poser",
        "analyse détaillée",
        "critères d’évaluation",
        "livrables",
        "éléments financiers",
    ]:
        assert expected in prompt.lower()


def test_prompt_builder_spells_out_required_structured_fields_and_empty_value():
    builder = TenderPromptBuilder()
    document = NormalizedDocument(
        file_name="ao.txt",
        file_type=DocumentKind.TXT,
        extracted_text="APPEL D'OFFRES - Services",
        text_content="APPEL D'OFFRES - Services",
    )

    system = builder.build_system_prompt()
    prompt = builder.build_user_prompt([document])

    assert "Non trouvé dans les documents soumis." in system
    for expected in [
        "Résumé",
        "Dates importantes",
        "Exigences obligatoires",
        "Documents requis",
        "Risques",
        "Informations manquantes",
        "Questions à poser",
        "Analyse détaillée",
        "éléments à chiffrer par un humain",
        "N'invente aucun prix",
    ]:
        assert expected in prompt


def test_mock_provider_returns_json_text():
    response = MockAIProvider().complete(
        AIRequest(system_prompt="system", user_prompt="APPEL D'OFFRES - Test")
    )

    assert response.provider == "mock"
    assert "project_summary" in response.content


def test_mock_provider_reads_document_text_instead_of_prompt_json():
    document = NormalizedDocument(
        file_name="sample_tender.txt",
        file_type=DocumentKind.TXT,
        extracted_text=(
            "APPEL D'OFFRES - Services de maintenance\n"
            "Donneur d'ouvrage: Ville Exemple\n"
            "Exigences obligatoires:\n- Assurance responsabilite civile\n"
        ),
        text_content=(
            "APPEL D'OFFRES - Services de maintenance\n"
            "Donneur d'ouvrage: Ville Exemple\n"
            "Exigences obligatoires:\n- Assurance responsabilite civile\n"
        ),
    )
    prompt = TenderPromptBuilder().build_user_prompt([document])

    response = MockAIProvider().complete(
        AIRequest(system_prompt="system", user_prompt=prompt)
    )

    assert '"title": "Services de maintenance"' in response.content
    assert "responsabilite civile" in response.content
    assert 'Services de maintenance\\",' not in response.content


def test_openai_provider_requires_api_key():
    with pytest.raises(MissingApiKeyError):
        AIProviderFactory.create(JulienSettings(provider="openai"))

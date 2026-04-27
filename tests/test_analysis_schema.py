from __future__ import annotations

from julien_ia.ai.mock_provider import MockAIProvider
from julien_ia.ai.base import AIRequest, AIResponse
from julien_ia.models.analysis import DisplayBlocks, JulienAnalysis
from julien_ia.models.document import DocumentKind, NormalizedDocument
from julien_ia.services.document_classifier import DocumentClassifier
from julien_ia.services.tender_gatekeeper import TenderGatekeeper
from julien_ia.services.tender_analysis import TenderAnalysisService

REQUIRED_DISPLAY_CARDS = {
    "classification_card",
    "executive_summary_card",
    "identification_card",
    "mandate_object_card",
    "important_dates_card",
    "mandatory_requirements_card",
    "technical_requirements_card",
    "administrative_requirements_card",
    "required_documents_card",
    "evaluation_criteria_card",
    "deliverables_card",
    "risks_card",
    "missing_information_card",
    "questions_card",
    "detailed_analysis_card",
}
REQUIRED_MAIN_CARD_FIELDS = {"title", "preview", "full_text", "items"}
NO_INFO = "Non trouvé dans les documents soumis."
NON_RELEVANT_MESSAGE = (
    "Le document soumis ne semble pas être un appel d’offres, un devis, un addenda, "
    "un contrat ou un document contractuel pertinent."
)


def test_display_blocks_cards_share_main_card_contract():
    payload = DisplayBlocks().model_dump(mode="json")

    assert REQUIRED_DISPLAY_CARDS.issubset(payload)
    for name in REQUIRED_DISPLAY_CARDS:
        card = payload[name]
        assert REQUIRED_MAIN_CARD_FIELDS.issubset(card), name
        assert card["title"], name
        assert card["preview"], name
        assert card["full_text"], name
        assert card["items"], name


def test_display_blocks_deep_normalize_empty_main_card_fields():
    payload = DisplayBlocks.model_validate(
        {
            "summary_card": {
                "title": "Résumé",
                "preview": "",
                "full_text": "",
                "items": [],
            },
            "important_dates_card": {
                "title": "Dates importantes",
                "preview": "",
                "full_text": "",
                "items": [],
            },
        }
    ).model_dump(mode="json")

    assert payload["summary_card"]["preview"] == NO_INFO
    assert payload["summary_card"]["full_text"] == NO_INFO
    assert payload["summary_card"]["items"] == [NO_INFO]
    assert payload["important_dates_card"]["preview"] == NO_INFO
    assert payload["important_dates_card"]["full_text"] == NO_INFO
    assert payload["important_dates_card"]["items"] == [NO_INFO]


def test_mock_provider_produces_valid_analysis_schema():
    document = NormalizedDocument(
        file_name="sample.txt",
        file_type=DocumentKind.TXT,
        extracted_text=(
            "APPEL D'OFFRES - Services\n"
            "Donneur d'ouvrage: Ville Exemple\n"
            "Date limite de depot: 2026-06-15 14:00\n"
            "Exigences obligatoires:\n- Assurance\n"
            "\nDocuments a fournir:\n- Formulaire signe\n"
        ),
    )

    analysis = TenderAnalysisService(MockAIProvider()).analyze([document])

    assert isinstance(analysis, JulienAnalysis)
    assert analysis.project_summary.title == "Services"
    assert analysis.mandatory_requirements
    assert analysis.document_inventory[0]["file_name"] == "sample.txt"
    assert analysis.generated_outputs is not None
    assert analysis.display_blocks is not None
    assert analysis.display_blocks.executive_summary_card.title == "Résumé exécutif"
    assert analysis.display_blocks.executive_summary_card.preview
    assert analysis.display_blocks.executive_summary_card.full_text
    assert analysis.display_blocks.identification_card.items
    assert analysis.display_blocks.mandate_object_card.full_text
    assert analysis.display_blocks.important_dates_card.title == "Dates importantes"
    assert analysis.display_blocks.important_dates_card.items
    assert analysis.display_blocks.mandatory_requirements_card.title == "Exigences obligatoires"
    assert analysis.display_blocks.mandatory_requirements_card.items
    assert analysis.display_blocks.required_documents_card.title == "Documents requis"
    assert analysis.display_blocks.required_documents_card.items
    assert analysis.display_blocks.technical_requirements_card.items
    assert analysis.display_blocks.administrative_requirements_card.items
    assert analysis.display_blocks.evaluation_criteria_card.items
    assert analysis.display_blocks.deliverables_card.items
    assert analysis.display_blocks.risks_card.items
    assert analysis.display_blocks.missing_information_card.title == "Informations manquantes"
    assert analysis.display_blocks.questions_card.title == "Questions à poser"
    assert analysis.display_blocks.detailed_analysis_card.title == "Analyse détaillée"
    assert analysis.generated_outputs.essential_report.proposed_decision == "Répondre sous condition"
    assert analysis.generated_outputs.detailed_report.executive_summary
    assert not hasattr(analysis.generated_outputs, "submission")
    assert analysis.tender_analysis.executive_summary


class FailingProvider(MockAIProvider):
    def complete(self, request: AIRequest) -> AIResponse:
        raise AssertionError("Provider should not be called for blocked documents.")


def test_analysis_service_does_not_call_provider_when_gatekeeper_blocks():
    document = NormalizedDocument(
        file_name="formation.txt",
        file_type=DocumentKind.TXT,
        extracted_text="Tutoriel Claude Skills sur les agents, prompts et API.",
        text_content="Tutoriel Claude Skills sur les agents, prompts et API.",
    )
    classification = DocumentClassifier().classify([document])
    gatekeeper = TenderGatekeeper().evaluate(classification)

    analysis = TenderAnalysisService(FailingProvider()).analyze(
        [document],
        classification=classification,
        gatekeeper=gatekeeper,
    )

    assert analysis.analysis_status == "document_non_pertinent"
    assert analysis.gatekeeper is not None
    assert analysis.gatekeeper.message == NON_RELEVANT_MESSAGE
    assert analysis.generated_outputs is None
    assert analysis.display_blocks is not None

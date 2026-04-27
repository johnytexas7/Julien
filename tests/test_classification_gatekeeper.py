from __future__ import annotations

import json

from docx import Document

from julien_ia.core.config import JulienSettings
from julien_ia.services.pipeline import JulienPipeline


FRENCH_SENTENCE = (
    "L’appel d’offres exige une présentation détaillée, une preuve d’assurance, "
    "un échéancier précis et une évaluation financière."
)

def _run_text(tmp_path, text: str):
    source = tmp_path / "document.txt"
    source.write_text(text, encoding="utf-8")
    output_dir = tmp_path / "out"
    result = JulienPipeline(JulienSettings(provider="mock")).run(
        inputs=[source],
        output_dir=output_dir,
    )
    payload = json.loads((output_dir / "analyse_complete.json").read_text(encoding="utf-8"))
    return result, payload, output_dir


def test_claude_skills_document_is_blocked_as_non_relevant(tmp_path):
    result, payload, output_dir = _run_text(
        tmp_path,
        (
            "The Complete Guide to Building Skills for Claude.\n"
            "This tutorial explains agents, prompts, API configuration, MCP tools "
            "and reusable AI workflows."
        ),
    )

    assert result.analysis_status == "document_non_pertinent"
    assert payload["classification"]["document_type"] == "document_non_pertinent"
    assert payload["classification"]["is_tender_related"] is False
    assert payload["classification"]["short_content_summary"]
    assert payload["display_blocks"]["classification_card"]["summary"]
    assert "proposal_card" not in payload["display_blocks"]
    assert "generated_outputs" not in payload
    assert not payload["go_no_go_recommendation"]["decision"].startswith("Go")
    assert payload["go_no_go_recommendation"]["decision"].startswith("Analyse impossible")
    assert not (output_dir / "rapport_et_soumission.docx").exists()
    assert not (output_dir / "rapport_analyse.docx").exists()


def test_ai_training_document_with_tender_vocabulary_is_blocked(tmp_path):
    result, payload, output_dir = _run_text(
        tmp_path,
        (
            "Guide de formation IA pour apprendre à analyser un appel d'offres.\n"
            "Cet exercice pédagogique explique les notions de soumission, devis, "
            "documents à fournir et critères d'évaluation avec un cas fictif. "
            "Il ne constitue pas une demande réelle, aucun donneur d'ouvrage "
            "n'est identifié et aucune date officielle de dépôt n'est fournie."
        ),
    )

    assert result.analysis_status == "document_non_pertinent"
    assert payload["classification"]["document_type"] == "document_non_pertinent"
    assert payload["classification"]["is_tender_related"] is False
    assert "generated_outputs" not in payload
    assert payload["display_blocks"]["essential_card"]["items"]
    assert not (output_dir / "rapport_et_soumission.docx").exists()
    assert not (output_dir / "rapport_analyse.docx").exists()


def test_simple_tender_detects_deadline_insurance_and_financial_submission(tmp_path):
    _, payload, _ = _run_text(
        tmp_path,
        (
            "Appel d’offres pour travaux électriques.\n"
            "Date de dépôt : 15 mai 2026.\n"
            "Assurance responsabilité obligatoire.\n"
            "Soumission financière requise.\n"
        ),
    )

    assert payload["classification"]["document_type"] == "appel_offres"
    assert payload["classification"]["is_tender_related"] is True
    assert payload["analysis_status"] == "analysis_generated"
    assert any("15 mai 2026" in item["date"] for item in payload["deadlines"])
    assert any("Assurance" in item["description"] for item in payload["mandatory_requirements"])
    assert any("financière" in item["description"] for item in payload["deliverables"])
    assert payload["generated_outputs"]["essential_report"]
    assert payload["generated_outputs"]["detailed_report"]
    assert "submission" not in payload["generated_outputs"]
    assert payload["tender_analysis"]["financial_requirements"]
    assert payload["display_blocks"]["classification_card"]["status"] == "appel_offres"
    assert payload["display_blocks"]["essential_card"]["items"]
    assert "proposal_card" not in payload["display_blocks"]


def test_oxfam_like_consultation_populates_display_cards_from_document_evidence(tmp_path):
    _, payload, _ = _run_text(
        tmp_path,
        (
            "Oxfam France - Consultation commerciale campagne de face-a-face\n"
            "Consultation commerciale pour une prestation de recrutement de donateurs reguliers.\n"
            "Date de publication : 06/04/2026\n"
            "Reponse souhaitee : avant le 15/05/2026\n"
            "Appel d'offres n : AO-OFR-ECL-2026-001\n"
            "PARTIE 1 : Instructions aux soumissionnaires\n"
            "La proposition du prestataire devra inclure une note methodologique, "
            "une proposition financiere et une attestation d'assurance.\n"
            "Documents a fournir:\n"
            "- Memoire technique.\n"
            "- Proposition financiere.\n"
        ),
    )

    dates = payload["display_blocks"]["important_dates_card"]["items"]
    requirements = payload["display_blocks"]["mandatory_requirements_card"]["items"]
    documents = payload["display_blocks"]["required_documents_card"]["items"]
    missing = payload["display_blocks"]["missing_information_card"]["items"]

    assert any("06/04/2026" in item for item in dates)
    assert any("15/05/2026" in item for item in dates)
    assert any("note methodologique" in item.lower() for item in requirements)
    assert any("Memoire technique" in item for item in documents)
    assert not any("Date de depot" in item for item in missing)


def test_ambiguous_technical_document_requires_validation(tmp_path):
    _, payload, output_dir = _run_text(
        tmp_path,
        (
            "Spécifications techniques pour installation électrique.\n"
            "Livrables: schémas, essais et documentation de maintenance.\n"
            "Aucune date de dépôt ni instruction aux soumissionnaires."
        ),
    )

    assert payload["analysis_status"] == "document_a_valider"
    assert payload["classification"]["document_type"] in {"document_support_pertinent", "inconnu"}
    assert "generated_outputs" not in payload
    assert not (output_dir / "rapport_et_soumission.docx").exists()
    assert not (output_dir / "rapport_analyse.docx").exists()


def test_missing_tender_information_is_not_invented(tmp_path):
    _, payload, _ = _run_text(
        tmp_path,
        "Appel d’offres pour services généraux. Les travaux comprennent le nettoyage.",
    )

    missing_reasons = [item["reason"] for item in payload["missing_information"]]
    assert "Non trouvé dans les documents soumis." in missing_reasons
    assert payload["generated_outputs"]["essential_report"]["important_dates"] == [
        "Non trouvé dans les documents soumis."
    ]
    assert "submission" not in payload["generated_outputs"]
    assert payload["tender_analysis"]["financial_requirements"] == [
        "Non trouvé dans les documents soumis."
    ]


def test_french_encoding_is_preserved_in_json_txt_docx_and_journal(tmp_path):
    _, _, output_dir = _run_text(tmp_path, FRENCH_SENTENCE)

    json_text = (output_dir / "analyse_complete.json").read_text(encoding="utf-8")
    txt_text = (output_dir / "rapport_analyse.txt").read_text(encoding="utf-8")
    journal_text = (output_dir / "journal_traitement.txt").read_text(encoding="utf-8")
    docx = Document(output_dir / "rapport_analyse.docx")
    docx_text = "\n".join(paragraph.text for paragraph in docx.paragraphs)

    assert FRENCH_SENTENCE in json_text
    assert FRENCH_SENTENCE in txt_text
    assert FRENCH_SENTENCE in journal_text
    assert FRENCH_SENTENCE in docx_text
    assert "\\u00e9" not in json_text

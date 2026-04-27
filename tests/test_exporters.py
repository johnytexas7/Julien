from __future__ import annotations

import json

import pytest

from julien_ia.ai.mock_provider import MockAIProvider
from julien_ia.exporters.json_exporter import JsonExporter
from julien_ia.exporters.txt_exporter import TxtExporter
from julien_ia.exporters.docx_exporter import DocxExporter
from julien_ia.exporters.pdf_exporter import PdfExporter
from julien_ia.models.document import DocumentKind, NormalizedDocument
from julien_ia.services.tender_analysis import TenderAnalysisService


def _analysis():
    document = NormalizedDocument(
        file_name="sample.txt",
        file_type=DocumentKind.TXT,
        extracted_text="APPEL D'OFFRES - Test\nExigences obligatoires:\n- Assurance\n",
    )
    return TenderAnalysisService(MockAIProvider()).analyze([document])


def test_exports_json(tmp_path):
    output = JsonExporter().export(_analysis(), tmp_path / "analysis.json")

    payload = json.loads(output.read_text(encoding="utf-8"))
    assert "project_summary" in payload
    assert "proposal_draft" not in payload
    assert "generated_outputs" in payload
    assert "display_blocks" in payload
    assert payload["display_blocks"]["executive_summary_card"]["title"] == "Résumé exécutif"
    assert "proposal_card" not in payload["display_blocks"]
    assert "submission" not in payload["generated_outputs"]


def test_exports_txt(tmp_path):
    analysis = _analysis()
    blocks = analysis.display_blocks
    assert blocks is not None

    output = TxtExporter().export(analysis, tmp_path / "analysis.txt")

    text = output.read_text(encoding="utf-8")
    assert "JULIEN.IA - LIVRABLES D'APPEL D'OFFRES" in text
    assert blocks.summary_card.title in text
    assert blocks.summary_card.full_text in text
    assert blocks.important_dates_card.title in text
    assert blocks.important_dates_card.items[0] in text
    assert blocks.mandatory_requirements_card.title in text
    assert blocks.mandatory_requirements_card.items[0] in text
    assert blocks.required_documents_card.title in text
    assert blocks.risks_card.title in text
    assert blocks.missing_information_card.title in text
    assert blocks.recommendation_card.title in text
    assert blocks.recommendation_card.full_text in text
    assert blocks.detailed_card.title in text
    assert blocks.detailed_card.sections[0].title in text
    assert blocks.questions_card.title in text
    assert blocks.detailed_analysis_card.title in text
    assert "Proposition de soumission" not in text
    assert "Réponse commerciale" not in text
    assert "RÃ" not in text
    assert "Ã©" not in text


def test_exports_docx(tmp_path):
    docx = pytest.importorskip("docx")
    analysis = _analysis()
    blocks = analysis.display_blocks
    assert blocks is not None

    output = DocxExporter().export(analysis, tmp_path / "rapport_analyse.docx")

    assert output.exists()
    assert output.stat().st_size > 0
    document = docx.Document(output)
    text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    assert "Julien.IA - Livrables d'appel d'offres" in text
    assert blocks.summary_card.title in text
    assert blocks.summary_card.full_text in text
    assert blocks.detailed_card.title in text
    assert blocks.detailed_card.sections[0].title in text
    assert blocks.questions_card.title in text
    assert "Proposition de soumission" not in text
    assert "Réponse commerciale" not in text
    assert blocks.recommendation_card.full_text in text
    assert "RÃ" not in text
    assert "Ã©" not in text


def test_exports_pdf_uses_display_blocks(tmp_path):
    pytest.importorskip("reportlab")
    pypdf = pytest.importorskip("pypdf")
    analysis = _analysis()
    blocks = analysis.display_blocks
    assert blocks is not None

    output = PdfExporter().export(analysis, tmp_path / "rapport_julien_ia.pdf")

    reader = pypdf.PdfReader(str(output))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "JULIEN.IA - LIVRABLES D'APPEL D'OFFRES" in text
    assert blocks.summary_card.title in text
    assert blocks.detailed_card.title in text
    assert blocks.questions_card.title in text
    assert "Proposition de soumission" not in text

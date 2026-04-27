from __future__ import annotations

import json

from julien_ia.core.config import JulienSettings
from julien_ia.services.pipeline import JulienPipeline


def test_pipeline_with_fake_tender_exports_json_and_txt(tmp_path):
    source = tmp_path / "ao.txt"
    source.write_text(
        "APPEL D'OFFRES - Services de maintenance\n"
        "Donneur d'ouvrage: Ville Exemple\n"
        "Lieu: Montreal\n"
        "Date limite de depot: 2026-06-15 14:00\n"
        "Exigences obligatoires:\n- Assurance responsabilite civile\n"
        "\nDocuments a fournir:\n- Formulaire signe\n",
        encoding="utf-8",
    )
    output_dir = tmp_path / "out"

    result = JulienPipeline(JulienSettings(provider="mock")).run(
        inputs=[source],
        output_dir=output_dir,
    )

    assert len(result.exported_files) >= 4
    json_path = output_dir / "analyse_complete.json"
    txt_path = output_dir / "rapport_analyse.txt"
    journal_path = output_dir / "journal_traitement.txt"
    zip_path = output_dir / "livrables_julien_ia.zip"
    docx_path = output_dir / "rapport_analyse.docx"
    assert json_path.exists()
    assert txt_path.exists()
    assert docx_path.exists()
    assert journal_path.exists()
    assert zip_path.exists()
    assert result.detected_files == 1
    assert result.analyzed_files == 1
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["analysis_status"] == "analysis_generated"
    assert payload["classification"]["document_type"] == "appel_offres"
    assert payload["go_no_go_recommendation"]["decision"] == "Répondre sous condition"
    assert payload["generated_outputs"]["essential_report"]["title"] == "Services de maintenance"
    assert payload["generated_outputs"]["detailed_report"]["compliance_grid"]
    assert "submission" not in payload["generated_outputs"]
    assert "proposal_draft" not in payload
    assert payload["tender_analysis"]["executive_summary"]

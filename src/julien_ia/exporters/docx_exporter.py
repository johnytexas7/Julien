"""DOCX analysis report export."""

from __future__ import annotations

from pathlib import Path

from julien_ia.core.exceptions import ExportError
from julien_ia.exporters.txt_exporter import ExportSection, display_block_sections
from julien_ia.models.analysis import AnalysisStatus, JulienAnalysis


class DocxExporter:
    def export(self, analysis: JulienAnalysis, output_path: Path) -> Path:
        try:
            from docx import Document
        except ImportError as exc:  # pragma: no cover - dependency declared
            raise ExportError("python-docx is required for DOCX export.") from exc

        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            doc = Document()
            if analysis.display_blocks:
                self._write_display_blocks(doc, analysis)
            elif analysis.analysis_status != AnalysisStatus.ANALYSIS_GENERATED:
                self._write_gatekeeper(doc, analysis)
            elif analysis.generated_outputs:
                self._write_generated_outputs(doc, analysis)
            else:
                self._write_legacy(doc, analysis)
            doc.save(output_path)
            return output_path
        except OSError as exc:
            raise ExportError(f"Unable to write DOCX export: {output_path}") from exc

    def _write_display_blocks(self, doc, analysis: JulienAnalysis) -> None:
        blocks = analysis.display_blocks
        assert blocks is not None
        title = (
            "Julien.IA - Livrables d'appel d'offres"
            if analysis.analysis_status == AnalysisStatus.ANALYSIS_GENERATED
            else "Julien.IA - Vérification du type de document"
        )
        doc.add_heading(title, level=1)
        for section in display_block_sections(blocks):
            self._write_display_section(doc, section)

    def _write_display_section(self, doc, section: ExportSection) -> None:
        doc.add_heading(section.title, level=2)
        for paragraph in section.paragraphs:
            if paragraph.strip():
                doc.add_paragraph(paragraph.strip())
        if section.items:
            self._add_bullets(doc, list(section.items))

    def _write_gatekeeper(self, doc, analysis: JulienAnalysis) -> None:
        doc.add_heading("Julien.IA - Vérification du type de document", level=1)
        doc.add_paragraph("Aucune analyse d'appel d'offres ne sera générée.")
        if analysis.gatekeeper:
            doc.add_paragraph(analysis.gatekeeper.message)
        if analysis.classification:
            classification = analysis.classification
            doc.add_heading("Classification", level=2)
            doc.add_paragraph(f"Type détecté: {classification.document_type.value}")
            doc.add_paragraph(f"Confiance: {classification.confidence:.2f}")
            doc.add_paragraph(f"Raison: {classification.reason}")
            doc.add_heading("Signaux détectés", level=3)
            self._add_bullets(doc, classification.detected_signals)
            doc.add_heading("Signaux manquants", level=3)
            self._add_bullets(doc, classification.missing_signals)

    def _write_generated_outputs(self, doc, analysis: JulienAnalysis) -> None:
        outputs = analysis.generated_outputs
        assert outputs is not None
        essential = outputs.essential_report
        detailed = outputs.detailed_report

        doc.add_heading("Julien.IA - Rapport d'analyse d'appel d'offres", level=1)
        doc.add_heading("Rapport essentiel", level=2)
        doc.add_paragraph(f"Titre: {essential.title or 'Non trouvé dans les documents soumis.'}")
        doc.add_paragraph(f"Résumé du besoin: {essential.need_summary}")
        doc.add_paragraph(f"Ce qui est demandé: {essential.requested_work}")
        for title, values in [
            ("Dates importantes", essential.important_dates),
            ("Exigences obligatoires", essential.mandatory_requirements),
            ("Documents à fournir", essential.required_documents),
            ("Risques majeurs", essential.major_risks),
            ("Points à confirmer", essential.points_to_confirm),
        ]:
            doc.add_heading(title, level=3)
            self._add_bullets(doc, values)
        doc.add_paragraph(f"Recommandation: {essential.simple_recommendation}")
        doc.add_paragraph(f"Décision proposée: {essential.proposed_decision}")

        doc.add_heading("Rapport détaillé", level=2)
        for title, body in [
            ("Résumé exécutif", detailed.executive_summary),
            ("Analyse complète", detailed.full_analysis),
            ("Analyse de faisabilité", detailed.feasibility_analysis),
        ]:
            doc.add_heading(title, level=3)
            doc.add_paragraph(body)
        for title, values in [
            ("Spécifications techniques", detailed.technical_specifications),
            ("Exigences administratives", detailed.administrative_requirements),
            ("Exigences contractuelles", detailed.contractual_requirements),
            ("Exigences de conformité", detailed.compliance_requirements),
            ("Livrables attendus", detailed.expected_deliverables),
            ("Échéancier", detailed.schedule),
            ("Risques", detailed.risks),
            ("Informations manquantes", detailed.missing_information),
            ("Hypothèses", detailed.assumptions),
            ("Recommandations", detailed.recommendations),
        ]:
            doc.add_heading(title, level=3)
            self._add_bullets(doc, values)

        self._write_compliance_table(doc, analysis)

    def _write_legacy(self, doc, analysis: JulienAnalysis) -> None:
        summary = analysis.project_summary
        doc.add_heading("Julien.IA - Rapport d'analyse", level=1)
        doc.add_paragraph(summary.executive_summary)
        sections = [
            ("Objet du mandat", summary.scope or "Non trouvé dans les documents soumis."),
            ("Analyse détaillée", summary.detailed_summary),
            ("Recommandation", analysis.go_no_go_recommendation.justification),
        ]
        for title, body in sections:
            doc.add_heading(title, level=2)
            doc.add_paragraph(body)
        self._write_compliance_table(doc, analysis)

    def _write_compliance_table(self, doc, analysis: JulienAnalysis) -> None:
        doc.add_heading("Tableau de conformité", level=2)
        table = doc.add_table(rows=1, cols=4)
        hdr = table.rows[0].cells
        hdr[0].text = "Exigence"
        hdr[1].text = "Réponse"
        hdr[2].text = "Conforme"
        hdr[3].text = "Preuve"
        for row in analysis.compliance_matrix:
            cells = table.add_row().cells
            cells[0].text = row.requirement
            cells[1].text = row.response
            cells[2].text = "À confirmer" if row.compliant is None else str(row.compliant)
            cells[3].text = row.evidence or ""

    @staticmethod
    def _add_bullets(doc, values: list[str]) -> None:
        if not values:
            doc.add_paragraph("Non trouvé dans les documents soumis.")
            return
        for value in values:
            doc.add_paragraph(value, style="List Bullet")

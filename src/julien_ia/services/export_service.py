"""High-level export service."""

from __future__ import annotations

from pathlib import Path

from julien_ia.core.exceptions import ExportError
from julien_ia.exporters import (
    CsvExporter,
    DocxExporter,
    JsonExporter,
    PdfExporter,
    TxtExporter,
    XlsxExporter,
    ZipExporter,
)
from julien_ia.models.analysis import AnalysisStatus, JulienAnalysis
from julien_ia.models.document import NormalizedDocument
from julien_ia.services.output_composition import OutputCompositionService


class ExportService:
    def __init__(self) -> None:
        self.last_warnings: list[str] = []
        self.csv_exporter = CsvExporter()
        self.docx_exporter = DocxExporter()
        self.json_exporter = JsonExporter()
        self.pdf_exporter = PdfExporter()
        self.txt_exporter = TxtExporter()
        self.xlsx_exporter = XlsxExporter()
        self.zip_exporter = ZipExporter()

    def export_initial_bundle(
        self,
        analysis: JulienAnalysis,
        output_dir: Path,
        documents: list[NormalizedDocument] | None = None,
        warnings: list[str] | None = None,
        session_id: str | None = None,
    ) -> list[Path]:
        self.last_warnings = []
        should_generate_analysis_exports = (
            analysis.analysis_status == AnalysisStatus.ANALYSIS_GENERATED
        )
        if should_generate_analysis_exports and analysis.generated_outputs is None:
            OutputCompositionService().compose(analysis)
        output_dir.mkdir(parents=True, exist_ok=True)
        exported: list[Path] = [
            self.json_exporter.export(analysis, output_dir / "analyse_complete.json"),
            self.txt_exporter.export(analysis, output_dir / "rapport_analyse.txt"),
        ]

        if should_generate_analysis_exports:
            exported.append(
                self.csv_exporter.export_compliance_matrix(
                    analysis, output_dir / "grille_conformite.csv"
                )
            )

            optional_exports = [
                (
                    "XLSX",
                    lambda: self.xlsx_exporter.export(
                        analysis, output_dir / "tableaux_julien_ia.xlsx"
                    ),
                ),
                (
                    "DOCX",
                    lambda: self.docx_exporter.export(
                        analysis, output_dir / "rapport_analyse.docx"
                    ),
                ),
                (
                    "PDF",
                    lambda: self.pdf_exporter.export(
                        analysis, output_dir / "rapport_julien_ia.pdf"
                    ),
                ),
            ]

            for label, exporter in optional_exports:
                try:
                    exported.append(exporter())
                except ExportError as exc:
                    self.last_warnings.append(f"{label} export ignoré: {exc}")

        exported.append(
            self._export_journal(
                output_dir / "journal_traitement.txt",
                analysis=analysis,
                session_id=session_id,
                documents=documents or [],
                warnings=(warnings or []) + self.last_warnings,
            )
        )
        zip_path = self.zip_exporter.export(exported, output_dir / "livrables_julien_ia.zip")
        exported.append(zip_path)
        return exported

    def _export_journal(
        self,
        output_path: Path,
        analysis: JulienAnalysis,
        session_id: str | None,
        documents: list[NormalizedDocument],
        warnings: list[str],
    ) -> Path:
        lines = [
            "JULIEN.IA - JOURNAL DE TRAITEMENT",
            "=" * 35,
            f"Session: {session_id or 'non renseignée'}",
            f"Documents lus: {len(documents)}",
            f"Statut analyse: {analysis.analysis_status.value}",
            "",
            "INVENTAIRE",
            "-" * 10,
        ]
        if documents:
            for doc in documents:
                lines.append(
                    f"- {doc.file_name} | type={doc.file_type.value} | "
                    f"status={doc.extraction_status} | confiance={doc.confidence_score:.2f}"
                )
        else:
            lines.append("- Aucun document normalisé transmis au journal.")
        if analysis.classification:
            lines.extend(
                [
                    "",
                    "CLASSIFICATION",
                    "-" * 14,
                    f"Type détecté: {analysis.classification.document_type.value}",
                    f"Pertinent appel d'offres: {analysis.classification.is_tender_related}",
                    f"Confiance: {analysis.classification.confidence:.2f}",
                    f"Raison: {analysis.classification.reason}",
                ]
            )
        if documents:
            lines.extend(["", "APERÇU DU CONTENU", "-" * 17])
            for doc in documents[:3]:
                preview = (doc.text_content or doc.extracted_text or "").strip()
                if preview:
                    lines.append(f"- {doc.file_name}: {preview[:500]}")
        lines.extend(["", "AVERTISSEMENTS", "-" * 14])
        lines.extend([f"- {warning}" for warning in warnings] or ["- Aucun"])
        output_path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
        return output_path

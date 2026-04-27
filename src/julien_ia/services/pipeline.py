"""End-to-end Julien.IA pipeline."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Protocol

from julien_ia.ai.provider_factory import AIProviderFactory
from julien_ia.core.config import JulienSettings
from julien_ia.core.exceptions import PipelineCancelledError
from julien_ia.models.document import ExtractedDocument, ExtractionIssue
from julien_ia.extractors.registry import ExtractorRegistry
from julien_ia.models.analysis import AnalysisStatus
from julien_ia.models.analysis import PipelineResult
from julien_ia.models.document import DocumentBatch
from julien_ia.services.document_classifier import DocumentClassifier
from julien_ia.services.export_service import ExportService
from julien_ia.services.ingestion import DocumentIngestionService
from julien_ia.services.normalization import DocumentNormalizer
from julien_ia.services.compliance_service import ComplianceService
from julien_ia.services.display_blocks import DisplayBlockService
from julien_ia.services.output_composition import OutputCompositionService
from julien_ia.services.risk_service import RiskService
from julien_ia.services.session import JulienSession
from julien_ia.services.tender_gatekeeper import TenderGatekeeper
from julien_ia.services.tender_analysis import TenderAnalysisService
from julien_ia.services.web_search import ControlledWebSearchService


ProgressCallback = Callable[[str, int, str | None, int | None, int | None], None]


class CancellationToken(Protocol):
    def is_cancelled(self) -> bool:
        """Return whether the current pipeline run should stop."""


class JulienPipeline:
    def __init__(self, settings: JulienSettings | None = None) -> None:
        self.settings = settings or JulienSettings.from_env()
        self.ingestion = DocumentIngestionService(self.settings)
        self.extractors = ExtractorRegistry()
        self.normalizer = DocumentNormalizer()
        self.compliance_service = ComplianceService()
        self.display_blocks = DisplayBlockService()
        self.export_service = ExportService()
        self.risk_service = RiskService()
        self.output_composition = OutputCompositionService()
        self.web_search = ControlledWebSearchService()

    def run(
        self,
        inputs: list[Path] | None = None,
        raw_text: str | None = None,
        output_dir: Path | None = None,
        progress_callback: ProgressCallback | None = None,
        cancellation_token: CancellationToken | None = None,
        force_tender_analysis: bool = False,
    ) -> PipelineResult:
        def report(
            stage: str,
            percent: int,
            message: str | None = None,
            documents_read: int | None = None,
            documents_total: int | None = None,
        ) -> None:
            if progress_callback:
                progress_callback(stage, percent, message, documents_read, documents_total)

        def check_cancelled() -> None:
            if cancellation_token and cancellation_token.is_cancelled():
                raise PipelineCancelledError("Analysis was cancelled by the user.")

        report("preparation", 2, "Préparation de la session locale.")
        with JulienSession(
            base_dir=self.settings.work_dir,
            keep_files=self.settings.keep_session_files,
        ) as session:
            check_cancelled()
            ingested, warnings = self.ingestion.ingest(
                inputs=inputs,
                work_dir=session.input_dir,
                raw_text=raw_text,
            )
            report(
                "ingestion",
                12,
                f"{len(ingested)} document(s) détecté(s).",
                0,
                len(ingested),
            )
            normalized = []
            total = max(len(ingested), 1)
            for index, item in enumerate(ingested, start=1):
                check_cancelled()
                try:
                    extracted = self.extractors.extract(item)
                except Exception as exc:
                    extracted = ExtractedDocument(
                        source_name=item.source_name,
                        kind=item.kind,
                        file_path=str(item.path) if item.path else None,
                        issues=[
                            ExtractionIssue(
                                code="extraction_failed",
                                message=f"Extraction failed: {exc}",
                                severity="error",
                            )
                        ],
                        confidence=0.0,
                    )
                normalized.append(self.normalizer.normalize(extracted))
                report(
                    "extraction",
                    12 + int(28 * index / total),
                    f"Document lu: {item.source_name}",
                    index,
                    len(ingested),
                )

            check_cancelled()
            batch = DocumentBatch(
                session_id=session.session_id,
                documents=normalized,
                ingestion_warnings=warnings,
                detected_files=len(ingested),
            )
            report("configuration_ia", 45, "Chargement du fournisseur IA.")
            provider = AIProviderFactory.create(self.settings)
            report("classification", 50, "Vérification du type de document.")
            check_cancelled()
            classification = DocumentClassifier(
                provider=provider,
                temperature=0.0,
                max_tokens=1200,
            ).classify(batch.documents)
            gatekeeper_service = TenderGatekeeper()
            gatekeeper = gatekeeper_service.evaluate(
                classification,
                force_tender_analysis=force_tender_analysis,
            )
            if gatekeeper.forced:
                warnings.append(gatekeeper.message)

            target_output = output_dir or session.output_dir
            if not gatekeeper.can_analyze:
                analysis = gatekeeper_service.build_stopped_analysis(
                    batch.documents,
                    classification,
                    gatekeeper,
                )
                self.display_blocks.compose(analysis)
                warnings.append(gatekeeper.message)
                report("exports", 88, "Génération du rapport de classification.")
                exported = self.export_service.export_initial_bundle(
                    analysis,
                    target_output,
                    documents=batch.documents,
                    warnings=warnings,
                    session_id=session.session_id,
                )
                warnings.extend(self.export_service.last_warnings)
                report("termine", 100, gatekeeper.message)
                return PipelineResult(
                    session_id=session.session_id,
                    analysis=analysis,
                    classification=classification,
                    gatekeeper=gatekeeper,
                    analysis_status=gatekeeper.analysis_status,
                    exported_files=[str(path) for path in exported],
                    warnings=warnings,
                    errors=[error for doc in normalized for error in doc.errors],
                    detected_files=batch.detected_files,
                    analyzed_files=self._analyzed_count(normalized),
                    output_dir=str(target_output),
                )

            analysis_service = TenderAnalysisService(
                provider,
                temperature=self.settings.temperature,
                max_tokens=self.settings.max_tokens,
            )
            report("analyse", 58, "Analyse structurée du dossier.")
            check_cancelled()
            analysis = analysis_service.analyze(
                batch.documents,
                classification=classification,
                gatekeeper=gatekeeper,
            )
            if analysis.analysis_status != AnalysisStatus.ANALYSIS_GENERATED:
                self.display_blocks.compose(analysis)
                warnings.extend(analysis.warnings)
                errors = [error for doc in normalized for error in doc.errors] + analysis.errors
                report("exports", 88, "Génération du rapport de validation.")
                exported = self.export_service.export_initial_bundle(
                    analysis,
                    target_output,
                    documents=batch.documents,
                    warnings=warnings,
                    session_id=session.session_id,
                )
                warnings.extend(self.export_service.last_warnings)
                report("termine", 100, "Analyse à valider.")
                return PipelineResult(
                    session_id=session.session_id,
                    analysis=analysis,
                    classification=classification,
                    gatekeeper=gatekeeper,
                    analysis_status=analysis.analysis_status,
                    exported_files=[str(path) for path in exported],
                    warnings=warnings,
                    errors=errors,
                    detected_files=batch.detected_files,
                    analyzed_files=self._analyzed_count(normalized),
                    output_dir=str(target_output),
                )

            report("conformite", 74, "Construction des risques et de la conformité.")
            check_cancelled()
            self.compliance_service.enrich(analysis)
            self.risk_service.enrich(analysis, batch.documents)
            if self.settings.web_search_enabled:
                web_result = self.web_search.search(
                    analysis.project_summary.title or "appel d'offres",
                    "Recherche web contrôlée activée dans les paramètres IA",
                )
                if web_result.warning:
                    warnings.append(web_result.warning)
            self.output_composition.compose(analysis)
            self.display_blocks.compose(analysis)
            if (
                analysis_service.last_parsed_response
                and not analysis_service.last_parsed_response.ok
            ):
                raw_path = target_output / "reponse_ia_brute.txt"
                analysis_service.response_parser.save_raw(
                    analysis_service.last_parsed_response,
                    raw_path,
                )
                warnings.append(
                    f"Parsing de la réponse IA échoué; réponse brute enregistrée dans {raw_path}."
                )
            report("exports", 88, "Génération des livrables locaux.")
            check_cancelled()
            exported = self.export_service.export_initial_bundle(
                analysis,
                target_output,
                documents=batch.documents,
                warnings=warnings,
                session_id=session.session_id,
            )
            warnings.extend(self.export_service.last_warnings)
            report("termine", 100, "Analyse terminée.")
            return PipelineResult(
                session_id=session.session_id,
                analysis=analysis,
                classification=classification,
                gatekeeper=gatekeeper,
                analysis_status=analysis.analysis_status,
                exported_files=[str(path) for path in exported],
                warnings=warnings,
                errors=[error for doc in normalized for error in doc.errors],
                detected_files=batch.detected_files,
                analyzed_files=self._analyzed_count(normalized),
                output_dir=str(target_output),
            )

    @staticmethod
    def _analyzed_count(documents) -> int:
        return len(
            [
                doc
                for doc in documents
                if doc.extraction_status in {"success", "warning"}
                and bool((doc.extracted_text or "").strip())
            ]
        )

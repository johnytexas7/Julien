"""Gatekeeper that prevents tender analysis on irrelevant documents."""

from __future__ import annotations

from julien_ia.models.analysis import (
    AnalysisStatus,
    ConfidenceLevel,
    ConfidenceScore,
    DocumentClassification,
    DocumentType,
    GoNoGoRecommendation,
    JulienAnalysis,
    ProjectSummary,
    TenderGatekeeperResult,
)
from julien_ia.models.document import NormalizedDocument


NON_TENDER_MESSAGE = (
    "Le document soumis ne semble pas être un appel d’offres, un devis, un addenda, "
    "un contrat ou un document contractuel pertinent."
)

AMBIGUOUS_MESSAGE = (
    "Document à valider. Julien.IA a lu le contenu, mais les signaux d’appel "
    "d’offres ou de document contractuel sont insuffisants pour lancer une analyse spécialisée."
)


class TenderGatekeeper:
    """Decide whether tender analysis may continue after classification."""

    def evaluate(
        self,
        classification: DocumentClassification,
        force_tender_analysis: bool = False,
    ) -> TenderGatekeeperResult:
        if (
            classification.document_type == DocumentType.DOCUMENT_NON_PERTINENT
            and classification.confidence >= 0.65
        ):
            return TenderGatekeeperResult(
                analysis_status=AnalysisStatus.DOCUMENT_NON_PERTINENT,
                can_analyze=False,
                requires_user_confirmation=False,
                message=NON_TENDER_MESSAGE,
                reason=classification.reason,
                forced=False,
            )

        if self._can_analyze_directly(classification):
            return TenderGatekeeperResult(
                analysis_status=AnalysisStatus.ANALYSIS_GENERATED,
                can_analyze=True,
                requires_user_confirmation=False,
                message="Document compatible avec une analyse d’appel d’offres.",
                reason=classification.reason,
                forced=False,
            )

        if force_tender_analysis and classification.document_type != DocumentType.DOCUMENT_NON_PERTINENT:
            return TenderGatekeeperResult(
                analysis_status=AnalysisStatus.ANALYSIS_GENERATED,
                can_analyze=True,
                requires_user_confirmation=False,
                message="Analyse lancée après confirmation utilisateur sur un document ambigu.",
                reason=classification.reason,
                forced=True,
            )

        return TenderGatekeeperResult(
            analysis_status=AnalysisStatus.DOCUMENT_A_VALIDER,
            can_analyze=False,
            requires_user_confirmation=True,
            message=AMBIGUOUS_MESSAGE,
            reason=classification.reason,
            forced=False,
        )

    def build_stopped_analysis(
        self,
        documents: list[NormalizedDocument],
        classification: DocumentClassification,
        gatekeeper: TenderGatekeeperResult,
    ) -> JulienAnalysis:
        decision = (
            "Analyse impossible parce que le document n’est pas un appel d’offres"
            if gatekeeper.analysis_status == AnalysisStatus.DOCUMENT_NON_PERTINENT
            else "Analyse impossible parce que les informations sont insuffisantes"
        )
        document_names = ", ".join(doc.file_name for doc in documents) or "document soumis"
        return JulienAnalysis(
            classification=classification,
            gatekeeper=gatekeeper,
            analysis_status=gatekeeper.analysis_status,
            project_summary=ProjectSummary(
                title="Analyse non générée",
                contracting_authority=None,
                dossier_type=classification.document_type.value,
                location=None,
                scope=None,
                short_summary=classification.short_content_summary or gatekeeper.message,
                executive_summary=classification.reason or gatekeeper.message,
                detailed_summary=(
                    f"Documents lus: {document_names}\n"
                    f"Type détecté: {classification.document_type.value}\n"
                    f"Confiance: {classification.confidence:.2f}\n"
                    f"Raison: {classification.reason}\n"
                    f"Résumé court: {classification.short_content_summary or 'Non trouvé dans les documents soumis.'}"
                ),
                critical_points=classification.detected_signals,
            ),
            document_inventory=self._inventory(documents),
            missing_information=[
                {
                    "item": "Dossier d’appel d’offres ou de soumission",
                    "reason": "Non trouvé dans les documents soumis.",
                    "impact": "Aucune analyse d’appel d’offres ne peut être générée automatiquement.",
                    "recommended_action": (
                        "Soumettre un appel d’offres, un devis, un addenda, "
                        "un contrat ou un document contractuel pertinent."
                    ),
                }
            ],
            go_no_go_recommendation=GoNoGoRecommendation(
                decision=decision,
                justification=gatekeeper.message,
                missing_information=classification.missing_signals,
                confidence=ConfidenceLevel.HIGH
                if gatekeeper.analysis_status == AnalysisStatus.DOCUMENT_NON_PERTINENT
                else ConfidenceLevel.LOW,
            ),
            confidence_score=ConfidenceScore(
                global_score=classification.confidence,
                level=ConfidenceLevel.HIGH
                if classification.confidence >= 0.75
                else ConfidenceLevel.MEDIUM,
                rationale=classification.reason,
            ),
            warnings=[gatekeeper.message],
        )

    def _can_analyze_directly(self, classification: DocumentClassification) -> bool:
        if not classification.is_tender_related:
            return False
        if classification.document_type in {
            DocumentType.DOCUMENT_SUPPORT_PERTINENT,
            DocumentType.INCONNU,
        }:
            return False
        return classification.confidence >= 0.55

    @staticmethod
    def _inventory(documents: list[NormalizedDocument]) -> list[dict]:
        return [
            {
                "file_name": doc.file_name,
                "file_path": doc.file_path,
                "file_type": doc.file_type.value,
                "extraction_status": doc.extraction_status,
                "confidence": doc.confidence_score,
                "approximate_pages": doc.approximate_pages,
                "approximate_lines": doc.approximate_lines,
                "requires_ocr": doc.requires_ocr,
                "warnings": doc.warnings,
                "errors": doc.errors,
                "extraction_errors": [issue.model_dump() for issue in doc.extraction_errors],
            }
            for doc in documents
        ]

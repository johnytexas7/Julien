"""Build display-ready blocks for the browser UI."""

from __future__ import annotations

from julien_ia.models.analysis import (
    AnalysisStatus,
    DisplayBlocks,
    DisplayClassificationCard,
    DisplayListCard,
    DisplaySection,
    DisplaySectionsCard,
    DisplayTextCard,
    JulienAnalysis,
)


NO_INFO = "Non trouvé dans les documents soumis."
EXPECTED_DOCUMENTS = (
    "Veuillez soumettre un appel d’offres, un devis, un addenda, "
    "un contrat ou un document contractuel pertinent."
)


class DisplayBlockService:
    """Create stable, readable UI blocks from the analysis schema."""

    def compose(self, analysis: JulienAnalysis) -> DisplayBlocks:
        if analysis.analysis_status == AnalysisStatus.ANALYSIS_GENERATED:
            blocks = self._for_generated_analysis(analysis)
        else:
            blocks = self._for_stopped_analysis(analysis)
        analysis.display_blocks = blocks
        return blocks

    def _for_generated_analysis(self, analysis: JulienAnalysis) -> DisplayBlocks:
        recommendation = analysis.go_no_go_recommendation
        summary = analysis.project_summary
        tender = analysis.tender_analysis
        identification_items = self._clean_items(
            [
                f"Titre: {tender.tender_identification.title}",
                f"Numéro de référence: {tender.tender_identification.reference_number}",
                f"Donneur d’ouvrage: {tender.tender_identification.buyer_or_client}",
                f"Date de publication: {tender.tender_identification.publication_date}",
                f"Date limite: {tender.tender_identification.response_deadline}",
            ]
        )
        detailed_sections = [
            DisplaySection(title="Contexte", body=summary.executive_summary),
            DisplaySection(title="Portée", body=tender.scope),
            DisplaySection(title="Analyse détaillée", items=tender.detailed_explanation),
        ]
        essential_items = self._clean_items(
            [
                tender.executive_summary,
                tender.mandate_object,
                *self._prefix_items("Date", tender.important_dates),
                *self._prefix_items("Exigence", tender.mandatory_requirements),
                *self._prefix_items("Document", tender.required_documents),
            ]
        )
        summary_full = self._paragraphs(
            tender.executive_summary,
            tender.mandate_object,
            summary.detailed_summary,
        )
        important_dates = self._clean_items(tender.important_dates)
        mandatory_requirements = self._clean_items(tender.mandatory_requirements)
        required_documents = self._clean_items(tender.required_documents)
        risks = self._clean_items(tender.risks)
        missing = self._clean_items(tender.missing_information)

        recommendation_full = self._paragraphs(
            f"{recommendation.decision}: {recommendation.justification}",
            *recommendation.strengths,
            *self._prefix_items("Point faible", recommendation.weaknesses),
            *self._prefix_items("Risque", recommendation.risks),
            *self._prefix_items("À confirmer", recommendation.missing_information),
        )

        return DisplayBlocks(
            classification_card=self._classification_card(analysis),
            summary_card=DisplayTextCard(
                title="Résumé exécutif",
                preview=self._preview(summary_full),
                full_text=summary_full or NO_INFO,
            ),
            executive_summary_card=DisplayTextCard(
                title="Résumé exécutif",
                preview=self._preview(tender.executive_summary),
                full_text=tender.executive_summary or NO_INFO,
            ),
            identification_card=DisplayListCard(
                title="Identification de l’appel d’offres",
                items=identification_items or [NO_INFO],
            ),
            mandate_object_card=DisplayTextCard(
                title="Objet du mandat",
                preview=self._preview(tender.mandate_object),
                full_text=tender.mandate_object or NO_INFO,
            ),
            important_dates_card=DisplayListCard(
                title="Dates importantes",
                items=important_dates or [NO_INFO],
            ),
            mandatory_requirements_card=DisplayListCard(
                title="Exigences obligatoires",
                items=mandatory_requirements or [NO_INFO],
            ),
            required_documents_card=DisplayListCard(
                title="Documents requis",
                items=required_documents or [NO_INFO],
            ),
            technical_requirements_card=DisplayListCard(
                title="Exigences techniques",
                items=self._clean_items(tender.technical_requirements) or [NO_INFO],
            ),
            administrative_requirements_card=DisplayListCard(
                title="Exigences administratives",
                items=self._clean_items(tender.administrative_requirements) or [NO_INFO],
            ),
            evaluation_criteria_card=DisplayListCard(
                title="Critères d’évaluation",
                items=self._clean_items(tender.evaluation_criteria) or [NO_INFO],
            ),
            deliverables_card=DisplayListCard(
                title="Livrables attendus",
                items=self._clean_items(tender.deliverables) or [NO_INFO],
            ),
            essential_card=DisplayListCard(
                title="Rapport d’analyse",
                items=essential_items or [NO_INFO],
            ),
            detailed_card=DisplaySectionsCard(
                title="Analyse détaillée",
                sections=self._non_empty_sections(detailed_sections),
            ),
            risks_card=DisplayListCard(
                title="Risques",
                items=risks or [NO_INFO],
            ),
            missing_card=DisplayListCard(
                title="Éléments manquants",
                items=missing or ["Aucun élément manquant identifié."],
            ),
            missing_information_card=DisplayListCard(
                title="Informations manquantes",
                items=missing or ["Aucun élément détecté."],
            ),
            recommendation_card=DisplayTextCard(
                title="Points à chiffrer par un humain",
                preview=self._preview(recommendation_full),
                full_text=recommendation_full or NO_INFO,
                status=recommendation.decision,
                details=self._clean_items(
                    recommendation.strengths
                    + recommendation.weaknesses
                    + recommendation.risks
                    + recommendation.missing_information
                ),
            ),
            questions_card=DisplayListCard(
                title="Questions à poser",
                items=self._clean_items(tender.questions_to_ask) or [NO_INFO],
            ),
            detailed_analysis_card=DisplaySectionsCard(
                title="Analyse détaillée",
                sections=self._non_empty_sections(detailed_sections),
            ),
        )

    def _for_stopped_analysis(self, analysis: JulienAnalysis) -> DisplayBlocks:
        classification = analysis.classification
        gatekeeper = analysis.gatekeeper
        summary = analysis.project_summary
        non_relevant = analysis.analysis_status == AnalysisStatus.DOCUMENT_NON_PERTINENT
        detected_type = (
            classification.document_type.value if classification else summary.dossier_type
        )
        reason = (
            classification.reason
            if classification and classification.reason
            else gatekeeper.reason
            if gatekeeper
            else summary.executive_summary
        )
        short_summary = (
            classification.short_content_summary
            if classification and classification.short_content_summary
            else summary.short_summary
        )
        status_title = (
            "Document non pertinent"
            if non_relevant
            else "Document à valider avant analyse"
        )
        stop_message = gatekeeper.message if gatekeeper else EXPECTED_DOCUMENTS

        stopped_summary_full = self._paragraphs(
            short_summary or NO_INFO,
            reason or NO_INFO,
            stop_message,
            EXPECTED_DOCUMENTS,
        )
        missing_items = self._clean_items(
            classification.missing_signals if classification else []
        ) or ["Signaux d’appel d’offres insuffisants."]

        return DisplayBlocks(
            classification_card=self._classification_card(analysis),
            summary_card=DisplayTextCard(
                title="Résumé exécutif",
                preview=self._preview(stopped_summary_full),
                full_text=stopped_summary_full,
            ),
            executive_summary_card=DisplayTextCard(
                title="Résumé exécutif",
                preview=self._preview(stopped_summary_full),
                full_text=stopped_summary_full,
            ),
            identification_card=DisplayListCard(
                title="Identification de l’appel d’offres",
                items=[
                    f"Type de document détecté: {detected_type}",
                    f"Résumé du contenu: {short_summary or NO_INFO}",
                    f"Raison de la classification: {reason or NO_INFO}",
                    f"Suggestion de document attendu: {EXPECTED_DOCUMENTS}",
                ],
            ),
            mandate_object_card=DisplayTextCard(
                title="Objet du mandat",
                preview=NO_INFO,
                full_text=NO_INFO,
            ),
            important_dates_card=DisplayListCard(
                title="Dates importantes",
                items=[NO_INFO],
            ),
            mandatory_requirements_card=DisplayListCard(
                title="Exigences obligatoires",
                items=[NO_INFO],
            ),
            required_documents_card=DisplayListCard(
                title="Documents requis",
                items=[EXPECTED_DOCUMENTS],
            ),
            technical_requirements_card=DisplayListCard(
                title="Exigences techniques",
                items=[NO_INFO],
            ),
            administrative_requirements_card=DisplayListCard(
                title="Exigences administratives",
                items=[NO_INFO],
            ),
            evaluation_criteria_card=DisplayListCard(
                title="Critères d’évaluation",
                items=[NO_INFO],
            ),
            deliverables_card=DisplayListCard(
                title="Livrables attendus",
                items=[NO_INFO],
            ),
            essential_card=DisplayListCard(
                title=status_title,
                items=self._clean_items(
                    [
                        f"Type détecté: {detected_type}",
                        f"Résumé court: {short_summary or NO_INFO}",
                        f"Raison: {reason or NO_INFO}",
                        stop_message,
                        EXPECTED_DOCUMENTS,
                    ]
                ),
            ),
            detailed_card=DisplaySectionsCard(
                title="Lecture du document",
                sections=self._non_empty_sections(
                    [
                        DisplaySection(title="Résumé court", body=short_summary or NO_INFO),
                        DisplaySection(
                            title="Pourquoi l’analyse est arrêtée",
                            body=reason or stop_message,
                        ),
                        DisplaySection(
                            title="Document attendu",
                            body=EXPECTED_DOCUMENTS,
                        ),
                    ]
                ),
            ),
            risks_card=DisplayListCard(
                title="Risques",
                items=[
                    "Non trouvé dans les documents soumis."
                ],
            ),
            missing_card=DisplayListCard(
                title="Éléments manquants",
                items=self._clean_items(
                    classification.missing_signals if classification else []
                )
                or ["Signaux d’appel d’offres insuffisants."],
            ),
            missing_information_card=DisplayListCard(
                title="Informations manquantes",
                items=missing_items,
            ),
            recommendation_card=DisplayTextCard(
                title="Suggestion",
                preview=stop_message,
                full_text=self._paragraphs(stop_message, EXPECTED_DOCUMENTS),
                status=analysis.analysis_status.value,
                details=[EXPECTED_DOCUMENTS],
            ),
            questions_card=DisplayListCard(
                title="Questions à poser",
                items=[NO_INFO],
            ),
            detailed_analysis_card=DisplaySectionsCard(
                title="Analyse détaillée",
                sections=self._non_empty_sections(
                    [
                        DisplaySection(title="Résumé du contenu", body=short_summary or NO_INFO),
                        DisplaySection(title="Raison de la classification", body=reason or NO_INFO),
                        DisplaySection(title="Suggestion de document attendu", body=EXPECTED_DOCUMENTS),
                    ]
                ),
            ),
        )

    def _classification_card(self, analysis: JulienAnalysis) -> DisplayClassificationCard:
        classification = analysis.classification
        if not classification:
            return DisplayClassificationCard(
                summary="Aucune classification disponible.",
                status=analysis.analysis_status.value,
            )

        related = "oui" if classification.is_tender_related else "non"
        details = [
            f"Type détecté: {classification.document_type.value}",
            f"Pertinent pour analyse d’appel d’offres: {related}",
            f"Confiance: {classification.confidence:.0%}",
            f"Raison: {classification.reason or NO_INFO}",
        ]
        if classification.detected_signals:
            details.append(
                "Signaux détectés: " + ", ".join(classification.detected_signals)
            )
        if classification.missing_signals:
            details.append(
                "Signaux manquants: " + ", ".join(classification.missing_signals)
            )

        summary = (
            classification.short_content_summary
            or classification.reason
            or "Classification générée."
        )
        return DisplayClassificationCard(
            title="Classification du document",
            summary=summary,
            status=classification.document_type.value,
            details=self._clean_items(details),
        )

    def _analysis_risks(self, analysis: JulienAnalysis) -> list[str]:
        return self._clean_items(
            f"{risk.title}: {risk.description}" for risk in analysis.risks
        )

    def _analysis_missing(self, analysis: JulienAnalysis) -> list[str]:
        return self._clean_items(
            f"{item.item}: {item.reason}" for item in analysis.missing_information
        )

    def _analysis_dates(self, analysis: JulienAnalysis) -> list[str]:
        dates = []
        for deadline in analysis.deadlines:
            value = " ".join(
                part for part in [deadline.date, deadline.time] if part and part.strip()
            )
            dates.append(f"{deadline.label}: {value or NO_INFO}")
        return dates

    def _paragraphs(self, *items: str | None) -> str:
        return "\n\n".join(self._clean_items(items))

    @staticmethod
    def _preview(text: str, limit: int = 260) -> str:
        clean = " ".join(text.split())
        if not clean:
            return NO_INFO
        if len(clean) <= limit:
            return clean
        return f"{clean[: limit - 1].rstrip()}…"

    @staticmethod
    def _prefix_items(prefix: str, items: list[str]) -> list[str]:
        return [f"{prefix}: {item}" for item in items if item and item.strip()]

    @staticmethod
    def _clean_items(items) -> list[str]:
        cleaned: list[str] = []
        for item in items:
            if item is None:
                continue
            text = str(item).strip()
            if text:
                cleaned.append(text)
        return cleaned

    @staticmethod
    def _non_empty_sections(sections: list[DisplaySection]) -> list[DisplaySection]:
        kept = [
            section
            for section in sections
            if (section.body and section.body.strip()) or section.items
        ]
        return kept or [DisplaySection(title="Statut", body=NO_INFO)]

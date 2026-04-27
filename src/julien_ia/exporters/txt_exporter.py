"""Professional plain-text exports."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from julien_ia.core.exceptions import ExportError
from julien_ia.models.analysis import (
    AnalysisStatus,
    DisplayBlocks,
    DisplayListCard,
    DisplaySectionsCard,
    DisplayTextCard,
    JulienAnalysis,
)


@dataclass(frozen=True)
class ExportSection:
    title: str
    paragraphs: tuple[str, ...] = ()
    items: tuple[str, ...] = ()


class TxtExporter:
    def export(self, analysis: JulienAnalysis, output_path: Path) -> Path:
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(self.render(analysis), encoding="utf-8")
            return output_path
        except OSError as exc:
            raise ExportError(f"Unable to write TXT export: {output_path}") from exc

    def render(self, analysis: JulienAnalysis) -> str:
        if analysis.display_blocks:
            return self._render_display_blocks(analysis)
        if analysis.analysis_status != AnalysisStatus.ANALYSIS_GENERATED:
            return self._render_gatekeeper(analysis)
        if analysis.generated_outputs:
            return self._render_generated_outputs(analysis)

        return self._render_legacy(analysis)

    def _render_display_blocks(self, analysis: JulienAnalysis) -> str:
        blocks = analysis.display_blocks
        assert blocks is not None
        title = (
            "JULIEN.IA - LIVRABLES D'APPEL D'OFFRES"
            if analysis.analysis_status == AnalysisStatus.ANALYSIS_GENERATED
            else "JULIEN.IA - VERIFICATION DU TYPE DE DOCUMENT"
        )
        lines = [title, "=" * len(title), ""]
        for section in display_block_sections(blocks):
            lines.extend(self._render_section(section))
        return "\n".join(lines).strip() + "\n"

    def _render_section(self, section: ExportSection) -> list[str]:
        lines = [section.title, "-" * len(section.title)]
        for paragraph in section.paragraphs:
            lines.extend([paragraph, ""])
        if section.items:
            lines.extend(self._bullets(list(section.items)))
            lines.append("")
        return lines

    def _render_gatekeeper(self, analysis: JulienAnalysis) -> str:
        classification = analysis.classification
        gatekeeper = analysis.gatekeeper
        lines = [
            "JULIEN.IA - VERIFICATION DU TYPE DE DOCUMENT",
            "=" * 45,
            "",
            "Aucune analyse d'appel d'offres ne sera générée.",
            "",
            f"Statut: {analysis.analysis_status.value}",
        ]
        if gatekeeper:
            lines.extend(
                [
                    f"Message: {gatekeeper.message}",
                    f"Raison: {gatekeeper.reason}",
                ]
            )
        if classification:
            lines.extend(
                [
                    "",
                    "CLASSIFICATION",
                    "-" * 14,
                    f"Type détecté: {classification.document_type.value}",
                    f"Pertinent pour appel d'offres: {classification.is_tender_related}",
                    f"Confiance: {classification.confidence:.2f}",
                    f"Raison: {classification.reason}",
                    "",
                    "Signaux détectés",
                    *self._bullets(classification.detected_signals),
                    "",
                    "Signaux manquants",
                    *self._bullets(classification.missing_signals),
                ]
            )
        return "\n".join(lines).strip() + "\n"

    def _render_generated_outputs(self, analysis: JulienAnalysis) -> str:
        outputs = analysis.generated_outputs
        assert outputs is not None
        essential = outputs.essential_report
        detailed = outputs.detailed_report
        lines = [
            "JULIEN.IA - RAPPORT D'ANALYSE D'APPEL D'OFFRES",
            "=" * 49,
            "",
            "RAPPORT ESSENTIEL",
            "-" * 17,
            f"Titre: {essential.title or 'Non trouvé dans les documents soumis.'}",
            f"Résumé du besoin: {essential.need_summary}",
            f"Ce qui est demandé: {essential.requested_work}",
            "",
            "Dates importantes",
            *self._bullets(essential.important_dates),
            "",
            "Exigences obligatoires",
            *self._bullets(essential.mandatory_requirements),
            "",
            "Documents à fournir",
            *self._bullets(essential.required_documents),
            "",
            "Risques majeurs",
            *self._bullets(essential.major_risks),
            "",
            "Points à confirmer",
            *self._bullets(essential.points_to_confirm),
            "",
            "Recommandation",
            essential.simple_recommendation,
            f"Décision proposée: {essential.proposed_decision}",
            "",
            "RAPPORT DÉTAILLÉ",
            "-" * 16,
            "Résumé exécutif",
            detailed.executive_summary,
            "",
            "Analyse complète",
            detailed.full_analysis,
            "",
            "Spécifications techniques",
            *self._bullets(detailed.technical_specifications),
            "",
            "Exigences administratives",
            *self._bullets(detailed.administrative_requirements),
            "",
            "Exigences contractuelles",
            *self._bullets(detailed.contractual_requirements),
            "",
            "Exigences de conformité",
            *self._bullets(detailed.compliance_requirements),
            "",
            "Livrables attendus",
            *self._bullets(detailed.expected_deliverables),
            "",
            "Échéancier",
            *self._bullets(detailed.schedule),
            "",
            "Risques",
            *self._bullets(detailed.risks),
            "",
            "Informations manquantes",
            *self._bullets(detailed.missing_information),
            "",
            "Hypothèses",
            *self._bullets(detailed.assumptions),
            "",
            "Analyse de faisabilité",
            detailed.feasibility_analysis,
            "",
            "Recommandations",
            *self._bullets(detailed.recommendations),
            "",
            "Grille de conformité",
            *self._bullets(
                [
                    f"{row.requirement} | {row.response} | {self._status(row.compliant)}"
                    for row in detailed.compliance_grid
                ]
            ),
        ]
        return "\n".join(lines).strip() + "\n"

    def _render_legacy(self, analysis: JulienAnalysis) -> str:
        lines: list[str] = []
        summary = analysis.project_summary
        lines.extend(
            [
                "JULIEN.IA - RAPPORT D'ANALYSE",
                "=" * 34,
                "",
                f"Titre: {summary.title or 'Non trouvé dans les documents soumis.'}",
                f"Donneur d'ouvrage: {summary.contracting_authority or 'Non trouvé dans les documents soumis.'}",
                f"Type de dossier: {summary.dossier_type}",
                f"Lieu: {summary.location or 'Non trouvé dans les documents soumis.'}",
                "",
                "RÉSUMÉ EXÉCUTIF",
                "-" * 16,
                summary.executive_summary,
                "",
                "POINTS CRITIQUES",
                "-" * 16,
            ]
        )
        lines.extend(self._bullets(summary.critical_points))
        lines.extend(["", "EXIGENCES OBLIGATOIRES", "-" * 24])
        lines.extend(self._bullets([req.description for req in analysis.mandatory_requirements]))
        lines.extend(["", "DATES LIMITES", "-" * 13])
        if analysis.deadlines:
            lines.extend(
                self._bullets(
                    [
                        f"{d.label}: {d.date or 'Non trouvé dans les documents soumis.'} {d.time or ''}".strip()
                        for d in analysis.deadlines
                    ]
                )
            )
        else:
            lines.append("- Non trouvé dans les documents soumis.")
        lines.extend(["", "RISQUES", "-" * 7])
        lines.extend(
            self._bullets([f"{risk.title}: {risk.description}" for risk in analysis.risks])
        )
        lines.extend(["", "INFORMATIONS MANQUANTES", "-" * 24])
        lines.extend(
            self._bullets(
                [
                    f"{item.item}: {item.reason}"
                    for item in analysis.missing_information
                ]
            )
        )
        rec = analysis.go_no_go_recommendation
        lines.extend(
            [
                "",
                "RECOMMANDATION",
                "-" * 14,
                f"Décision: {rec.decision}",
                f"Justification: {rec.justification}",
                f"Niveau de confiance: {rec.confidence}",
                "",
            ]
        )
        return "\n".join(lines).strip() + "\n"

    @staticmethod
    def _bullets(items: list[str]) -> list[str]:
        return [f"- {item}" for item in items] if items else ["- Non trouvé dans les documents soumis."]

    @staticmethod
    def _status(value: bool | None) -> str:
        if value is True:
            return "Conforme"
        if value is False:
            return "Non conforme"
        return "À valider"


def display_block_sections(blocks: DisplayBlocks) -> list[ExportSection]:
    """Flatten UI display cards into export sections without changing the UI contract."""
    sections: list[ExportSection] = []
    classification = blocks.classification_card
    sections.append(
        ExportSection(
            title=classification.title,
            paragraphs=tuple(
                item
                for item in (
                    classification.summary,
                    f"Statut: {classification.status}" if classification.status else "",
                )
                if item
            ),
            items=tuple(classification.details),
        )
    )
    sections.extend(
        [
            _text_card_section(blocks.summary_card),
            _text_card_section(blocks.executive_summary_card),
            _list_card_section(blocks.identification_card),
            _text_card_section(blocks.mandate_object_card),
            _list_card_section(blocks.important_dates_card),
            _list_card_section(blocks.mandatory_requirements_card),
            _list_card_section(blocks.technical_requirements_card),
            _list_card_section(blocks.administrative_requirements_card),
            _list_card_section(blocks.required_documents_card),
            _list_card_section(blocks.evaluation_criteria_card),
            _list_card_section(blocks.deliverables_card),
            _list_card_section(blocks.essential_card),
            _sections_card_section(blocks.detailed_card),
            _list_card_section(blocks.risks_card),
            _list_card_section(blocks.missing_information_card),
            _list_card_section(blocks.questions_card),
            _sections_card_section(blocks.detailed_analysis_card),
            _text_card_section(blocks.recommendation_card),
        ]
    )
    return sections


def _text_card_section(card: DisplayTextCard) -> ExportSection:
    paragraphs = [card.full_text or card.preview]
    if card.status:
        paragraphs.append(f"Statut: {card.status}")
    return ExportSection(
        title=card.title,
        paragraphs=tuple(item for item in paragraphs if item),
        items=tuple(card.details),
    )


def _list_card_section(card: DisplayListCard) -> ExportSection:
    return ExportSection(title=card.title, items=tuple(card.items))


def _sections_card_section(card: DisplaySectionsCard) -> ExportSection:
    paragraphs: list[str] = []
    items: list[str] = []
    for section in card.sections:
        if section.body and section.body.strip():
            paragraphs.append(f"{section.title}\n{section.body}")
        if section.items:
            items.append(section.title)
            items.extend(section.items)
    return ExportSection(title=card.title, paragraphs=tuple(paragraphs), items=tuple(items))

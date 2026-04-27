"""Compose analysis-only Julien.IA deliverables."""

from __future__ import annotations

from julien_ia.models.analysis import (
    AnalysisStatus,
    DetailedReport,
    EssentialReport,
    GeneratedOutputs,
    JulienAnalysis,
)


class OutputCompositionService:
    """Turns the broad analysis schema into analysis reports."""

    def compose(self, analysis: JulienAnalysis) -> GeneratedOutputs:
        if analysis.analysis_status != AnalysisStatus.ANALYSIS_GENERATED:
            raise ValueError("Aucun rapport d’analyse ne doit être généré pour ce document.")
        outputs = GeneratedOutputs(
            essential_report=self._essential_report(analysis),
            detailed_report=self._detailed_report(analysis),
        )
        analysis.generated_outputs = outputs
        return outputs

    def _essential_report(self, analysis: JulienAnalysis) -> EssentialReport:
        summary = analysis.project_summary
        recommendation = analysis.go_no_go_recommendation
        return EssentialReport(
            title=summary.title,
            need_summary=self._text(summary.short_summary, summary.executive_summary),
            requested_work=self._text(summary.scope, summary.executive_summary),
            important_dates=self._dates(analysis),
            mandatory_requirements=self._requirements(analysis.mandatory_requirements),
            required_documents=self._requirements(analysis.deliverables),
            major_risks=self._risks(analysis, limit=6),
            points_to_confirm=self._missing(analysis, limit=6),
            simple_recommendation=recommendation.justification,
            proposed_decision=recommendation.decision,
        )

    def _detailed_report(self, analysis: JulienAnalysis) -> DetailedReport:
        summary = analysis.project_summary
        recommendation = analysis.go_no_go_recommendation
        compliance_requirements = [
            row.requirement for row in analysis.compliance_matrix if row.requirement.strip()
        ]
        return DetailedReport(
            executive_summary=summary.executive_summary,
            full_analysis=self._text(summary.detailed_summary, summary.executive_summary),
            technical_specifications=self._requirements(analysis.key_requirements),
            administrative_requirements=self._requirements(analysis.mandatory_requirements),
            contractual_requirements=self._contractual_requirements(analysis),
            compliance_requirements=compliance_requirements or self._requirements(analysis.mandatory_requirements),
            expected_deliverables=self._requirements(analysis.deliverables),
            schedule=self._dates(analysis),
            risks=self._risks(analysis),
            missing_information=self._missing(analysis),
            assumptions=self._missing(analysis) or ["Non trouvé dans les documents soumis."],
            feasibility_analysis=(
                f"{recommendation.decision}: {recommendation.justification} "
                f"Confiance: {analysis.confidence_score.level}."
            ),
            recommendations=self._recommendations(analysis),
            compliance_grid=analysis.compliance_matrix,
        )

    @staticmethod
    def _text(*values: str | None) -> str:
        for value in values:
            if value and value.strip():
                return value.strip()
        return "Non trouvé dans les documents soumis."

    @staticmethod
    def _requirements(requirements) -> list[str]:
        return [item.description for item in requirements if item.description.strip()]

    @staticmethod
    def _dates(analysis: JulienAnalysis) -> list[str]:
        dates = []
        for deadline in analysis.deadlines:
            value = " ".join(
                part for part in [deadline.date, deadline.time] if part and part.strip()
            )
            dates.append(f"{deadline.label}: {value or 'date absente'}")
        return dates or ["Non trouvé dans les documents soumis."]

    @staticmethod
    def _risks(analysis: JulienAnalysis, limit: int | None = None) -> list[str]:
        risks = [
            f"{risk.title}: {risk.description}"
            for risk in analysis.risks
            if risk.title.strip() or risk.description.strip()
        ]
        return risks[:limit] if limit else risks

    @staticmethod
    def _missing(analysis: JulienAnalysis, limit: int | None = None) -> list[str]:
        missing = [
            f"{item.item}: {item.reason}"
            for item in analysis.missing_information
            if item.item.strip() or item.reason.strip()
        ]
        return missing[:limit] if limit else missing

    @staticmethod
    def _split_lines(value: str | None) -> list[str]:
        if not value or not value.strip():
            return ["Non trouvé dans les documents soumis."]
        return [line.strip(" -\t") for line in value.splitlines() if line.strip()]

    def _contractual_requirements(self, analysis: JulienAnalysis) -> list[str]:
        keywords = ("contrat", "contract", "penalite", "assurance", "condition")
        matches = [
            item.description
            for item in analysis.key_requirements + analysis.mandatory_requirements
            if any(keyword in item.description.lower() for keyword in keywords)
        ]
        return matches or ["Non trouvé dans les documents soumis."]

    def _recommendations(self, analysis: JulienAnalysis) -> list[str]:
        recommendation = analysis.go_no_go_recommendation
        items = [recommendation.justification]
        items.extend(recommendation.strengths)
        items.extend(f"Risque: {risk}" for risk in recommendation.risks)
        items.extend(f"À confirmer: {item}" for item in recommendation.missing_information)
        return [item for item in items if item.strip()]

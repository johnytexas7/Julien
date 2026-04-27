"""Compliance matrix enrichment."""

from __future__ import annotations

from julien_ia.models.analysis import ComplianceMatrixRow, JulienAnalysis


class ComplianceService:
    def enrich(self, analysis: JulienAnalysis) -> JulienAnalysis:
        existing = {row.requirement.strip().lower() for row in analysis.compliance_matrix}
        rows = list(analysis.compliance_matrix)
        for requirement in analysis.mandatory_requirements + analysis.deliverables:
            key = requirement.description.strip().lower()
            if key and key not in existing:
                rows.append(
                    ComplianceMatrixRow(
                        requirement=requirement.description,
                        response="À confirmer et documenter avant le dépôt.",
                        compliant=None,
                        evidence=requirement.source_document,
                    )
                )
                existing.add(key)
        analysis.compliance_matrix = rows
        return analysis

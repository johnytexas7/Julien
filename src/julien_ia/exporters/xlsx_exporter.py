"""XLSX exports."""

from __future__ import annotations

from pathlib import Path

from julien_ia.core.exceptions import ExportError
from julien_ia.models.analysis import JulienAnalysis


class XlsxExporter:
    def export(self, analysis: JulienAnalysis, output_path: Path) -> Path:
        try:
            from openpyxl import Workbook
        except ImportError as exc:  # pragma: no cover - dependency declared
            raise ExportError("openpyxl is required for XLSX export.") from exc

        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            wb = Workbook()
            ws = wb.active
            ws.title = "Compliance"
            ws.append(["Requirement", "Response", "Compliant", "Evidence", "Owner"])
            for row in analysis.compliance_matrix:
                ws.append(
                    [
                        row.requirement,
                        row.response,
                        "" if row.compliant is None else row.compliant,
                        row.evidence or "",
                        row.owner or "",
                    ]
                )

            risks = wb.create_sheet("Risks")
            risks.append(["Title", "Severity", "Description", "Mitigation"])
            for risk in analysis.risks:
                risks.append(
                    [
                        risk.title,
                        risk.severity,
                        risk.description,
                        risk.mitigation or "",
                    ]
                )

            missing = wb.create_sheet("Missing")
            missing.append(["Item", "Reason", "Impact", "Recommended action"])
            for item in analysis.missing_information:
                missing.append(
                    [
                        item.item,
                        item.reason,
                        item.impact or "",
                        item.recommended_action or "",
                    ]
                )
            wb.save(output_path)
            return output_path
        except OSError as exc:
            raise ExportError(f"Unable to write XLSX export: {output_path}") from exc

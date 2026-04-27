"""CSV exports for tabular analysis outputs."""

from __future__ import annotations

import csv
from pathlib import Path

from julien_ia.core.exceptions import ExportError
from julien_ia.models.analysis import JulienAnalysis


class CsvExporter:
    def export_compliance_matrix(self, analysis: JulienAnalysis, output_path: Path) -> Path:
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with output_path.open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(["requirement", "response", "compliant", "evidence", "owner"])
                for row in analysis.compliance_matrix:
                    writer.writerow(
                        [
                            row.requirement,
                            row.response,
                            "" if row.compliant is None else row.compliant,
                            row.evidence or "",
                            row.owner or "",
                        ]
                    )
            return output_path
        except OSError as exc:
            raise ExportError(f"Unable to write CSV export: {output_path}") from exc

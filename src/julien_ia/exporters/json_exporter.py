"""JSON exports."""

from __future__ import annotations

import json
from pathlib import Path

from julien_ia.core.exceptions import ExportError
from julien_ia.models.analysis import JulienAnalysis


class JsonExporter:
    def export(self, analysis: JulienAnalysis, output_path: Path) -> Path:
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(
                json.dumps(
                    analysis.model_dump(mode="json", exclude_none=True),
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            return output_path
        except OSError as exc:
            raise ExportError(f"Unable to write JSON export: {output_path}") from exc

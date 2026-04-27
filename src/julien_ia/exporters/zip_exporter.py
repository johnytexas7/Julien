"""ZIP export bundling."""

from __future__ import annotations

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from julien_ia.core.exceptions import ExportError


class ZipExporter:
    def export(self, files: list[Path], output_path: Path) -> Path:
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with ZipFile(output_path, "w", compression=ZIP_DEFLATED) as archive:
                for file in files:
                    archive.write(file, arcname=file.name)
            return output_path
        except OSError as exc:
            raise ExportError(f"Unable to write ZIP export: {output_path}") from exc

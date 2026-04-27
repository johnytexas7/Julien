"""Export metadata models."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field


class ExportManifest(BaseModel):
    output_dir: Path
    files: list[Path] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

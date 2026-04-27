"""Session workspace management."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from uuid import uuid4


class JulienSession:
    """A short-lived workspace for one independent analysis."""

    def __init__(self, base_dir: Path | None = None, keep_files: bool = False) -> None:
        self.session_id = uuid4().hex
        self.keep_files = keep_files
        if base_dir:
            self.path = base_dir / self.session_id
            self.path.mkdir(parents=True, exist_ok=True)
            self._temporary = False
        else:
            self.path = Path(tempfile.mkdtemp(prefix=f"julien-ia-{self.session_id}-"))
            self._temporary = True

    @property
    def input_dir(self) -> Path:
        path = self.path / "inputs"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def output_dir(self) -> Path:
        path = self.path / "outputs"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def cleanup(self) -> None:
        if self.keep_files:
            return
        if self.path.exists() and self._temporary:
            shutil.rmtree(self.path, ignore_errors=True)

    def __enter__(self) -> "JulienSession":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:  # type: ignore[no-untyped-def]
        self.cleanup()

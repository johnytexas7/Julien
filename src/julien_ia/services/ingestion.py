"""Document ingestion and ZIP handling."""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

from julien_ia.core.config import JulienSettings
from julien_ia.core.exceptions import IngestionError, UnsupportedFileTypeError
from julien_ia.models.document import (
    SUPPORTED_EXTENSIONS,
    DocumentKind,
    IngestedDocument,
)


class DocumentIngestionService:
    def __init__(self, settings: JulienSettings) -> None:
        self.settings = settings

    def ingest(
        self,
        inputs: list[Path] | None,
        work_dir: Path,
        raw_text: str | None = None,
    ) -> tuple[list[IngestedDocument], list[str]]:
        warnings: list[str] = []
        documents: list[IngestedDocument] = []

        if raw_text:
            documents.append(
                IngestedDocument(
                    source_name="manual_input.txt",
                    kind=DocumentKind.RAW_TEXT,
                    raw_text=raw_text,
                    size_bytes=len(raw_text.encode("utf-8")),
                )
            )

        for path in inputs or []:
            if not path.exists():
                warnings.append(f"Input not found and skipped: {path}")
                continue
            if path.is_dir():
                for child in sorted(p for p in path.rglob("*") if p.is_file()):
                    documents.extend(self._ingest_path(child, work_dir, warnings))
            else:
                documents.extend(self._ingest_path(path, work_dir, warnings))

        if not documents:
            raise IngestionError("No supported document or raw text was provided.")
        return documents, warnings

    def _ingest_path(
        self, path: Path, work_dir: Path, warnings: list[str]
    ) -> list[IngestedDocument]:
        suffix = path.suffix.lower()
        if suffix == ".zip":
            return self._ingest_zip(path, work_dir, warnings)
        try:
            return [self._copy_supported_file(path, work_dir)]
        except UnsupportedFileTypeError as exc:
            warnings.append(str(exc))
            return []
        except IngestionError as exc:
            warnings.append(str(exc))
            return []

    def _copy_supported_file(self, path: Path, work_dir: Path) -> IngestedDocument:
        suffix = path.suffix.lower()
        kind = SUPPORTED_EXTENSIONS.get(suffix)
        if not kind:
            raise UnsupportedFileTypeError(f"Unsupported file type: {path.name}")

        size_bytes = path.stat().st_size
        max_bytes = self.settings.max_file_size_mb * 1024 * 1024
        if size_bytes > max_bytes:
            raise IngestionError(
                f"File exceeds limit of {self.settings.max_file_size_mb} MB: {path.name}"
            )

        target = self._unique_target(work_dir, path.name)
        shutil.copy2(path, target)
        return IngestedDocument(
            source_name=path.name,
            path=target,
            kind=kind,
            original_extension=suffix,
            size_bytes=size_bytes,
        )

    def _ingest_zip(
        self, path: Path, work_dir: Path, warnings: list[str]
    ) -> list[IngestedDocument]:
        extracted: list[IngestedDocument] = []
        zip_dir = work_dir / f"{path.stem}_unzipped"
        zip_dir.mkdir(parents=True, exist_ok=True)

        try:
            with zipfile.ZipFile(path) as archive:
                members = [m for m in archive.infolist() if not m.is_dir()]
                if len(members) > self.settings.max_zip_members:
                    raise IngestionError(
                        f"ZIP contains too many files: {len(members)}"
                    )
                max_bytes = self.settings.max_file_size_mb * 1024 * 1024
                total_uncompressed = sum(member.file_size for member in members)
                if total_uncompressed > max_bytes:
                    raise IngestionError(
                        f"ZIP uncompressed content exceeds limit of {self.settings.max_file_size_mb} MB: {path.name}"
                    )
                for member in members:
                    member_name = member.filename.replace("\\", "/")
                    if self._is_unsafe_zip_member(member_name):
                        warnings.append(f"Skipped unsafe ZIP member: {member.filename}")
                        continue
                    suffix = Path(member_name).suffix.lower()
                    kind = SUPPORTED_EXTENSIONS.get(suffix)
                    if not kind:
                        warnings.append(f"Skipped unsupported ZIP member: {member.filename}")
                        continue
                    if member.file_size > max_bytes:
                        warnings.append(
                            f"Skipped ZIP member exceeding {self.settings.max_file_size_mb} MB: {member.filename}"
                        )
                        continue
                    target = self._unique_target(zip_dir, Path(member_name).name)
                    with archive.open(member) as src, target.open("wb") as dst:
                        shutil.copyfileobj(src, dst)
                    extracted.append(
                        IngestedDocument(
                            source_name=Path(member_name).name,
                            path=target,
                            kind=kind,
                            original_extension=suffix,
                            size_bytes=member.file_size,
                            source_container=path.name,
                        )
                    )
        except zipfile.BadZipFile as exc:
            raise IngestionError(f"Corrupted ZIP file: {path.name}") from exc

        if not extracted:
            warnings.append(f"No supported document found in ZIP: {path.name}")
        return extracted

    @staticmethod
    def _is_unsafe_zip_member(member_name: str) -> bool:
        path = Path(member_name)
        return path.is_absolute() or ".." in path.parts

    @staticmethod
    def _unique_target(directory: Path, file_name: str) -> Path:
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / file_name
        if not target.exists():
            return target
        stem = target.stem
        suffix = target.suffix
        index = 1
        while True:
            candidate = directory / f"{stem}-{index}{suffix}"
            if not candidate.exists():
                return candidate
            index += 1

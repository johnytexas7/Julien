"""Small local storage layer for the Julien.IA browser app."""

from __future__ import annotations

import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, Field

from julien_ia.core.config import JulienSettings
from julien_ia.models.document import SUPPORTED_EXTENSIONS


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", value.strip()).strip("-").lower()
    return slug[:64] or "dossier"


class StoredDocument(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex)
    file_name: str
    size_bytes: int
    kind: str
    status: str = "ready"
    uploaded_at: str = Field(default_factory=utc_now)


class CaseProgress(BaseModel):
    stage: str = "draft"
    percent: int = 0
    documents_total: int = 0
    documents_read: int = 0
    current_step: str | None = None
    message: str | None = None
    log: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class CaseManifest(BaseModel):
    id: str
    name: str
    analysis_type: str = "appel_d_offres"
    status: str = "draft"
    created_at: str = Field(default_factory=utc_now)
    updated_at: str = Field(default_factory=utc_now)
    documents: list[StoredDocument] = Field(default_factory=list)
    has_raw_text: bool = False
    output_dir: str | None = None
    result: dict | None = None
    progress: CaseProgress = Field(default_factory=CaseProgress)


class LocalSettingsStore:
    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir
        self.path = base_dir / "settings.json"

    def load_raw(self) -> dict:
        if not self.path.exists():
            return {}
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}

    def load_settings(self) -> JulienSettings:
        base = JulienSettings.from_env()
        raw = self.load_raw()
        for field in ("provider", "model", "temperature", "max_tokens", "web_search_enabled"):
            if raw.get(field) not in (None, ""):
                setattr(base, field, raw[field])
        if raw.get("api_key"):
            base.api_key = raw["api_key"]
        return base

    def public(self) -> dict:
        settings = self.load_settings()
        return {
            "provider": settings.provider,
            "model": settings.model,
            "temperature": settings.temperature,
            "max_tokens": settings.max_tokens,
            "web_search_enabled": settings.web_search_enabled,
            "api_key_configured": bool(settings.api_key),
            "providers": ["mock", "openai"],
        }

    def save(self, payload: dict) -> dict:
        current = self.load_raw()
        for field in ("provider", "model", "temperature", "max_tokens", "web_search_enabled"):
            if field in payload:
                current[field] = payload[field]
        if payload.get("api_key") and payload.get("persist_api_key"):
            current["api_key"] = payload["api_key"]
        elif "api_key" in payload and not payload.get("persist_api_key"):
            current.pop("api_key", None)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(current, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return self.public()


class LocalCaseStore:
    def __init__(self, base_dir: Path | None = None) -> None:
        env_dir = os.getenv("JULIEN_IA_LOCAL_APP_DIR")
        self.base_dir = base_dir or Path(env_dir or "outputs/local_app")
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.settings = LocalSettingsStore(self.base_dir)

    def case_dir(self, case_id: str) -> Path:
        return self.base_dir / case_id

    def manifest_path(self, case_id: str) -> Path:
        return self.case_dir(case_id) / "manifest.json"

    def uploads_dir(self, case_id: str) -> Path:
        path = self.case_dir(case_id) / "uploads"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def exports_dir(self, case_id: str) -> Path:
        path = self.case_dir(case_id) / "exports"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def create_case(self, name: str, analysis_type: str = "appel_d_offres") -> CaseManifest:
        case_id = f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{slugify(name)}-{uuid4().hex[:6]}"
        manifest = CaseManifest(id=case_id, name=name.strip() or "Nouveau dossier", analysis_type=analysis_type)
        self.case_dir(case_id).mkdir(parents=True, exist_ok=True)
        self.save_manifest(manifest)
        return manifest

    def list_cases(self) -> list[CaseManifest]:
        cases = []
        for path in sorted(self.base_dir.glob("*/manifest.json"), key=lambda item: item.stat().st_mtime, reverse=True):
            try:
                cases.append(CaseManifest.model_validate_json(path.read_text(encoding="utf-8")))
            except ValueError:
                continue
        return cases

    def get_manifest(self, case_id: str) -> CaseManifest:
        path = self.manifest_path(case_id)
        if not path.exists():
            raise FileNotFoundError(case_id)
        return CaseManifest.model_validate_json(path.read_text(encoding="utf-8"))

    def save_manifest(self, manifest: CaseManifest) -> CaseManifest:
        manifest.updated_at = utc_now()
        path = self.manifest_path(manifest.id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            manifest.model_dump_json(indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return manifest

    def add_document(self, case_id: str, source_path: Path, original_name: str) -> CaseManifest:
        manifest = self.get_manifest(case_id)
        target = self._unique_upload_path(case_id, original_name)
        shutil.copy2(source_path, target)
        suffix = target.suffix.lower()
        manifest.documents.append(
            StoredDocument(
                file_name=target.name,
                size_bytes=target.stat().st_size,
                kind=SUPPORTED_EXTENSIONS.get(suffix, "unknown").value if suffix in SUPPORTED_EXTENSIONS else "unknown",
            )
        )
        manifest.status = "draft"
        return self.save_manifest(manifest)

    def set_raw_text(self, case_id: str, raw_text: str) -> CaseManifest:
        manifest = self.get_manifest(case_id)
        (self.case_dir(case_id) / "raw_text.txt").write_text(raw_text, encoding="utf-8")
        manifest.has_raw_text = bool(raw_text.strip())
        manifest.status = "draft"
        return self.save_manifest(manifest)

    def raw_text(self, case_id: str) -> str | None:
        path = self.case_dir(case_id) / "raw_text.txt"
        return path.read_text(encoding="utf-8") if path.exists() else None

    def input_paths(self, case_id: str) -> list[Path]:
        return [path for path in self.uploads_dir(case_id).iterdir() if path.is_file()]

    def update_progress(
        self,
        case_id: str,
        stage: str,
        percent: int,
        message: str | None = None,
        documents_read: int | None = None,
        documents_total: int | None = None,
    ) -> CaseManifest:
        manifest = self.get_manifest(case_id)
        manifest.progress.stage = stage
        manifest.progress.current_step = stage.replace("_", " ")
        manifest.progress.percent = max(0, min(100, percent))
        manifest.progress.message = message
        if documents_read is not None:
            manifest.progress.documents_read = max(0, documents_read)
        if documents_total is not None:
            manifest.progress.documents_total = max(0, documents_total)
        if message:
            manifest.progress.log.append(message)
            manifest.progress.log = manifest.progress.log[-200:]
        return self.save_manifest(manifest)

    def set_status(self, case_id: str, status: str, message: str | None = None) -> CaseManifest:
        manifest = self.get_manifest(case_id)
        manifest.status = status
        manifest.progress.stage = status
        if message:
            manifest.progress.message = message
            manifest.progress.log.append(message)
        return self.save_manifest(manifest)

    def set_result(self, case_id: str, result: dict, warnings: list[str], errors: list[str]) -> CaseManifest:
        manifest = self.get_manifest(case_id)
        manifest.status = "completed" if not errors else "completed_with_errors"
        manifest.output_dir = str(self.exports_dir(case_id))
        manifest.result = result
        manifest.progress.percent = 100
        manifest.progress.stage = result.get("analysis_status", "termine")
        if result.get("gatekeeper", {}).get("message"):
            manifest.progress.message = result["gatekeeper"]["message"]
        manifest.progress.warnings = warnings
        manifest.progress.errors = errors
        return self.save_manifest(manifest)

    def add_error(self, case_id: str, error: str, status: str = "failed") -> CaseManifest:
        manifest = self.get_manifest(case_id)
        manifest.status = status
        manifest.progress.stage = status
        manifest.progress.message = error
        manifest.progress.errors.append(error)
        return self.save_manifest(manifest)

    def analysis_payload(self, case_id: str) -> dict | None:
        manifest = self.get_manifest(case_id)
        if manifest.result and manifest.result.get("analysis"):
            return manifest.result["analysis"]
        path = self.exports_dir(case_id) / "analyse_complete.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        return None

    def save_analysis_payload(self, case_id: str, analysis: dict) -> None:
        path = self.exports_dir(case_id) / "analyse_complete.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(analysis, ensure_ascii=False, indent=2), encoding="utf-8")
        manifest = self.get_manifest(case_id)
        if manifest.result:
            manifest.result["analysis"] = analysis
        self.save_manifest(manifest)

    def _unique_upload_path(self, case_id: str, original_name: str) -> Path:
        safe_name = Path(original_name).name or "document.txt"
        target = self.uploads_dir(case_id) / safe_name
        if not target.exists():
            return target
        stem = target.stem
        suffix = target.suffix
        index = 1
        while True:
            candidate = self.uploads_dir(case_id) / f"{stem}-{index}{suffix}"
            if not candidate.exists():
                return candidate
            index += 1

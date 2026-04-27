"""FastAPI app for the local Julien.IA browser interface."""

from __future__ import annotations

import logging
import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field

try:  # pragma: no cover - import itself is environment-dependent
    from fastapi import Body, FastAPI, File, Form, HTTPException, Request, UploadFile
    from fastapi.exceptions import RequestValidationError
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import FileResponse, JSONResponse
    from starlette.exceptions import HTTPException as StarletteHTTPException
except ImportError as exc:  # pragma: no cover
    raise RuntimeError(
        "FastAPI dependencies are required. Install with: uv sync --extra api"
    ) from exc

from julien_ia.ai.provider_factory import AIProviderFactory
from julien_ia.api.jobs import JobManager
from julien_ia.api.store import LocalCaseStore
from julien_ia.core.exceptions import JulienIAError
from julien_ia.models.analysis import DisplayBlocks, JulienAnalysis
from julien_ia.services.display_blocks import DisplayBlockService
from julien_ia.services.export_service import ExportService
from julien_ia.services.pipeline import JulienPipeline


logger = logging.getLogger("uvicorn.error")
logger.setLevel(logging.INFO)


class CaseCreateRequest(BaseModel):
    name: str = Field(min_length=1)
    analysis_type: str = "appel_d_offres"


class RawTextRequest(BaseModel):
    text: str


class SettingsUpdateRequest(BaseModel):
    provider: str = "mock"
    api_key: str | None = None
    model: str | None = None
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=6000, ge=1)
    web_search_enabled: bool = False
    persist_api_key: bool = False


class AnalysisStartRequest(BaseModel):
    force_tender_analysis: bool = False


def create_app(base_dir: Path | None = None) -> FastAPI:
    store = LocalCaseStore(base_dir)
    jobs = JobManager(store)
    app = FastAPI(title="Julien.IA Local API", version="0.1.0")
    app.state.store = store
    app.state.jobs = jobs

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins(),
        allow_origin_regex=_cors_origin_regex(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        logger.info("API request started: %s %s", request.method, request.url.path)
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("API request crashed: %s %s", request.method, request.url.path)
            raise
        logger.info(
            "API request completed: %s %s -> %s",
            request.method,
            request.url.path,
            response.status_code,
        )
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        message = exc.detail if isinstance(exc.detail, str) else "Erreur API."
        logger.warning(
            "API HTTP error: %s %s -> %s %s",
            request.method,
            request.url.path,
            exc.status_code,
            message,
        )
        return _error_response(exc.status_code, message)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        logger.warning(
            "API validation error: %s %s -> %s",
            request.method,
            request.url.path,
            exc.errors(),
        )
        return _error_response(
            422,
            "La requête envoyée au moteur Julien.IA est invalide.",
            details=exc.errors(),
        )

    @app.exception_handler(JulienIAError)
    async def domain_error_handler(request: Request, exc: JulienIAError) -> JSONResponse:
        logger.warning(
            "API domain error: %s %s -> %s",
            request.method,
            request.url.path,
            exc,
        )
        return _error_response(400, str(exc))

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "API unexpected error: %s %s",
            request.method,
            request.url.path,
        )
        return _error_response(
            500,
            "Le moteur Julien.IA a rencontre une erreur interne pendant le traitement.",
            errors=[str(exc)],
        )

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "service": "Julien.IA backend"}

    @app.post("/api/analyze")
    def analyze(
        files: list[UploadFile] | None = File(default=None),
        raw_text: str | None = Form(default=None),
        analysis_type: str = Form(default="appel_d_offres"),
        provider: str | None = Form(default=None),
        model: str | None = Form(default=None),
        web_search_enabled: bool | None = Form(default=None),
        force_tender_analysis: bool = Form(default=False),
    ) -> dict[str, Any]:
        uploaded_files = [upload for upload in files or [] if upload.filename]
        if not uploaded_files and not (raw_text and raw_text.strip()):
            raise HTTPException(
                status_code=400,
                detail="Ajoutez au moins un document ou un texte brut.",
            )

        run_id = f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-direct-{uuid4().hex[:6]}"
        run_dir = store.base_dir / "direct" / run_id
        upload_dir = run_dir / "uploads"
        output_dir = run_dir / "exports"
        upload_dir.mkdir(parents=True, exist_ok=True)
        output_dir.mkdir(parents=True, exist_ok=True)

        input_paths: list[Path] = []
        for upload in uploaded_files:
            target = upload_dir / Path(upload.filename or "document").name
            with target.open("wb") as handle:
                shutil.copyfileobj(upload.file, handle)
            input_paths.append(target)

        logger.info(
            "Direct analysis requested: files=%s raw_text=%s analysis_type=%s provider=%s model=%s web_search_enabled=%s",
            len(input_paths),
            bool(raw_text and raw_text.strip()),
            analysis_type,
            provider,
            model,
            web_search_enabled,
        )

        settings = store.settings.load_settings()
        overrides: dict[str, Any] = {}
        if provider:
            overrides["provider"] = provider
        if model:
            overrides["model"] = model
        if web_search_enabled is not None:
            overrides["web_search_enabled"] = web_search_enabled
        settings = settings.model_copy(update=overrides)

        result = JulienPipeline(settings).run(
            inputs=input_paths,
            raw_text=raw_text,
            output_dir=output_dir,
            force_tender_analysis=force_tender_analysis,
        )
        analysis = result.analysis.model_dump(mode="json")
        outputs = analysis.get("generated_outputs") or {}
        display_blocks = analysis.get("display_blocks") or {}
        generated = result.analysis_status.value == "analysis_generated"

        return {
            "success": True,
            "session_id": result.session_id,
            "documents_read": result.analyzed_files,
            "documents_total": result.detected_files,
            "analysis_status": result.analysis_status.value,
            "classification": analysis.get("classification"),
            "gatekeeper": result.gatekeeper.model_dump(mode="json")
            if result.gatekeeper
            else None,
            "tender_analysis": analysis.get("tender_analysis"),
            "essential_report": outputs.get("essential_report") if generated else None,
            "detailed_report": outputs.get("detailed_report") if generated else None,
            "display_blocks": display_blocks,
            "exports": {
                Path(path).name: str(path)
                for path in result.exported_files
            },
            "warnings": result.warnings,
            "errors": result.errors,
        }

    @app.get("/api/settings")
    def get_settings() -> dict[str, Any]:
        return store.settings.public()

    @app.put("/api/settings")
    def update_settings(payload: SettingsUpdateRequest) -> dict[str, Any]:
        return store.settings.save(payload.model_dump())

    @app.post("/api/settings/test")
    def test_settings(payload: SettingsUpdateRequest | None = None) -> dict[str, Any]:
        if payload:
            settings = store.settings.load_settings()
            for field, value in payload.model_dump().items():
                if field in {"provider", "api_key", "model", "temperature", "max_tokens", "web_search_enabled"} and value not in (None, ""):
                    setattr(settings, field, value)
        else:
            settings = store.settings.load_settings()
        try:
            AIProviderFactory.create(settings)
        except JulienIAError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {
            "ok": True,
            "provider": settings.provider,
            "message": "Configuration chargée. Le provider mock est entièrement local; les providers externes nécessitent leurs paquets et clés.",
        }

    @app.post("/api/cases")
    def create_case(payload: CaseCreateRequest) -> dict[str, Any]:
        return store.create_case(payload.name, payload.analysis_type).model_dump(mode="json")

    @app.get("/api/cases")
    def list_cases() -> dict[str, Any]:
        return {"cases": [item.model_dump(mode="json") for item in store.list_cases()]}

    @app.get("/api/cases/{case_id}")
    def get_case(case_id: str) -> dict[str, Any]:
        return _case_or_404(store, case_id).model_dump(mode="json")

    @app.post("/api/cases/{case_id}/documents")
    def upload_documents(case_id: str, files: list[UploadFile] = File(...)) -> dict[str, Any]:
        _case_or_404(store, case_id)
        with tempfile.TemporaryDirectory(prefix="julien-ia-upload-") as tmp:
            for upload in files:
                target = Path(tmp) / Path(upload.filename or "document").name
                with target.open("wb") as handle:
                    shutil.copyfileobj(upload.file, handle)
                store.add_document(case_id, target, upload.filename or target.name)
        return store.get_manifest(case_id).model_dump(mode="json")

    @app.post("/api/cases/{case_id}/text")
    def add_text(case_id: str, payload: RawTextRequest) -> dict[str, Any]:
        _case_or_404(store, case_id)
        return store.set_raw_text(case_id, payload.text).model_dump(mode="json")

    @app.post("/api/cases/{case_id}/analysis/start")
    def start_analysis(
        case_id: str,
        payload: AnalysisStartRequest | None = Body(default=None),
    ) -> dict[str, Any]:
        manifest = _case_or_404(store, case_id)
        if not manifest.documents and not manifest.has_raw_text:
            raise HTTPException(status_code=400, detail="Ajoutez au moins un document ou un texte brut.")
        return jobs.start(
            case_id,
            force_tender_analysis=bool(payload and payload.force_tender_analysis),
        )

    @app.get("/api/cases/{case_id}/analysis/status")
    def analysis_status(case_id: str) -> dict[str, Any]:
        return _case_or_404(store, case_id).model_dump(mode="json")

    @app.post("/api/cases/{case_id}/analysis/cancel")
    def cancel_analysis(case_id: str) -> dict[str, Any]:
        _case_or_404(store, case_id)
        return jobs.cancel(case_id)

    @app.get("/api/cases/{case_id}/results")
    def results(case_id: str) -> dict[str, Any]:
        analysis = _analysis_with_display_blocks(_analysis_or_404(store, case_id))
        outputs = analysis.get("generated_outputs") or {}
        generated = analysis.get("analysis_status") == "analysis_generated"
        return {
            "success": True,
            "analysis": analysis,
            "classification": analysis.get("classification"),
            "tender_analysis": analysis.get("tender_analysis"),
            "essential_report": outputs.get("essential_report") if generated else None,
            "detailed_report": outputs.get("detailed_report") if generated else None,
            "display_blocks": analysis.get("display_blocks") or {},
            "warnings": analysis.get("warnings", []),
            "errors": analysis.get("errors", []),
        }

    @app.get("/api/cases/{case_id}/compliance")
    def compliance(case_id: str) -> dict[str, Any]:
        analysis = _analysis_or_404(store, case_id)
        return {"rows": analysis.get("compliance_matrix", [])}

    @app.get("/api/cases/{case_id}/exports")
    def exports(case_id: str) -> dict[str, Any]:
        _case_or_404(store, case_id)
        files = []
        for path in sorted(store.exports_dir(case_id).glob("*")):
            if path.is_file():
                files.append(
                    {
                        "file_name": path.name,
                        "size_bytes": path.stat().st_size,
                        "format": path.suffix.lstrip(".").upper() or "FILE",
                        "available": True,
                    }
                )
        return {"files": files, "output_dir": str(store.exports_dir(case_id))}

    @app.get("/api/cases/{case_id}/exports/{file_name}")
    def download_export(case_id: str, file_name: str) -> FileResponse:
        _case_or_404(store, case_id)
        path = store.exports_dir(case_id) / Path(file_name).name
        if not path.exists() or not path.is_file():
            raise HTTPException(status_code=404, detail="Livrable introuvable.")
        return FileResponse(path, filename=path.name)

    return app


def _case_or_404(store: LocalCaseStore, case_id: str):
    try:
        return store.get_manifest(case_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Dossier introuvable.") from exc


def _analysis_or_404(store: LocalCaseStore, case_id: str) -> dict:
    _case_or_404(store, case_id)
    analysis = store.analysis_payload(case_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Aucun resultat disponible.")
    return analysis


def _analysis_with_display_blocks(analysis: dict[str, Any]) -> dict[str, Any]:
    """Return a display-safe analysis payload, including legacy stored results."""
    try:
        validated = JulienAnalysis.model_validate(analysis)
    except Exception:
        display_blocks = DisplayBlocks().model_dump(mode="json")
        existing = analysis.get("display_blocks")
        if isinstance(existing, dict):
            display_blocks.update(existing)
        display_blocks = DisplayBlocks.model_validate(display_blocks).model_dump(
            mode="json"
        )
        enriched = dict(analysis)
        enriched["display_blocks"] = display_blocks
        return enriched

    DisplayBlockService().compose(validated)
    return validated.model_dump(mode="json")


def _cors_origins() -> list[str]:
    configured = os.getenv("JULIEN_IA_CORS_ORIGINS")
    if configured:
        return [origin.strip() for origin in configured.split(",") if origin.strip()]
    return [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ]


def _cors_origin_regex() -> str | None:
    if os.getenv("JULIEN_IA_CORS_ORIGINS"):
        return None
    return r"^https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$"


def _error_response(
    status_code: int,
    message: str,
    details: list[Any] | None = None,
    errors: list[str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "success": False,
            "message": message,
            "details": details or [],
            "errors": errors or [],
        },
    )


app = create_app()


def run() -> None:
    try:
        import uvicorn
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("uvicorn is required. Install with: uv sync --extra api") from exc
    port = int(os.getenv("JULIEN_IA_BACKEND_PORT", "8000"))
    uvicorn.run("julien_ia.api.app:app", host="127.0.0.1", port=port, reload=False)

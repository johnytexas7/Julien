"""Background analysis jobs for the local API."""

from __future__ import annotations

import threading
from pathlib import Path

from julien_ia.core.exceptions import PipelineCancelledError
from julien_ia.services.pipeline import JulienPipeline
from julien_ia.api.store import LocalCaseStore


class ThreadCancellationToken:
    def __init__(self) -> None:
        self._event = threading.Event()

    def cancel(self) -> None:
        self._event.set()

    def is_cancelled(self) -> bool:
        return self._event.is_set()


class JobManager:
    def __init__(self, store: LocalCaseStore) -> None:
        self.store = store
        self._tokens: dict[str, ThreadCancellationToken] = {}
        self._threads: dict[str, threading.Thread] = {}
        self._lock = threading.Lock()

    def start(self, case_id: str, force_tender_analysis: bool = False) -> dict:
        with self._lock:
            thread = self._threads.get(case_id)
            if thread and thread.is_alive():
                return {"status": "already_running"}
            token = ThreadCancellationToken()
            self._tokens[case_id] = token
            thread = threading.Thread(
                target=self._run,
                args=(case_id, token, force_tender_analysis),
                daemon=True,
            )
            self._threads[case_id] = thread
            self.store.set_status(case_id, "running", "Analyse lancée.")
            thread.start()
            return {"status": "started"}

    def cancel(self, case_id: str) -> dict:
        token = self._tokens.get(case_id)
        if token:
            token.cancel()
            self.store.set_status(case_id, "canceling", "Annulation demandée.")
            return {"status": "canceling"}
        self.store.set_status(case_id, "canceled", "Aucune analyse active.")
        return {"status": "canceled"}

    def _run(
        self,
        case_id: str,
        token: ThreadCancellationToken,
        force_tender_analysis: bool,
    ) -> None:
        try:
            settings = self.store.settings.load_settings()
            output_dir = self.store.exports_dir(case_id)
            pipeline = JulienPipeline(settings)

            def progress(
                stage: str,
                percent: int,
                message: str | None,
                documents_read: int | None,
                documents_total: int | None,
            ) -> None:
                self.store.update_progress(
                    case_id,
                    stage,
                    percent,
                    message,
                    documents_read=documents_read,
                    documents_total=documents_total,
                )

            result = pipeline.run(
                inputs=[Path(path) for path in self.store.input_paths(case_id)],
                raw_text=self.store.raw_text(case_id),
                output_dir=output_dir,
                progress_callback=progress,
                cancellation_token=token,
                force_tender_analysis=force_tender_analysis,
            )
            self.store.set_result(
                case_id,
                result.model_dump(mode="json"),
                warnings=result.warnings,
                errors=result.errors,
            )
        except PipelineCancelledError as exc:
            self.store.add_error(case_id, str(exc), status="canceled")
        except Exception as exc:  # pragma: no cover - exercised through API integration
            self.store.add_error(case_id, str(exc), status="failed")
        finally:
            with self._lock:
                self._tokens.pop(case_id, None)

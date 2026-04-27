from __future__ import annotations

import zipfile

import pytest

from julien_ia.core.config import JulienSettings
from julien_ia.core.exceptions import IngestionError
from julien_ia.models.document import DocumentKind
from julien_ia.services.ingestion import DocumentIngestionService


def test_ingests_txt_file(tmp_path):
    source = tmp_path / "ao.txt"
    source.write_text("Appel d'offres", encoding="utf-8")
    service = DocumentIngestionService(JulienSettings())

    documents, warnings = service.ingest([source], tmp_path / "work")

    assert warnings == []
    assert len(documents) == 1
    assert documents[0].kind == DocumentKind.TXT
    assert documents[0].path is not None
    assert documents[0].path.read_text(encoding="utf-8") == "Appel d'offres"


def test_reports_unsupported_extension_without_crashing_when_other_docs_exist(tmp_path):
    source = tmp_path / "image.png"
    source.write_text("not supported", encoding="utf-8")
    valid = tmp_path / "ao.txt"
    valid.write_text("supported", encoding="utf-8")
    service = DocumentIngestionService(JulienSettings())

    documents, warnings = service.ingest([source, valid], tmp_path / "work")

    assert len(documents) == 1
    assert "Unsupported file type" in warnings[0]


def test_unsupported_only_returns_clear_ingestion_error(tmp_path):
    source = tmp_path / "image.png"
    source.write_text("not supported", encoding="utf-8")
    service = DocumentIngestionService(JulienSettings())

    with pytest.raises(IngestionError, match="No supported document"):
        service.ingest([source], tmp_path / "work")


def test_decompresses_zip_and_skips_unsupported_members(tmp_path):
    archive = tmp_path / "dossier.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("ao.txt", "contenu")
        zf.writestr("ignore.exe", "non")
        zf.writestr("../unsafe.txt", "non")

    service = DocumentIngestionService(JulienSettings())
    documents, warnings = service.ingest([archive], tmp_path / "work")

    assert [doc.source_name for doc in documents] == ["ao.txt"]
    assert any("unsupported" in warning for warning in warnings)
    assert any("unsafe" in warning for warning in warnings)


def test_corrupted_zip_has_clear_error(tmp_path):
    archive = tmp_path / "bad.zip"
    archive.write_text("not a zip", encoding="utf-8")
    service = DocumentIngestionService(JulienSettings())

    with pytest.raises(IngestionError, match="Corrupted ZIP"):
        service.ingest([archive], tmp_path / "work")

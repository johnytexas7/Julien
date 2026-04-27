from __future__ import annotations

import json
import time

import pytest


REQUIRED_DISPLAY_CARDS = {
    "classification_card",
    "executive_summary_card",
    "identification_card",
    "mandate_object_card",
    "important_dates_card",
    "mandatory_requirements_card",
    "technical_requirements_card",
    "administrative_requirements_card",
    "required_documents_card",
    "evaluation_criteria_card",
    "deliverables_card",
    "risks_card",
    "missing_information_card",
    "questions_card",
    "detailed_analysis_card",
}

REQUIRED_MAIN_CARD_FIELDS = {"title", "preview", "full_text", "items"}
NO_INFO = "Non trouvé dans les documents soumis."
NON_RELEVANT_MESSAGE = (
    "Le document soumis ne semble pas être un appel d’offres, un devis, un addenda, "
    "un contrat ou un document contractuel pertinent."
)


def _assert_main_display_cards_are_normalized(display_blocks: dict) -> None:
    assert REQUIRED_DISPLAY_CARDS.issubset(display_blocks)
    for name in REQUIRED_DISPLAY_CARDS:
        card = display_blocks[name]
        assert REQUIRED_MAIN_CARD_FIELDS.issubset(card), name
        assert card["title"], name
        assert card["preview"], name
        assert card["full_text"], name
        assert card["items"], name


def test_local_api_case_flow(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from julien_ia.api.app import create_app

    client = TestClient(create_app(tmp_path))

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["service"] == "Julien.IA backend"

    settings = client.get("/api/settings").json()
    assert settings["provider"] == "mock"
    assert settings["providers"] == ["mock", "openai"]
    assert settings["web_search_enabled"] is False
    assert "api_key" not in settings

    saved = client.put(
        "/api/settings",
        json={
            "provider": "mock",
            "model": "mock-heuristic",
            "temperature": 0.2,
            "max_tokens": 6000,
            "web_search_enabled": True,
            "persist_api_key": False,
        },
    )
    assert saved.status_code == 200
    assert saved.json()["web_search_enabled"] is True

    created = client.post("/api/cases", json={"name": "AO test"}).json()
    case_id = created["id"]
    client.post(
        f"/api/cases/{case_id}/text",
        json={
            "text": (
                "APPEL D'OFFRES - Services\n"
                "Donneur d'ouvrage: Ville Exemple\n"
                "Date limite de depot: 2026-06-15 14:00\n"
                "Exigences obligatoires:\n- Assurance\n"
            )
        },
    )
    start = client.post(f"/api/cases/{case_id}/analysis/start")
    assert start.status_code == 200

    status = {}
    for _ in range(50):
        status = client.get(f"/api/cases/{case_id}/analysis/status").json()
        if status["status"] in {"completed", "completed_with_errors", "failed"}:
            break
        time.sleep(0.05)

    assert status["status"] == "completed"
    results = client.get(f"/api/cases/{case_id}/results")
    assert results.status_code == 200
    assert results.json()["analysis"]["project_summary"]["title"] == "Services"
    assert results.json()["analysis"]["analysis_status"] == "analysis_generated"
    assert results.json()["analysis"]["generated_outputs"]["essential_report"]["proposed_decision"] == "Répondre sous condition"
    removed = client.patch(
        f"/api/cases/{case_id}/proposal",
        json={"fields": {"cover_letter": "Lettre revisee par humain."}},
    )
    assert removed.status_code == 404
    exports = client.get(f"/api/cases/{case_id}/exports").json()
    assert any(item["file_name"] == "analyse_complete.json" for item in exports["files"])
    assert any(item["file_name"] == "rapport_analyse.docx" for item in exports["files"])


def test_direct_analyze_endpoint_accepts_multipart_files(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from julien_ia.api.app import create_app

    client = TestClient(create_app(tmp_path))

    response = client.post(
        "/api/analyze",
        files={
            "files": (
                "appel-offres.txt",
                (
                    "APPEL D'OFFRES - Entretien\n"
                    "Donneur d'ouvrage: Ville Exemple\n"
                    "Date limite de depot: 2026-06-15 14:00\n"
                    "Exigence obligatoire: assurance responsabilite.\n"
                ).encode("utf-8"),
                "text/plain",
            )
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["documents_total"] == 1
    assert payload["documents_read"] == 1
    assert payload["essential_report"]
    assert payload["detailed_report"]
    assert "proposal" not in payload
    assert payload["tender_analysis"]
    assert payload["display_blocks"]["classification_card"]["status"] == "appel_offres"
    _assert_main_display_cards_are_normalized(payload["display_blocks"])
    assert "analyse_complete.json" in payload["exports"]


def test_results_endpoint_backfills_legacy_incomplete_display_blocks(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from julien_ia.ai.mock_provider import MockAIProvider
    from julien_ia.api.app import create_app
    from julien_ia.models.document import DocumentKind, NormalizedDocument
    from julien_ia.services.tender_analysis import TenderAnalysisService

    client = TestClient(create_app(tmp_path))
    created = client.post("/api/cases", json={"name": "Legacy display"}).json()
    case_id = created["id"]
    analysis = TenderAnalysisService(MockAIProvider()).analyze(
        [
            NormalizedDocument(
                file_name="legacy.txt",
                file_type=DocumentKind.TXT,
                extracted_text=(
                    "APPEL D'OFFRES - Services\n"
                    "Date limite de depot: 2026-06-15\n"
                    "Exigences obligatoires:\n- Assurance\n"
                ),
                text_content=(
                    "APPEL D'OFFRES - Services\n"
                    "Date limite de depot: 2026-06-15\n"
                    "Exigences obligatoires:\n- Assurance\n"
                ),
            )
        ]
    ).model_dump(mode="json")
    analysis["display_blocks"] = {
        "classification_card": analysis["display_blocks"]["classification_card"]
    }
    exports_dir = tmp_path / case_id / "exports"
    exports_dir.mkdir(parents=True)
    (exports_dir / "analyse_complete.json").write_text(
        json.dumps(analysis, ensure_ascii=False),
        encoding="utf-8",
    )

    response = client.get(f"/api/cases/{case_id}/results")

    assert response.status_code == 200
    payload = response.json()
    assert REQUIRED_DISPLAY_CARDS.issubset(payload["display_blocks"])
    assert REQUIRED_DISPLAY_CARDS.issubset(payload["analysis"]["display_blocks"])
    assert payload["display_blocks"]["summary_card"]["preview"]


def test_results_endpoint_deep_normalizes_legacy_empty_display_cards(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from julien_ia.api.app import create_app

    client = TestClient(create_app(tmp_path))
    created = client.post("/api/cases", json={"name": "Legacy empty cards"}).json()
    case_id = created["id"]
    analysis = {
        "display_blocks": {
            "summary_card": {
                "title": "Résumé",
                "preview": "",
                "full_text": "",
                "items": [],
            },
            "important_dates_card": {
                "title": "Dates importantes",
                "preview": "",
                "full_text": "",
                "items": [],
            },
        }
    }
    exports_dir = tmp_path / case_id / "exports"
    exports_dir.mkdir(parents=True)
    (exports_dir / "analyse_complete.json").write_text(
        json.dumps(analysis, ensure_ascii=False),
        encoding="utf-8",
    )

    response = client.get(f"/api/cases/{case_id}/results")

    assert response.status_code == 200
    payload = response.json()
    _assert_main_display_cards_are_normalized(payload["display_blocks"])
    assert payload["display_blocks"]["summary_card"]["preview"] == NO_INFO
    assert payload["display_blocks"]["summary_card"]["full_text"] == NO_INFO
    assert payload["display_blocks"]["summary_card"]["items"] == [NO_INFO]


def test_direct_analyze_endpoint_returns_display_blocks_for_non_tender(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from julien_ia.api.app import create_app

    client = TestClient(create_app(tmp_path))

    response = client.post(
        "/api/analyze",
        data={
            "raw_text": (
                "Tutoriel Claude Skills. Ce document de formation explique les agents, "
                "les prompts et la configuration API sans mandat commercial."
            )
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["analysis_status"] == "document_non_pertinent"
    assert payload["classification"]["is_tender_related"] is False
    assert payload["gatekeeper"]["message"] == NON_RELEVANT_MESSAGE
    assert payload["essential_report"] is None
    assert "proposal" not in payload
    assert payload["display_blocks"]["classification_card"]["summary"]
    _assert_main_display_cards_are_normalized(payload["display_blocks"])
    assert NON_RELEVANT_MESSAGE in " ".join(
        payload["display_blocks"]["essential_card"]["items"]
    )


def test_direct_analyze_endpoint_accepts_multiple_files(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from julien_ia.api.app import create_app

    client = TestClient(create_app(tmp_path))

    response = client.post(
        "/api/analyze",
        files=[
            (
                "files",
                (
                    "ao-1.txt",
                    b"APPEL D'OFFRES - Services\nDate limite de depot: 2026-06-15",
                    "text/plain",
                ),
            ),
            (
                "files",
                (
                    "ao-2.txt",
                    b"Exigences obligatoires: attestation, prix, calendrier.",
                    "text/plain",
                ),
            ),
        ],
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["documents_total"] == 2
    assert payload["documents_read"] == 2


def test_direct_analyze_endpoint_returns_standard_json_error(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from julien_ia.api.app import create_app

    client = TestClient(create_app(tmp_path))

    response = client.post("/api/analyze")

    assert response.status_code == 400
    assert response.json() == {
        "success": False,
        "message": "Ajoutez au moins un document ou un texte brut.",
        "details": [],
        "errors": [],
    }


def test_local_api_allows_vite_fallback_ports(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from julien_ia.api.app import create_app

    client = TestClient(create_app(tmp_path))

    response = client.get(
        "/api/health",
        headers={"Origin": "http://127.0.0.1:5175"},
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5175"


def test_local_api_rejects_nonlocal_cors_origin(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from julien_ia.api.app import create_app

    client = TestClient(create_app(tmp_path))

    response = client.get(
        "/api/health",
        headers={"Origin": "https://example.com"},
    )

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers

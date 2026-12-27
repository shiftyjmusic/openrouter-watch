from __future__ import annotations

from fastapi.testclient import TestClient

from openrouter_watch.app import create_app

CSRF_HEADERS = {"X-OpenRouter-Watch": "1"}


def test_health_returns_security_headers() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["cache-control"] == "no-store"
    assert "default-src 'self'" in response.headers["content-security-policy"]


def test_mutations_require_csrf_header() -> None:
    with TestClient(create_app()) as client:
        response = client.post("/api/quickstarts/reset")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_header_missing"


def test_foreign_origin_and_host_are_rejected() -> None:
    with TestClient(create_app()) as client:
        origin_response = client.get(
            "/api/health", headers={"Origin": "https://evil.example"}
        )
        host_response = client.get("/api/health", headers={"Host": "evil.example"})

    assert origin_response.status_code == 403
    assert origin_response.json()["error"]["code"] == "forbidden_origin"
    assert host_response.status_code == 403
    assert host_response.json()["error"]["code"] == "forbidden_host"


def test_missing_management_key_returns_structured_error() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/api/credits")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "management_key_missing"


def test_settings_manages_management_key() -> None:
    with TestClient(create_app()) as client:
        initial = client.get("/api/settings")
        assert initial.status_code == 200
        assert initial.json()["management_key"] == {
            "configured": False,
            "masked": None,
            "storage": None,
        }

        stored = client.put(
            "/api/settings",
            json={"management_key": "sk-or-v1-test-key-123456"},
            headers=CSRF_HEADERS,
        )
        assert stored.status_code == 200
        status = stored.json()["management_key"]
        assert status["configured"] is True
        assert status["storage"] == "file"
        assert status["masked"] == "sk-or-v…3456"

        cleared = client.put(
            "/api/settings",
            json={"management_key": None},
            headers=CSRF_HEADERS,
        )
        assert cleared.status_code == 200
        assert cleared.json()["management_key"]["configured"] is False


def test_permissions_reports_missing_key() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/api/permissions")

    assert response.status_code == 200
    payload = response.json()
    assert payload["management_key"]["configured"] is False
    assert payload["checks"]["credits_read"] == {
        "ok": False,
        "error": "management_key_missing",
        "message": "No OpenRouter Management API key is configured.",
    }
    assert payload["writes"] == "verified_on_demand"


def test_quickstarts_api_roundtrip() -> None:
    with TestClient(create_app()) as client:
        initial = client.get("/api/quickstarts")
        assert initial.status_code == 200
        assert initial.json()["customized"] is False
        assert len(initial.json()["items"]) > 0

        updated = client.put(
            "/api/quickstarts",
            json={"items": [{"modelId": "qwen/qwen4-max", "label": "Qwen"}]},
            headers=CSRF_HEADERS,
        )
        assert updated.status_code == 200
        assert updated.json() == {
            "items": [{"modelId": "qwen/qwen4-max", "label": "Qwen"}],
            "customized": True,
        }

        reset = client.post("/api/quickstarts/reset", headers=CSRF_HEADERS)
        assert reset.status_code == 200
        assert reset.json()["customized"] is False

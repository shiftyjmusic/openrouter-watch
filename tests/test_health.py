from fastapi.testclient import TestClient

from openrouter_watch import __version__
from openrouter_watch.app import create_app


def test_health() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": __version__}


def test_unknown_api_route_returns_404() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/api/does-not-exist")
    assert response.status_code == 404

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_reports_local_subsystems(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"] == "0.1.0"
    assert body["checks"]["database"] == "ok"
    assert body["checks"]["data_dir"] == "ok"
    assert body["checks"]["keyring"] in {"ok", "unavailable"}


def test_api_root(client: TestClient) -> None:
    response = client.get("/api")
    assert response.status_code == 200
    assert response.json() == {"name": "Kivora", "version": "0.1.0"}

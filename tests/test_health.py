from __future__ import annotations

from fastapi.testclient import TestClient

from kivora import __version__


def test_health_reports_local_subsystems(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"] == __version__
    assert body["checks"]["database"] == "ok"
    assert body["checks"]["data_dir"] == "ok"
    assert body["checks"]["keyring"] in {"ok", "unavailable"}


def test_api_root(client: TestClient) -> None:
    response = client.get("/api")
    assert response.status_code == 200
    assert response.json() == {"name": "Kivora", "version": __version__}


def test_security_headers_are_present(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    csp = response.headers["content-security-policy"]
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'self'" in csp
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "SAMEORIGIN"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert "camera=()" in response.headers["permissions-policy"]

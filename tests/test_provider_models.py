"""Provider discovery (Phase 18): list live models, never trust a preset id.

A preset model can be retired upstream. The settings screen can ask the
provider for its current catalogue, so the UI offers ids that actually exist.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient


class _Handler(BaseHTTPRequestHandler):
    status = 200
    payload: dict = {
        "data": [
            {"id": "vendor/zeta", "name": "Vendor Zeta"},
            {"id": "vendor/alpha"},
        ]
    }

    def do_GET(self) -> None:  # noqa: N802
        if not self.path.endswith("/models"):
            self._reply(404, {"error": "not found"})
            return
        self._reply(self.status, self.payload)

    def _reply(self, status: int, body: dict) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args) -> None:  # noqa: ANN002
        return


@pytest.fixture
def model_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}/v1"
    server.shutdown()


def test_lists_and_sorts_live_models(
    client: TestClient, model_server: str
) -> None:
    response = client.post(
        "/api/ai/models",
        json={"provider": "custom", "base_url": model_server},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert [item["id"] for item in body["models"]] == [
        "vendor/alpha",
        "vendor/zeta",
    ]
    assert body["models"][1]["name"] == "Vendor Zeta"


def test_models_need_a_key_for_a_new_host(
    client: TestClient, model_server: str
) -> None:
    # OpenRouter requires a key and the typed host differs from the saved one.
    response = client.post(
        "/api/ai/models",
        json={"provider": "openrouter", "base_url": model_server},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["models"] == []
    assert "API key" in body["message"]


def test_models_use_the_typed_key_on_a_new_host(
    client: TestClient, model_server: str
) -> None:
    response = client.post(
        "/api/ai/models",
        json={
            "provider": "openrouter",
            "base_url": model_server,
            "api_key": "sk-or-v1-test-key",
        },
    )
    assert response.status_code == 200, response.text
    assert [item["id"] for item in response.json()["models"]] == [
        "vendor/alpha",
        "vendor/zeta",
    ]


def test_provider_errors_are_reported_not_raised(
    client: TestClient, model_server: str, monkeypatch
) -> None:
    _Handler.status = 500
    _Handler.payload = {"error": "upstream down"}
    try:
        response = client.post(
            "/api/ai/models",
            json={"provider": "custom", "base_url": model_server},
        )
    finally:
        _Handler.status = 200
        _Handler.payload = {
            "data": [
                {"id": "vendor/zeta", "name": "Vendor Zeta"},
                {"id": "vendor/alpha"},
            ]
        }
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["models"] == []
    assert "500" in body["message"]

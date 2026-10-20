from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

from kivora.api.app import create_app
from kivora.core import secrets
from kivora.core.context import AppContext


@pytest.fixture(autouse=True)
def fake_secrets(monkeypatch):
    """Never touch the real OS credential store during tests."""
    store: dict[str, str] = {}
    monkeypatch.setattr(secrets, "available", lambda: True)
    monkeypatch.setattr(secrets, "get_api_key", lambda: store.get("key"))
    monkeypatch.setattr(
        secrets, "set_api_key", lambda value: store.__setitem__("key", value)
    )
    monkeypatch.setattr(secrets, "delete_api_key", lambda: store.pop("key", None))
    return store


@pytest.fixture()
def app_context(tmp_path) -> Iterator[AppContext]:
    ctx = AppContext.create(data_dir=tmp_path, debug=False)
    try:
        yield ctx
    finally:
        ctx.close()


@pytest.fixture()
def client(app_context: AppContext) -> Iterator[TestClient]:
    app = create_app(app_context)
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture()
def mock_openai_server() -> Iterator[str]:
    """A tiny OpenAI-compatible chat-completions endpoint."""

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("content-length", "0"))
            self.rfile.read(length)
            payload = {
                "id": "chatcmpl-kivora-test",
                "object": "chat.completion",
                "created": 1_700_000_000,
                "model": "mock-model",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "OK"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 5,
                    "completion_tokens": 1,
                    "total_tokens": 6,
                },
            }
            body = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/v1"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

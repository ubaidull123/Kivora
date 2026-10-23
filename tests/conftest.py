from __future__ import annotations

import json
import re
import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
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
def course_factory(client: TestClient):
    def create(**overrides):
        payload = {
            "name": "CS 101",
            "code": "CS 101",
            "term": "Fall 2026",
            "color": "#2563EB",
            "description": "Introduction to computing",
        }
        payload.update(overrides)
        response = client.post("/api/courses", json=payload)
        assert response.status_code == 201, response.text
        return response.json()

    return create


@pytest.fixture()
def assignment_factory(client: TestClient):
    def create(course_id: str, **overrides):
        payload = {
            "course_id": course_id,
            "title": "Problem set 1",
            "description": "Read the chapter and answer the questions.",
            "due_at": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
            "status": "todo",
            "priority": "med",
            "checklist": [],
        }
        payload.update(overrides)
        response = client.post("/api/assignments", json=payload)
        assert response.status_code == 201, response.text
        return response.json()

    return create


@pytest.fixture()
def mock_openai_server() -> Iterator[str]:
    """A tiny OpenAI-compatible chat-completions endpoint."""

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("content-length", "0"))
            raw = self.rfile.read(length)
            payload = json.loads(raw or b"{}")
            messages = payload.get("messages", [])
            text_parts: list[str] = []
            for message in messages:
                content = message.get("content")
                if isinstance(content, str):
                    text_parts.append(content)
                elif isinstance(content, list):
                    text_parts.extend(
                        block["text"]
                        for block in content
                        if isinstance(block, dict)
                        and isinstance(block.get("text"), str)
                    )
            text = "\n".join(text_parts)
            has_tool_result = any(
                message.get("role") == "tool" for message in messages
            )
            if payload.get("tools"):
                if has_tool_result:
                    self._respond_json(
                        "The mock Agent streamed this answer for the test.",
                        payload,
                    )
                    return
                lowered = text.casefold()
                if "find" in lowered or "search" in lowered:
                    self._respond_tool_call(
                        "search_workspace", {"query": "algebra"}, payload
                    )
                    return
                self._respond_json(
                    "The mock Agent streamed this answer for the test.",
                    payload,
                )
                return
            if payload.get("stream"):
                self._respond_stream(
                    "The mock Agent streamed this answer for the test.",
                    payload,
                )
                return
            self._respond_json("OK", payload)

        def _respond_tool_call(
            self, name: str, arguments: dict, payload: dict
        ) -> None:
            if payload.get("stream"):
                self._respond_tool_call_stream(name, arguments, payload)
                return
            body = json.dumps(
                {
                    "id": "chatcmpl-kivora-test",
                    "object": "chat.completion",
                    "created": 1_700_000_000,
                    "model": payload.get("model", "mock-model"),
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "call-kivora-1",
                                        "type": "function",
                                        "function": {
                                            "name": name,
                                            "arguments": json.dumps(arguments),
                                        },
                                    }
                                ],
                            },
                            "finish_reason": "tool_calls",
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 5,
                        "completion_tokens": 3,
                        "total_tokens": 8,
                    },
                }
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _respond_json(self, content: str, payload: dict) -> None:
            if payload.get("stream"):
                self._respond_stream(content, payload)
                return
            body = json.dumps(
                {
                    "id": "chatcmpl-kivora-test",
                    "object": "chat.completion",
                    "created": 1_700_000_000,
                    "model": payload.get("model", "mock-model"),
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": content},
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 5,
                        "completion_tokens": 1,
                        "total_tokens": 6,
                    },
                }
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _respond_tool_call_stream(
            self, name: str, arguments: dict, payload: dict
        ) -> None:
            model = payload.get("model", "mock-model")

            def chunk(delta: dict, finish: str | None = None) -> dict:
                return {
                    "id": "chatcmpl-kivora-test",
                    "object": "chat.completion.chunk",
                    "created": 1_700_000_000,
                    "model": model,
                    "choices": [
                        {"index": 0, "delta": delta, "finish_reason": finish}
                    ],
                }

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            first = chunk(
                {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "index": 0,
                            "id": "call-kivora-1",
                            "type": "function",
                            "function": {"name": name, "arguments": ""},
                        }
                    ],
                }
            )
            rest = chunk(
                {
                    "tool_calls": [
                        {"index": 0, "function": {"arguments": json.dumps(arguments)}}
                    ]
                }
            )
            final = chunk({}, "tool_calls")
            for piece in (first, rest, final):
                self.wfile.write(f"data: {json.dumps(piece)}\n\n".encode())
                self.wfile.flush()
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()

        def _respond_stream(self, content: str, payload: dict) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            for word in re.findall(r"\S+\s*", content):
                chunk = {
                    "id": "chatcmpl-kivora-test",
                    "object": "chat.completion.chunk",
                    "created": 1_700_000_000,
                    "model": payload.get("model", "mock-model"),
                    "choices": [
                        {
                            "index": 0,
                            "delta": {"content": word},
                            "finish_reason": None,
                        }
                    ],
                }
                self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
                self.wfile.flush()
            final = {
                "id": "chatcmpl-kivora-test",
                "object": "chat.completion.chunk",
                "created": 1_700_000_000,
                "model": payload.get("model", "mock-model"),
                "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                "usage": {
                    "prompt_tokens": 5,
                    "completion_tokens": 1,
                    "total_tokens": 6,
                },
            }
            self.wfile.write(
                f"data: {json.dumps(final)}\n\ndata: [DONE]\n\n".encode()
            )
            self.wfile.flush()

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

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


def _slice_dataset() -> list[tuple[int, float]]:
    """The synthetic 40-row dataset for the vertical slice."""
    import random

    rng = random.Random(15)
    rows = []
    for size in range(45, 215, 5):
        price = 48 + 2.1 * size + rng.uniform(-6, 6)
        rows.append((size, round(price, 2)))
    return rows


def _slice_code(dataset: list[tuple[int, float]]) -> str:
    """Pure-python least-squares analysis the sandbox executes."""
    return (
        "# Least-squares fit over the embedded dataset\n"
        f"data = {dataset!r}  # (size sqm, price thousand)\n"
        "sizes = [row[0] for row in data]\n"
        "prices = [row[1] for row in data]\n"
        "n = len(data)\n"
        "mean_x = sum(sizes) / n\n"
        "mean_y = sum(prices) / n\n"
        "slope = sum((x - mean_x) * (y - mean_y) for x, y in data) / sum(\n"
        "    (x - mean_x) ** 2 for x in sizes\n"
        ")\n"
        "intercept = mean_y - slope * mean_x\n"
        "absolute_errors = [abs(y - (slope * x + intercept)) for x, y in data]\n"
        "mae = sum(absolute_errors) / n\n"
        'print(f"MAE {mae:.4f}")\n'
        'print(f"PREDICTION {slope * 120 + intercept:.2f}")\n'
    )


def _slice_scenario() -> dict:
    """The canned vertical-slice data, with the numbers computed for real."""
    import contextlib as _contextlib
    import io as _io

    dataset = _slice_dataset()
    code = _slice_code(dataset)
    captured = _io.StringIO()
    with _contextlib.redirect_stdout(captured):
        exec(compile(code, "slice-notebook", "exec"), {})  # noqa: S102
    output = captured.getvalue()
    mae = output.split("MAE ")[1].split()[0]
    prediction = output.split("PREDICTION ")[1].split()[0]

    plan_json = {
        "title": "Regression assignment — work plan",
        "goal": (
            "Fit a linear model on the embedded dataset, verify the fit in "
            "the sandbox, and write a report that cites the executed numbers."
        ),
        "constraints": ["Report under 800 words"],
        "assumptions": ["Prices are in thousands"],
        "risks": ["Small dataset: the fit can move with outliers"],
        "deliverables": ["analysis.ipynb", "report.docx"],
        "steps": [
            {
                "title": "Profile the dataset",
                "detail": "Confirm the row count and the columns.",
                "depends_on": [],
                "acceptance": "The row count is stated.",
                "deliverable_path": "",
                "deliverable_format": "",
            },
            {
                "title": "Train the model in a notebook",
                "detail": "Least-squares fit; print the MAE and a prediction.",
                "depends_on": [0],
                "acceptance": "MAE printed from the sandbox run.",
                "deliverable_path": "analysis.ipynb",
                "deliverable_format": "ipynb",
            },
            {
                "title": "Write the DOCX report",
                "detail": "Cite the executed MAE and prediction.",
                "depends_on": [1],
                "acceptance": "The report states the executed numbers.",
                "deliverable_path": "report.docx",
                "deliverable_format": "docx",
            },
        ],
        "rubric": [
            {"text": "The MAE is stated with its dataset", "step_position": 1},
            {"text": "The report cites the executed numbers", "step_position": 2},
        ],
    }

    notebook_plan = {
        "title": "Regression analysis",
        "cells": [
            {
                "cell_type": "markdown",
                "source": (
                    "# Regression analysis\n\n"
                    "Dataset embedded from the uploaded assignment.csv "
                    f"({len(dataset)} rows, size in sqm, price in thousands)."
                ),
            },
            {"cell_type": "code", "source": code},
            {
                "cell_type": "markdown",
                "source": "## Reading\n\nThe slope is the price per sqm.",
            },
        ],
        "meta": {},
    }

    report_content = (
        "# Regression assignment report\n\n"
        "## Method\n\n"
        f"A least-squares linear fit over the embedded {len(dataset)}-row "
        "dataset (size in sqm, price in thousands).\n\n"
        "## Executed result\n\n"
        f"The sandbox run reported a mean absolute error of **{mae}** "
        "thousand. A 120 sqm home is predicted at "
        f"**{prediction}** thousand.\n\n"
        "| Metric | Executed value |\n"
        "| --- | --- |\n"
        f"| MAE | {mae} |\n"
        f"| Prediction (120 sqm) | {prediction} |\n\n"
        "## Risks\n\n"
        "The dataset is small, so the fit is sensitive to outliers.\n"
    )

    return {
        "plan": plan_json,
        "notebook_plan": notebook_plan,
        "report_content": report_content,
        "mae": mae,
        "prediction": prediction,
        "notebook_source": code,
    }


@pytest.fixture()
def mock_openai_server() -> Iterator[str]:
    """A tiny OpenAI-compatible chat-completions endpoint with the
    vertical-slice scenario."""
    scenario = _slice_scenario()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            if not self.path.endswith("/models"):
                self.send_response(404)
                self.end_headers()
                return
            body = json.dumps(
                {
                    "object": "list",
                    "data": [
                        {"id": "mock-model", "object": "model", "owned_by": "test"},
                        {
                            "id": "mock-model-deep",
                            "object": "model",
                            "owned_by": "test",
                        },
                    ],
                }
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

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
            tool_messages = [
                message.get("content", "")
                for message in messages
                if message.get("role") == "tool"
            ]
            has_tool_result = bool(messages) and messages[-1].get("role") == "tool"
            result_text = str(tool_messages[-1]) if tool_messages else ""
            tool_names = [
                str(item.get("function", {}).get("name", ""))
                for item in (payload.get("tools") or [])
                if isinstance(item, dict)
            ]
            response_format = payload.get("response_format") or {}
            schema_name = ""
            if isinstance(response_format, dict):
                schema = response_format.get("json_schema") or {}
                if isinstance(schema, dict):
                    schema_name = str(schema.get("name", ""))

            last_user = ""
            for message in messages:
                if message.get("role") == "user":
                    content = message.get("content") or ""
                    last_user = content if isinstance(content, str) else str(content)
            report_intent = "report" in last_user.casefold()

            if schema_name == "PlanProposal" or "PlanProposal" in tool_names:
                self._respond_json(json.dumps(scenario["plan"]), payload)
                return
            if schema_name == "CreatorOutput" or "CreatorOutput" in tool_names:
                if "Requested format: ipynb" in text:
                    self._respond_json(
                        json.dumps(scenario["notebook_plan"]), payload
                    )
                    return
                self._respond_json(
                    json.dumps(
                        {
                            "title": "Regression assignment report",
                            "blocks": [
                                {"type": "paragraph", "text": "content"}
                            ],
                            "meta": {},
                        }
                    ),
                    payload,
                )
                return
            if payload.get("tools"):
                if has_tool_result:
                    if '"files"' in result_text and '"source_id"' in result_text:
                        try:
                            files_payload = json.loads(result_text)
                        except json.JSONDecodeError:
                            files_payload = {}
                        files = files_payload.get("files") or []
                        if report_intent:
                            chosen = next(
                                (
                                    item
                                    for item in files
                                    if isinstance(item, dict)
                                    and item.get("source_type") == "artifact"
                                    and "Executed" in str(item.get("name", ""))
                                ),
                                None,
                            )
                        else:
                            chosen = next(
                                (
                                    item
                                    for item in files
                                    if isinstance(item, dict)
                                    and item.get("name") == "assignment.pdf"
                                ),
                                None,
                            )
                            if chosen is None:
                                chosen = next(
                                    (
                                        item
                                        for item in files
                                        if isinstance(item, dict)
                                        and item.get("mime") == "application/pdf"
                                    ),
                                    files[0] if files else None,
                                )
                        if isinstance(chosen, dict) and chosen.get("source_id"):
                            self._respond_tool_call(
                                "read_file",
                                {
                                    "source_type": chosen.get("source_type", "attachment"),
                                    "source_id": chosen["source_id"],
                                },
                                payload,
                            )
                            return
                    if "Regression brief" in result_text or "least-squares" in result_text:
                        self._respond_tool_call(
                            "create_artifact",
                            {
                                "request": (
                                    "Create the regression analysis notebook "
                                    "for the assignment."
                                ),
                                "format": "ipynb",
                                "title": "Regression analysis",
                            },
                            payload,
                        )
                        return
                    if "MAE" in result_text:
                        self._respond_tool_call(
                            "create_artifact",
                            {
                                "request": (
                                    "Write the DOCX report citing the "
                                    "executed numbers."
                                ),
                                "format": "docx",
                                "title": "Regression assignment report",
                                "content": scenario["report_content"],
                            },
                            payload,
                        )
                        return
                    self._respond_json(
                        "The mock Agent streamed this answer for the test.",
                        payload,
                    )
                    return
                # Intent comes from the student's latest request, not the system
                # prompt (which mentions reports and notebooks in general).
                lowered = last_user.casefold()
                if "notebook" in lowered or "report" in lowered:
                    self._respond_tool_call("list_workspace_files", {}, payload)
                    return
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

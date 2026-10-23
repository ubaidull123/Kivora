"""Task 3 tests: sandbox execution evidence recording (B-088)."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient


def _notebook(cells: list[dict]) -> str:
    return json.dumps(
        {
            "cells": [
                {**cell, "metadata": cell.get("metadata", {})} for cell in cells
            ],
            "metadata": {},
            "nbformat": 4,
            "nbformat_minor": 5,
        }
    )


def _code_cell(source: str, outputs: list[dict] | None = None) -> dict:
    return {
        "cell_type": "code",
        "source": source,
        "metadata": {},
        "execution_count": 1,
        "outputs": outputs or [],
    }


def _running_plan_with_step(client: TestClient) -> tuple[dict, dict]:
    plan_response = client.post(
        "/api/plans",
        json={
            "title": "Sandbox plan",
            "goal": "Execute the analysis.",
            "steps": [{"title": "Run the analysis"}],
        },
    )
    assert plan_response.status_code == 201, plan_response.text
    plan = plan_response.json()
    client.post(f"/api/plans/{plan['id']}/transition", json={"status": "approved"})
    client.post(f"/api/plans/{plan['id']}/transition", json={"status": "running"})
    return plan, plan["steps"][0]


def test_record_executed_notebook_and_complete_the_step(
    client: TestClient,
) -> None:
    plan, step = _running_plan_with_step(client)
    client.post(
        f"/api/plans/{plan['id']}/steps/{step['id']}/status",
        json={"status": "in_progress"},
    )

    notebook = _notebook(
        [
            {"cell_type": "markdown", "source": "# Analysis"},
            _code_cell(
                "accuracy = 0.91",
                [
                    {
                        "output_type": "stream",
                        "name": "stdout",
                        "text": ["accuracy 0.91\n"],
                    }
                ],
            ),
        ]
    )
    response = client.post(
        "/api/executions",
        json={
            "plan_id": plan["id"],
            "step_id": step["id"],
            "title": "Executed analysis",
            "notebook": notebook,
            "duration_ms": 4210,
            "runner": "wasm",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["evidence"]["ok"] is True
    assert body["evidence"]["code_cells"] == 1
    assert body["evidence"]["clean_cells"] == 1
    assert body["evidence"]["output_chars"] > 0
    assert body["artifact"]["format"] == "ipynb"
    assert body["plan"]["steps"][0]["status"] == "done"
    verification = body["plan"]["steps"][0]["verification"]
    assert verification["ok"] is True
    assert verification["runner"] == "wasm"

    # The executed notebook is a real downloadable artifact.
    download = client.get(body["artifact"]["download_url"])
    assert download.status_code == 200
    assert json.loads(download.content)["cells"][1]["outputs"][0]["text"] == [
        "accuracy 0.91\n"
    ]


def test_error_cells_mark_the_step_failed(client: TestClient) -> None:
    plan, step = _running_plan_with_step(client)
    client.post(
        f"/api/plans/{plan['id']}/steps/{step['id']}/status",
        json={"status": "in_progress"},
    )

    notebook = _notebook(
        [
            _code_cell(
                "1 / 0",
                [
                    {
                        "output_type": "error",
                        "ename": "ZeroDivisionError",
                        "evalue": "division by zero",
                        "traceback": ["ZeroDivisionError"],
                    }
                ],
            )
        ]
    )
    response = client.post(
        "/api/executions",
        json={
            "plan_id": plan["id"],
            "step_id": step["id"],
            "notebook": notebook,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["evidence"]["ok"] is False
    assert body["evidence"]["error_cells"] == 1
    assert "ZeroDivisionError" in body["evidence"]["detail"]
    assert body["plan"]["steps"][0]["status"] == "failed"
    assert body["plan"]["steps"][0]["verification"]["ok"] is False


def test_execution_records_a_plot_count(client: TestClient) -> None:
    plan, step = _running_plan_with_step(client)
    client.post(
        f"/api/plans/{plan['id']}/steps/{step['id']}/status",
        json={"status": "in_progress"},
    )
    fake_png = "aGF4"  # tiny base64 payload; the count is what is verified
    notebook = _notebook(
        [
            _code_cell(
                "plot()",
                [
                    {
                        "output_type": "display_data",
                        "data": {"image/png": fake_png},
                        "metadata": {},
                    }
                ],
            )
        ]
    )
    response = client.post(
        "/api/executions",
        json={
            "plan_id": plan["id"],
            "step_id": step["id"],
            "notebook": notebook,
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["evidence"]["plots"] == 1


def test_execution_without_a_step_still_records_the_artifact(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/executions",
        json={"notebook": _notebook([{"cell_type": "markdown", "source": "# hi"}])},
    )
    assert response.status_code == 201, response.text
    assert response.json()["plan"] is None


def test_execution_rejects_malformed_notebooks(client: TestClient) -> None:
    response = client.post("/api/executions", json={"notebook": "{not json"})
    assert response.status_code == 422, response.text

    response = client.post(
        "/api/executions", json={"notebook": json.dumps({"cells": "no"})}
    )
    assert response.status_code == 422, response.text


def test_execution_rejects_invalid_nbformat_content(client: TestClient) -> None:
    # Structurally valid JSON, but not a valid notebook: the format's own
    # validator must reject it.
    response = client.post(
        "/api/executions", json={"notebook": json.dumps({"cells": [], "nope": 1})}
    )
    assert response.status_code == 422, response.text


def test_step_must_be_running_to_record(client: TestClient) -> None:
    plan_response = client.post(
        "/api/plans",
        json={"title": "Draft plan", "steps": [{"title": "One"}]},
    )
    plan = plan_response.json()
    response = client.post(
        "/api/executions",
        json={
            "plan_id": plan["id"],
            "step_id": plan["steps"][0]["id"],
            "notebook": _notebook([_code_cell("x = 1")]),
        },
    )
    assert response.status_code == 409, response.text

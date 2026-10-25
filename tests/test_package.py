"""Phase 17: submission packages — verified files plus a neutral manifest."""

from __future__ import annotations

import io
import json
import zipfile

from fastapi.testclient import TestClient


def _plan(client: TestClient) -> dict:
    response = client.post(
        "/api/plans",
        json={
            "title": "Regression assignment",
            "goal": "Ship the analysis and the report.",
            "steps": [
                {
                    "title": "Write the report",
                    "acceptance": "The report states the metric",
                    "deliverable_path": "report.docx",
                    "deliverable_format": "docx",
                },
                {
                    "title": "Run the analysis",
                    "acceptance": "The notebook runs clean",
                    "deliverable_path": "analysis.ipynb",
                    "deliverable_format": "ipynb",
                },
            ],
            "rubric": [
                {"text": "Metric stated", "step_position": 0},
                {"text": "Notebook runs", "step_position": 1},
            ],
        },
    )
    assert response.status_code == 201, response.text
    plan = response.json()
    assert plan["steps"][0]["deliverable_path"] == "report.docx"
    assert plan["steps"][0]["deliverable_format"] == "docx"
    client.post(f"/api/plans/{plan['id']}/transition", json={"status": "approved"})
    client.post(f"/api/plans/{plan['id']}/transition", json={"status": "running"})
    return plan


def _complete_step_with_artifact(
    client: TestClient, plan: dict, index: int, title: str = "Regression report"
) -> dict:
    step = plan["steps"][index]
    client.post(
        f"/api/plans/{plan['id']}/steps/{step['id']}/status",
        json={"status": "in_progress"},
    )
    created = client.post(
        "/api/artifacts",
        json={
            "format": "docx",
            "title": title,
            "prompt": "# Regression report\n\nThe metric is 0.91.",
        },
    )
    assert created.status_code == 201, created.text
    artifact_id = created.json()["id"]
    done = client.post(
        f"/api/plans/{plan['id']}/steps/{step['id']}/status",
        json={
            "status": "done",
            "output": "Regression report",
            "verification": {
                "ok": True,
                "detail": "Created and validated",
                "artifact_id": artifact_id,
            },
        },
    )
    assert done.status_code == 200, done.text
    return created.json()


def test_package_contains_files_manifest_and_no_branding(
    client: TestClient,
) -> None:
    plan = _plan(client)
    artifact = _complete_step_with_artifact(client, plan, 0)

    response = client.post(f"/api/plans/{plan['id']}/package")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["artifact"]["format"] == "zip"
    assert body["manifest"]["title"] == "Regression assignment"
    assert body["manifest"]["files"][0]["format"] == "docx"
    assert body["manifest"]["files"][0]["validation_ok"] is True
    assert "Metric stated" in body["manifest"]["unresolved"]

    data = client.get(body["artifact"]["download_url"]).content
    # Nothing may carry the product name — not even a byte.
    assert b"kivora" not in data.lower()
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        assert "README.md" in names
        assert "manifest.json" in names
        assert any(name.endswith(".docx") for name in names)
        # Every entry, not just the container, must be branding-free.
        for name in names:
            assert b"kivora" not in archive.read(name).lower()
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["steps"][0]["status"] == "done"
        assert manifest["rubric"][0]["step"] == 1
        readme = archive.read("README.md").decode()
        assert "Regression assignment" in readme
        docx_name = next(name for name in names if name.endswith(".docx"))
        assert archive.read(docx_name) == client.get(
            f"/api/artifacts/{artifact['id']}/download"
        ).content


def test_package_requires_verified_files(client: TestClient) -> None:
    plan = _plan(client)
    response = client.post(f"/api/plans/{plan['id']}/package")
    assert response.status_code == 422, response.text
    assert "no verified files" in response.json()["detail"]["message"].lower()


def test_package_unknown_plan_is_404(client: TestClient) -> None:
    response = client.post("/api/plans/not-a-plan/package")
    assert response.status_code == 404, response.text


def test_package_does_not_double_the_extension(client: TestClient) -> None:
    plan = _plan(client)
    _complete_step_with_artifact(client, plan, 0, title="report.docx")
    response = client.post(f"/api/plans/{plan['id']}/package")
    assert response.status_code == 200, response.text
    data = client.get(response.json()["artifact"]["download_url"]).content
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
    assert "report.docx" in names
    assert "report.docx.docx" not in names

"""Phase 17: one approval, one click, the whole assignment package.

The user extracts a plan, approves it once, and presses "Produce package".
The Agent works through every step (notebook, sandbox run, report) without a
second approval, and the verified files arrive in a neutral ZIP.
"""

from __future__ import annotations

import io
import json
import os
import uuid
import zipfile

import pytest
from docx import Document
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.skipif(
    not os.environ.get("KIVORA_E2E_URL"),
    reason="Set KIVORA_E2E_URL to run the browser tests",
)

BASE_URL = os.environ.get("KIVORA_E2E_URL", "")

DATA = [(size, round(48 + 2.1 * size, 2)) for size in range(45, 215, 5)]


def _config(mock_url: str) -> dict:
    models = [
        {"id": "fast", "label": "Fast study model", "model": "mock-model"},
        {"id": "deep", "label": "Deep reasoning", "model": "mock-model-deep"},
    ]
    return {
        "profile_name": "Test",
        "timezone": "UTC",
        "theme": "system",
        "locale": "en-US",
        "backup_auto": False,
        "backup_keep": 10,
        "ai": {
            "enabled": True,
            "provider": "custom",
            "base_url": f"{mock_url}/v1",
            "model": "mock-model",
            "temperature": 0.2,
            "max_tokens": 2048,
            "summary_per_minute": 5,
            "breakdown_per_minute": 3,
            "plan_per_minute": 5,
            "create_per_minute": 8,
            "create_per_day": 60,
            "daily_token_cap": 100000,
            "chat_models": models,
            "default_chat_model": "fast",
            "has_api_key": False,
            "key_hint": None,
        },
        "keyring_available": True,
        "data_dir": "/tmp/kivora-test",
    }


def _pdf_bytes() -> bytes:
    from kivora.artifacts import Block, Plan
    from kivora.artifacts.adapters.pdf import PdfAdapter

    return PdfAdapter().generate(
        Plan(
            format="pdf",
            title="Regression brief",
            blocks=[
                Block(type="heading", text="Regression brief", level=1),
                Block(
                    type="paragraph",
                    text=(
                        f"The dataset has {len(DATA)} rows. Fit a linear "
                        "model and report the mean absolute error in the "
                        "report. Embed the evaluation in a table."
                    ),
                ),
            ],
        )
    )


def _csv_bytes() -> bytes:
    lines = ["size,price"] + [f"{size},{price}" for size, price in DATA]
    return ("\n".join(lines) + "\n").encode("utf-8")


def test_one_click_produces_the_whole_package(
    page: Page, mock_openai_server: str
) -> None:
    suffix = uuid.uuid4().hex[:8]
    config = _config(mock_openai_server)

    def handle_config(route) -> None:  # noqa: ANN001
        if route.request.method == "PUT":
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(config),
            )
            return
        if route.request.method != "GET":
            route.continue_()
            return
        route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(config),
        )

    page.route("**/api/config", handle_config)
    page.request.put(
        f"{BASE_URL}/api/config",
        data=json.dumps(config),
        headers={"Content-Type": "application/json"},
    )

    course = page.request.post(
        f"{BASE_URL}/api/courses",
        data=json.dumps(
            {"name": f"ML 501 {suffix}", "code": "ML 501", "term": "Fall 2026"}
        ),
        headers={"Content-Type": "application/json"},
    )
    assert course.ok, course.text()
    assignment = page.request.post(
        f"{BASE_URL}/api/assignments",
        data=json.dumps(
            {
                "course_id": course.json()["id"],
                "title": f"Package assignment {suffix}",
                "description": (
                    "Fit a linear model, verify it, and report the executed "
                    "MAE with a table."
                ),
                "due_at": "2026-11-20T12:00:00Z",
            }
        ),
        headers={"Content-Type": "application/json"},
    )
    assert assignment.ok, assignment.text()
    assignment_id = assignment.json()["id"]

    for name, data, mime in (
        ("assignment.pdf", _pdf_bytes(), "application/octet-stream"),
        ("assignment.csv", _csv_bytes(), "text/csv"),
    ):
        upload = page.request.post(
            f"{BASE_URL}/api/attachments",
            multipart={
                "file": {"name": name, "mimeType": mime, "buffer": data},
                "target_type": "assignment",
                "target_id": assignment_id,
            },
        )
        assert upload.ok, upload.text()

    # --- 1: extract the plan; every step names its deliverable ------------
    page.goto(f"{BASE_URL}/assignments/{assignment_id}")
    expect(page.get_by_role("heading", name="Work plan")).to_be_visible(
        timeout=10_000
    )
    page.get_by_role("button", name="Extract with AI").click()
    expect(page.get_by_text("Regression assignment — work plan")).to_be_visible(
        timeout=20_000
    )
    expect(page.get_by_text("analysis.ipynb").first).to_be_visible()
    expect(page.get_by_text("report.docx").first).to_be_visible()

    # --- 2: the one approval ---------------------------------------------
    page.get_by_role("button", name="Approve plan").click()
    expect(page.get_by_text("Approved", exact=True)).to_be_visible(timeout=10_000)

    # --- 3: produce every file from that single approval ------------------
    page.get_by_role("button", name="Produce package").click()
    expect(page.get_by_text("Assignment package ready").first).to_be_visible(
        timeout=300_000
    )
    expect(
        page.get_by_role("link", name="Download package", exact=True)
    ).to_be_visible(timeout=10_000)

    # --- 4: the plan recorded every step, evidence first ------------------
    listing = page.request.get(f"{BASE_URL}/api/plans").json()
    plan = next(
        item
        for item in listing["plans"]
        if item["assignment_id"] == assignment_id
    )
    assert [step["status"] for step in plan["steps"]] == ["done", "done", "done"]
    notebook_step = plan["steps"][1]
    assert notebook_step["deliverable_format"] == "ipynb"
    assert notebook_step["verification"]["artifact_id"]
    report_step = plan["steps"][2]
    assert report_step["deliverable_format"] == "docx"
    assert report_step["verification"]["artifact_id"]

    # --- 5: the package is complete, neutral, and self-consistent ---------
    artifacts = page.request.get(f"{BASE_URL}/api/artifacts?limit=50").json()
    packages = [item for item in artifacts if item["format"] == "zip"]
    assert packages, artifacts
    package_bytes = page.request.get(
        f"{BASE_URL}{packages[0]['download_url']}"
    ).body()
    assert b"kivora" not in package_bytes.lower()

    with zipfile.ZipFile(io.BytesIO(package_bytes)) as archive:
        names = archive.namelist()
        assert "README.md" in names
        assert "manifest.json" in names
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["title"] == plan["title"]
        assert [step["status"] for step in manifest["steps"]] == [
            "done",
            "done",
            "done",
        ]
        formats = {item["format"] for item in manifest["files"]}
        assert {"docx", "ipynb"} <= formats
        notebook_name = next(
            item["name"] for item in manifest["files"] if item["format"] == "ipynb"
        )
        report_name = next(
            item["name"] for item in manifest["files"] if item["format"] == "docx"
        )
        executed = json.loads(archive.read(notebook_name))
        printed = "".join(
            str(part)
            for output in executed["cells"][1]["outputs"]
            if output.get("output_type") == "stream"
            for part in output["text"]
        )
        assert "MAE" in printed
        executed_mae = printed.split("MAE ")[1].split()[0]

        document = Document(io.BytesIO(archive.read(report_name)))
        report_text = "\n".join(paragraph.text for paragraph in document.paragraphs)
        table_text = "\n".join(
            cell.text
            for table in document.tables
            for row in table.rows
            for cell in row.cells
        )
        assert executed_mae in report_text
        assert executed_mae in table_text

        # Unresolved rubric items are surfaced, never silently passed.
        assert manifest["unresolved"]

    # --- 6: progress survives a reload -----------------------------------
    page.reload()
    expect(page.get_by_text("Done", exact=True).first).to_be_visible(
        timeout=15_000
    )
    after_reload = page.request.get(f"{BASE_URL}/api/plans/{plan['id']}").json()
    assert [step["status"] for step in after_reload["steps"]] == [
        "done",
        "done",
        "done",
    ]

    # --- 7: review: resolve the rubric, then complete ---------------------
    for criterion in plan["rubric"]:
        marked = page.request.post(
            f"{BASE_URL}/api/plans/{plan['id']}/rubric/{criterion['id']}",
            data=json.dumps(
                {"status": "met", "evidence": "checked against the package files"}
            ),
            headers={"Content-Type": "application/json"},
        )
        assert marked.ok, marked.text()
    completed = page.request.post(
        f"{BASE_URL}/api/plans/{plan['id']}/transition",
        data=json.dumps({"status": "completed"}),
        headers={"Content-Type": "application/json"},
    )
    assert completed.ok, completed.text()
    page.reload()
    expect(page.get_by_text("Completed", exact=True).first).to_be_visible(
        timeout=10_000
    )

"""The Phase 15 vertical slice: assignment → plan → notebook → sandbox → report."""

from __future__ import annotations

import io
import json
import os
import re
import uuid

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
    lines = ["size,price"] + [
        f"{size},{price}" for size, price in DATA
    ]
    return ("\n".join(lines) + "\n").encode("utf-8")


def test_assignment_vertical_slice(page: Page, mock_openai_server: str) -> None:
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
        data=json.dumps({"name": f"ML 401 {suffix}", "code": "ML 401", "term": "Fall 2026"}),
        headers={"Content-Type": "application/json"},
    )
    assert course.ok, course.text()
    assignment = page.request.post(
        f"{BASE_URL}/api/assignments",
        data=json.dumps(
            {
                "course_id": course.json()["id"],
                "title": f"Regression assignment {suffix}",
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

    # --- 1-3: extract the plan, review it, approve, start ----------------
    page.goto(f"{BASE_URL}/assignments/{assignment_id}")
    expect(page.get_by_role("heading", name="Work plan")).to_be_visible(
        timeout=10_000
    )
    page.get_by_role("button", name="Extract with AI").click()
    expect(page.get_by_text("Regression assignment — work plan")).to_be_visible(
        timeout=20_000
    )
    expect(page.get_by_text("Profile the dataset")).to_be_visible()
    expect(page.get_by_text("after step 1")).to_be_visible()

    page.get_by_role("button", name="Approve plan").click()
    expect(page.get_by_text("Approved", exact=True)).to_be_visible(timeout=10_000)
    page.get_by_role("button", name="Start work").click()
    expect(page.get_by_text("Running", exact=True)).to_be_visible(timeout=10_000)

    # --- 4: the Agent creates the analysis notebook in Work mode ---------
    page.goto(f"{BASE_URL}/assistant")
    expect(page.get_by_role("heading", name="Agent")).to_be_visible(
        timeout=10_000
    )
    page.get_by_role("button", name=re.compile("^Workspace context:")).click()
    search = page.get_by_label("Search context")
    search.fill(f"Regression assignment {suffix}")
    option_name = re.compile(f"· Regression assignment {suffix}$")
    expect(page.get_by_role("option", name=option_name)).to_be_visible()
    page.get_by_role("option", name=option_name).click()
    page.keyboard.press("Escape")

    page.get_by_role("button", name="Work", exact=True).click()
    page.get_by_label("Message the Agent").fill(
        "Create the analysis notebook for my assignment."
    )
    page.get_by_role("button", name="Send message").click()
    page.get_by_role("button", name="Approve", exact=True).click()
    expect(
        page.get_by_role("link", name="Download", exact=True)
    ).to_have_count(1, timeout=60_000)

    # --- 5-6: execute the notebook through the sandbox runner ------------
    page.goto(f"{BASE_URL}/assignments/{assignment_id}")
    run_buttons = page.get_by_role("button", name="Run notebook in sandbox")
    expect(run_buttons.first).to_be_visible(timeout=10_000)
    run_buttons.first.click()
    expect(page.get_by_text("Done", exact=True).first).to_be_visible(
        timeout=60_000
    )
    expect(page.get_by_text(re.compile("Verified:")).first).to_be_visible(
        timeout=20_000
    )

    # --- 7: the report, citing the executed numbers ----------------------
    page.goto(f"{BASE_URL}/assistant")
    page.get_by_role("button", name=re.compile("^Workspace context:")).click()
    search = page.get_by_label("Search context")
    search.fill(f"Regression assignment {suffix}")
    option_name = re.compile(f"· Regression assignment {suffix}$")
    expect(page.get_by_role("option", name=option_name)).to_be_visible()
    page.get_by_role("option", name=option_name).click()
    page.keyboard.press("Escape")
    page.get_by_role("button", name="Work", exact=True).click()
    page.get_by_label("Message the Agent").fill(
        "Now write the DOCX report citing the executed results."
    )
    page.get_by_role("button", name="Send message").click()
    page.get_by_role("button", name="Approve", exact=True).click()
    expect(
        page.get_by_role("link", name="Download", exact=True)
    ).to_have_count(2, timeout=60_000)

    # --- numerical consistency: the report matches the executed output ---
    listing = page.request.get(f"{BASE_URL}/api/artifacts?limit=50").json()
    notebooks = [item for item in listing if item["format"] == "ipynb"]
    reports = [item for item in listing if item["format"] == "docx"]
    assert notebooks and reports
    executed = page.request.get(f"{BASE_URL}{notebooks[0]['download_url']}").json()
    printed = "".join(
        str(part)
        for output in executed["cells"][1]["outputs"]
        if output.get("output_type") == "stream"
        for part in output["text"]
    )
    executed_mae = printed.split("MAE ")[1].split()[0]

    report_file = page.request.get(f"{BASE_URL}{reports[0]['download_url']}").body()
    document = Document(io.BytesIO(report_file))
    report_text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    table_text = "\n".join(
        cell.text
        for table in document.tables
        for row in table.rows
        for cell in row.cells
    )
    assert executed_mae in report_text
    assert "MAE" in table_text and executed_mae in table_text

    # --- 9: the reviewer completes the report step with evidence ---------
    plan_listing = page.request.get(f"{BASE_URL}/api/plans").json()
    plan = plan_listing["plans"][0]
    report_step = plan["steps"][2]
    started_step = page.request.post(
        f"{BASE_URL}/api/plans/{plan['id']}/steps/{report_step['id']}/status",
        data=json.dumps({"status": "in_progress"}),
        headers={"Content-Type": "application/json"},
    )
    assert started_step.ok, started_step.text()
    complete = page.request.post(
        f"{BASE_URL}/api/plans/{plan['id']}/steps/{report_step['id']}/status",
        data=json.dumps(
            {
                "status": "done",
                "output": "Report validated by the artifact engine",
                "verification": {
                    "ok": True,
                    "detail": "DOCX opened and numbers match the executed run",
                },
            }
        ),
        headers={"Content-Type": "application/json"},
    )
    assert complete.ok, complete.text()

    # --- 9b: review is explicit — skip the profiling step and give every
    # rubric criterion a real verdict; only then can the plan be completed.
    plan = page.request.get(f"{BASE_URL}/api/plans/{plan['id']}").json()
    for step in plan["steps"]:
        if step["status"] != "pending":
            continue
        skipped = page.request.post(
            f"{BASE_URL}/api/plans/{plan['id']}/steps/{step['id']}/status",
            data=json.dumps({"status": "skipped"}),
            headers={"Content-Type": "application/json"},
        )
        assert skipped.ok, skipped.text()
    for criterion in plan["rubric"]:
        marked = page.request.post(
            f"{BASE_URL}/api/plans/{plan['id']}/rubric/{criterion['id']}",
            data=json.dumps(
                {"status": "met", "evidence": "checked against the delivered files"}
            ),
            headers={"Content-Type": "application/json"},
        )
        assert marked.ok, marked.text()

    finished = page.request.post(
        f"{BASE_URL}/api/plans/{plan['id']}/transition",
        data=json.dumps({"status": "completed"}),
        headers={"Content-Type": "application/json"},
    )
    assert finished.ok, finished.text()

    # --- 8/10: state survives a restart ----------------------------------
    page.goto(f"{BASE_URL}/assignments/{assignment_id}")
    expect(page.get_by_text("Completed", exact=True).first).to_be_visible(
        timeout=10_000
    )

from __future__ import annotations

import json
import os
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.skipif(
    not os.environ.get("KIVORA_E2E_URL"),
    reason="Set KIVORA_E2E_URL to run the browser tests",
)

BASE_URL = os.environ.get("KIVORA_E2E_URL", "")
AXE_PATH = (
    Path(__file__).resolve().parents[2]
    / "web"
    / "node_modules"
    / "axe-core"
    / "axe.min.js"
)


def test_primary_screens_have_no_wcag_aa_violations(page: Page) -> None:
    if not AXE_PATH.is_file():
        pytest.skip("axe-core is not installed in web/node_modules")
    page.add_init_script(path=str(AXE_PATH))
    failures: list[str] = []

    for path in (
        "/",
        "/courses",
        "/assignments",
        "/notes",
        "/upcoming",
        "/calendar",
        "/artifacts",
        "/assistant",
        "/activity",
        "/settings",
        "/help",
        "/setup",
        "/search",
    ):
        page.goto(f"{BASE_URL}{path}")
        page.wait_for_timeout(400)
        violations = page.evaluate(
            """
            async () => {
              const result = await axe.run(document, {
                runOnly: { type: "tag", values: ["wcag2a", "wcag2aa"] },
              });
              return result.violations.map((violation) => ({
                id: violation.id,
                impact: violation.impact,
                help: violation.help,
                nodes: violation.nodes.map((node) => ({
                  target: node.target,
                  summary: node.failureSummary,
                })),
              }));
            }
            """
        )
        for violation in violations:
            targets = ", ".join(
                " ".join(str(part) for part in node["target"])
                for node in violation["nodes"][:3]
            )
            failures.append(
                f"{path}: {violation['id']} ({violation['impact']}) — "
                f"{violation['help']}; targets: {targets}"
            )

    assert not failures, "\n".join(failures)


def test_dark_theme_screens_have_no_axe_violations(page: Page) -> None:
    if not AXE_PATH.is_file():
        pytest.skip("axe-core is not installed in web/node_modules")
    page.add_init_script(path=str(AXE_PATH))
    page.add_init_script("localStorage.setItem('kivora:theme', 'dark')")
    failures: list[str] = []
    for path in (
        "/",
        "/courses",
        "/assignments",
        "/notes",
        "/upcoming",
        "/calendar",
        "/artifacts",
        "/assistant",
        "/activity",
        "/settings",
        "/help",
        "/setup",
        "/search",
    ):
        page.goto(f"{BASE_URL}{path}")
        page.wait_for_timeout(400)
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        violations = page.evaluate(
            """
            async () => {
              const result = await axe.run(document, {
                runOnly: { type: "tag", values: ["wcag2a", "wcag2aa"] },
              });
              return result.violations.map((violation) => ({
                id: violation.id,
                impact: violation.impact,
                help: violation.help,
              }));
            }
            """
        )
        for violation in violations:
            failures.append(
                f"{path}: {violation['id']} ({violation['impact']})"
            )
    assert not failures, "\n".join(failures)


def test_attachment_and_manual_order_screens_have_no_axe_violations(
    page: Page,
) -> None:
    if not AXE_PATH.is_file():
        pytest.skip("axe-core is not installed in web/node_modules")
    page.add_init_script(path=str(AXE_PATH))
    suffix = uuid.uuid4().hex[:8]
    course_id = ""
    note_id = ""
    try:
        course = page.request.post(
            f"{BASE_URL}/api/courses",
            data=json.dumps({"name": f"Axe course {suffix}"}),
            headers={"Content-Type": "application/json"},
        )
        assert course.ok, course.text()
        course_id = course.json()["id"]
        for index in range(2):
            assignment = page.request.post(
                f"{BASE_URL}/api/assignments",
                data=json.dumps(
                    {
                        "course_id": course_id,
                        "title": f"Axe task {index} {suffix}",
                        "due_at": f"2026-11-0{index + 1}T23:59:00+00:00",
                    }
                ),
                headers={"Content-Type": "application/json"},
            )
            assert assignment.ok, assignment.text()
        note = page.request.post(
            f"{BASE_URL}/api/notes",
            data=json.dumps({"title": f"Axe note {suffix}"}),
            headers={"Content-Type": "application/json"},
        )
        assert note.ok, note.text()
        note_id = note.json()["id"]
        for name, content in (
            ("paper.pdf", b"%PDF-1.4\n%%EOF\n"),
            ("notes.txt", b"attachment text"),
        ):
            upload = page.request.post(
                f"{BASE_URL}/api/notes/{note_id}/attachment",
                multipart={
                    "file": {
                        "name": name,
                        "mimeType": "application/pdf"
                        if name.endswith(".pdf")
                        else "text/plain",
                        "buffer": content,
                    }
                },
            )
            assert upload.ok, upload.text()

        failures: list[str] = []
        for theme in ("light", "dark"):
            page.goto(BASE_URL)
            page.evaluate(
                f"localStorage.setItem('kivora:theme', '{theme}')"
            )
            page.goto(f"{BASE_URL}/notes/{note_id}")
            page.wait_for_timeout(300)
            expect(page.locator("html")).to_have_attribute("data-theme", theme)
            expect(page.get_by_text("notes.txt")).to_be_visible()
            violations = page.evaluate(
                """
                async () => {
                  const result = await axe.run(document, {
                    runOnly: { type: "tag", values: ["wcag2a", "wcag2aa"] },
                  });
                  return result.violations.map((violation) => ({
                    id: violation.id,
                    impact: violation.impact,
                    help: violation.help,
                  }));
                }
                """
            )
            for violation in violations:
                failures.append(
                    f"{theme} note: {violation['id']} ({violation['impact']})"
                )

            page.goto(f"{BASE_URL}/courses/{course_id}")
            page.get_by_label("Assignment order").select_option("manual")
            page.wait_for_timeout(200)
            violations = page.evaluate(
                """
                async () => {
                  const result = await axe.run(document, {
                    runOnly: { type: "tag", values: ["wcag2a", "wcag2aa"] },
                  });
                  return result.violations.map((violation) => ({
                    id: violation.id,
                    impact: violation.impact,
                    help: violation.help,
                  }));
                }
                """
            )
            for violation in violations:
                failures.append(
                    f"{theme} course: {violation['id']} ({violation['impact']})"
                )
        assert not failures, "\n".join(failures)

        page.set_viewport_size({"width": 390, "height": 844})
        for path in (f"/notes/{note_id}", f"/courses/{course_id}"):
            page.goto(f"{BASE_URL}{path}")
            page.wait_for_timeout(300)
            overflow = page.evaluate(
                "() => document.documentElement.scrollWidth > window.innerWidth + 1"
            )
            assert not overflow, f"{path} overflows at 390px"
    finally:
        if note_id:
            page.request.delete(f"{BASE_URL}/api/notes/{note_id}")
        if course_id:
            page.request.delete(f"{BASE_URL}/api/courses/{course_id}")


def test_calendar_week_view_has_no_axe_violations(page: Page) -> None:
    if not AXE_PATH.is_file():
        pytest.skip("axe-core is not installed in web/node_modules")
    page.add_init_script(path=str(AXE_PATH))
    suffix = uuid.uuid4().hex[:8]
    course_id = ""
    try:
        course = page.request.post(
            f"{BASE_URL}/api/courses",
            data=json.dumps({"name": f"Axe week {suffix}"}),
            headers={"Content-Type": "application/json"},
        )
        assert course.ok, course.text()
        course_id = course.json()["id"]
        now = datetime.now(UTC)
        # Stay inside the current Monday-based week even on Sundays.
        week_start = (now - timedelta(days=now.weekday())).replace(
            hour=12, minute=0, second=0, microsecond=0
        )
        assignment = page.request.post(
            f"{BASE_URL}/api/assignments",
            data=json.dumps(
                {
                    "course_id": course_id,
                    "title": f"Axe deadline {suffix}",
                    "due_at": (week_start + timedelta(days=2)).isoformat(),
                }
            ),
            headers={"Content-Type": "application/json"},
        )
        assert assignment.ok, assignment.text()

        failures: list[str] = []
        for theme in ("light", "dark"):
            page.goto(BASE_URL)
            page.evaluate(
                f"localStorage.setItem('kivora:theme', '{theme}')"
            )
            page.goto(f"{BASE_URL}/calendar")
            page.get_by_role("button", name="Week", exact=True).click()
            page.wait_for_timeout(400)
            expect(page.get_by_text(f"Axe deadline {suffix}")).to_be_visible()
            violations = page.evaluate(
                """
                async () => {
                  const result = await axe.run(document, {
                    runOnly: { type: "tag", values: ["wcag2a", "wcag2aa"] },
                  });
                  return result.violations.map((violation) => ({
                    id: violation.id,
                    impact: violation.impact,
                    help: violation.help,
                  }));
                }
                """
            )
            for violation in violations:
                failures.append(
                    f"{theme}: {violation['id']} ({violation['impact']})"
                )
        assert not failures, "\n".join(failures)

        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(f"{BASE_URL}/calendar")
        page.get_by_role("button", name="Week", exact=True).click()
        page.wait_for_timeout(300)
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth > window.innerWidth + 1"
        )
        assert not overflow
    finally:
        if course_id:
            page.request.delete(f"{BASE_URL}/api/courses/{course_id}")


def test_plan_card_has_no_axe_violations(page: Page) -> None:
    if not AXE_PATH.is_file():
        pytest.skip("axe-core is not installed in web/node_modules")
    page.add_init_script(path=str(AXE_PATH))
    suffix = uuid.uuid4().hex[:8]
    course_id = ""
    try:
        course = page.request.post(
            f"{BASE_URL}/api/courses",
            data=json.dumps({"name": f"Axe plan {suffix}"}),
            headers={"Content-Type": "application/json"},
        )
        assert course.ok, course.text()
        course_id = course.json()["id"]
        assignment = page.request.post(
            f"{BASE_URL}/api/assignments",
            data=json.dumps(
                {
                    "course_id": course_id,
                    "title": f"Axe plan assignment {suffix}",
                    "due_at": (
                        datetime.now(UTC) + timedelta(days=2)
                    ).isoformat(),
                }
            ),
            headers={"Content-Type": "application/json"},
        )
        assert assignment.ok, assignment.text()
        assignment_id = assignment.json()["id"]
        plan = page.request.post(
            f"{BASE_URL}/api/plans",
            data=json.dumps(
                {
                    "assignment_id": assignment_id,
                    "title": f"Axe plan {suffix}",
                    "goal": "Produce the package.",
                    "steps": [
                        {
                            "title": "Write the report",
                            "acceptance": "The report exists",
                            "deliverable_path": "report.docx",
                            "deliverable_format": "docx",
                        },
                        {
                            "title": "Run the notebook",
                            "depends_on": [0],
                            "acceptance": "The notebook runs",
                            "deliverable_path": "analysis.ipynb",
                            "deliverable_format": "ipynb",
                        },
                    ],
                }
            ),
            headers={"Content-Type": "application/json"},
        )
        assert plan.ok, plan.text()
        approved = page.request.post(
            f"{BASE_URL}/api/plans/{plan.json()['id']}/transition",
            data=json.dumps({"status": "approved"}),
            headers={"Content-Type": "application/json"},
        )
        assert approved.ok, approved.text()

        failures: list[str] = []
        for theme in ("light", "dark"):
            page.goto(BASE_URL)
            page.evaluate(f"localStorage.setItem('kivora:theme', '{theme}')")
            page.goto(f"{BASE_URL}/assignments/{assignment_id}")
            expect(
                page.get_by_role("button", name="Produce package")
            ).to_be_visible(timeout=10_000)
            page.wait_for_timeout(400)
            violations = page.evaluate(
                """
                async () => {
                  const result = await axe.run(document, {
                    runOnly: { type: "tag", values: ["wcag2a", "wcag2aa"] },
                  });
                  return result.violations.map((violation) => ({
                    id: violation.id,
                    impact: violation.impact,
                    help: violation.help,
                  }));
                }
                """
            )
            for violation in violations:
                failures.append(
                    f"{theme}: {violation['id']} ({violation['impact']})"
                )
        assert not failures, "\n".join(failures)
    finally:
        if course_id:
            page.request.delete(f"{BASE_URL}/api/courses/{course_id}")


def test_files_filters_and_collapsed_sidebar_have_no_axe_violations(
    page: Page,
) -> None:
    if not AXE_PATH.is_file():
        pytest.skip("axe-core is not installed in web/node_modules")
    page.add_init_script(path=str(AXE_PATH))
    suffix = uuid.uuid4().hex[:8]
    created = page.request.post(
        f"{BASE_URL}/api/artifacts",
        data=json.dumps(
            {
                "format": "md",
                "title": f"Axe file {suffix}",
                "prompt": "# Axe file\n\nA real paragraph with enough words.",
            }
        ),
        headers={"Content-Type": "application/json"},
    )
    assert created.ok, created.text()
    artifact_id = created.json()["id"]
    try:
        failures: list[str] = []
        for theme in ("light", "dark"):
            page.goto(BASE_URL)
            page.evaluate(
                "(theme) => {"
                "localStorage.setItem('kivora:theme', theme);"
                "localStorage.setItem('kivora:sidebar-collapsed', '0');"
                "}",
                theme,
            )
            page.goto(f"{BASE_URL}/artifacts")
            expect(page.get_by_text(f"Axe file {suffix}")).to_be_visible()
            page.get_by_role("button", name="Collapse sidebar").click()
            expect(page.get_by_role("button", name="Expand sidebar")).to_be_visible()
            page.wait_for_timeout(400)
            violations = page.evaluate(
                """
                async () => {
                  const result = await axe.run(document, {
                    runOnly: { type: "tag", values: ["wcag2a", "wcag2aa"] },
                  });
                  return result.violations.map((violation) => ({
                    id: violation.id,
                    impact: violation.impact,
                    help: violation.help,
                  }));
                }
                """
            )
            for violation in violations:
                failures.append(
                    f"{theme}: {violation['id']} ({violation['impact']})"
                )
        assert not failures, "\n".join(failures)
    finally:
        page.request.delete(f"{BASE_URL}/api/artifacts/{artifact_id}")

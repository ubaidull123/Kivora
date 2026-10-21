from __future__ import annotations

import os
from pathlib import Path

import pytest
from playwright.sync_api import Page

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
        "/activity",
        "/settings",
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

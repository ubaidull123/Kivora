from __future__ import annotations

import os
import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.skipif(
    not os.environ.get("KIVORA_E2E_URL"),
    reason="Set KIVORA_E2E_URL to run the browser tests",
)


FORMAT_VALUES = {
    "PowerPoint": "pptx",
    "Python": "py",
    "Mermaid diagram": "mermaid",
}


def _download(
    page: Page, format_pattern: str, *, mermaid: bool = False
) -> str:
    page.goto(os.environ["KIVORA_E2E_URL"])
    expect(
        page.get_by_role("heading", name=re.compile("Good to see you"))
    ).to_be_visible()

    page.get_by_label("File type").select_option(FORMAT_VALUES[format_pattern])
    if mermaid:
        page.get_by_label("Mermaid source").fill(
            "graph TD\n  A[Assignment] --> B[Break it down]\n  B --> C[File]"
        )
    page.get_by_role("button", name="Create file").click()
    expect(page.get_by_role("link", name="Download", exact=True)).to_be_visible(
        timeout=30_000
    )

    with page.expect_download() as download_info:
        page.get_by_role("link", name="Download", exact=True).click()
    download = download_info.value
    saved_path = download.path()
    assert saved_path is not None
    assert Path(saved_path).stat().st_size > 0
    return download.suggested_filename


def test_creates_powerpoint_python_and_mermaid_files(page: Page) -> None:
    pptx_name = _download(page, "PowerPoint")
    assert pptx_name.endswith(".pptx")

    python_name = _download(page, "Python")
    assert python_name.endswith(".py")

    mermaid_name = _download(page, "Mermaid diagram", mermaid=True)
    assert mermaid_name.endswith(".svg")

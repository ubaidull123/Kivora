"""Support reports keep the reporter's identity with the report."""

from __future__ import annotations

import json

import pytest


def test_report_records_who_filed_it(client, app_context, monkeypatch) -> None:
    """The local copy carries the name and email for a maintainer to follow up."""
    monkeypatch.setenv("KIVORA_SUPPORT_OFFLINE", "1")
    resp = client.post(
        "/api/support/report",
        json={
            "kind": "issue",
            "title": "Quiz button did not open",
            "description": "Clicking Quiz on the course page did nothing.",
            "page": "/courses/1",
            "error_type": "UserReport",
            "reporter_name": "Ada Student",
            "reporter_email": "Ada@Example.com",
        },
    )
    assert resp.status_code == 201, resp.text

    record = json.loads(
        (app_context.paths.root / "support-reports.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()[-1]
    )
    assert record["reporter_name"] == "Ada Student"
    # Addresses are normalised so duplicates are easy to spot.
    assert record["reporter_email"] == "ada@example.com"
    assert record["page"] == "/courses/1"


def test_report_without_identity_is_allowed(client, app_context, monkeypatch) -> None:
    """Signed-out users can still report; nothing is invented for them."""
    monkeypatch.setenv("KIVORA_SUPPORT_OFFLINE", "1")
    resp = client.post(
        "/api/support/report",
        json={
            "kind": "suggestion",
            "title": "Add flashcard shortcuts",
            "description": "Allow pressing spacebar to flip cards quickly.",
            "page": "/help",
            "error_type": "Suggestion",
        },
    )
    assert resp.status_code == 201, resp.text
    record = json.loads(
        (app_context.paths.root / "support-reports.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()[-1]
    )
    assert record["reporter_name"] == ""
    assert record["reporter_email"] == ""


@pytest.mark.parametrize(
    "field,value",
    [
        ("title", "ab"),
        ("description", "short"),
        ("reporter_email", "x" * 255),
    ],
)
def test_report_rejects_bad_input(client, field: str, value: str) -> None:
    payload = {
        "kind": "issue",
        "title": "A real summary",
        "description": "A description long enough to be useful.",
        "page": "/",
        "error_type": "UserReport",
    }
    payload[field] = value
    resp = client.post("/api/support/report", json=payload)
    assert resp.status_code == 422, resp.text

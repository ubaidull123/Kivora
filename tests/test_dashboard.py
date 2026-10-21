from __future__ import annotations

import calendar as calendar_module
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from kivora.core.context import AppContext
from kivora.models import Note


def _set_timezone(client: TestClient, timezone: str) -> None:
    response = client.put("/api/config", json={"timezone": timezone})
    assert response.status_code == 200, response.text


def test_upcoming_groups_assignments_by_local_day(
    client: TestClient, course_factory, assignment_factory
) -> None:
    _set_timezone(client, "UTC")
    today = datetime.now(UTC).date()
    course = course_factory()
    assignment_factory(
        course["id"],
        title="Due today",
        due_at=datetime.combine(today, time(12), tzinfo=UTC).isoformat(),
    )
    assignment_factory(
        course["id"],
        title="Due tomorrow",
        due_at=datetime.combine(
            today + timedelta(days=1), time(12), tzinfo=UTC
        ).isoformat(),
    )

    response = client.get("/api/upcoming", params={"days": 7})
    assert response.status_code == 200
    body = response.json()
    assert body["timezone"] == "UTC"
    assert len(body["days"]) == 7
    assert body["days"][0]["date"] == today.isoformat()
    assert [item["title"] for item in body["days"][0]["items"]] == ["Due today"]
    assert [item["title"] for item in body["days"][1]["items"]] == [
        "Due tomorrow"
    ]


def test_dashboard_returns_today_counts_and_recent_notes(
    client: TestClient,
    app_context: AppContext,
    course_factory,
    assignment_factory,
) -> None:
    _set_timezone(client, "UTC")
    today = datetime.now(UTC).date()
    course = course_factory()
    assignment_factory(
        course["id"],
        title="Due today",
        due_at=datetime.combine(today, time(12), tzinfo=UTC).isoformat(),
    )
    assignment_factory(
        course["id"],
        title="Due tomorrow",
        due_at=datetime.combine(
            today + timedelta(days=1), time(12), tzinfo=UTC
        ).isoformat(),
    )

    with app_context.db.session() as session:
        session.add(
            Note(
                course_id=course["id"],
                title="Week 1 notes",
                body="What is computation?",
            )
        )
        session.commit()

    response = client.get("/api/dashboard")
    assert response.status_code == 200
    body = response.json()
    assert body["timezone"] == "UTC"
    assert [item["title"] for item in body["today"]] == ["Due today"]
    assert len(body["next_days"]) == 7
    assert body["counts"] == {
        "courses": 1,
        "assignments": 2,
        "due_this_week": 2,
    }
    assert [note["title"] for note in body["recent_notes"]] == ["Week 1 notes"]
    assert body["recent_notes"][0]["course_name"] == "CS 101"


def test_dashboard_groups_by_the_profile_timezone(
    client: TestClient, course_factory, assignment_factory
) -> None:
    _set_timezone(client, "America/Toronto")
    timezone = ZoneInfo("America/Toronto")
    today = datetime.now(timezone).date()
    local_due = datetime.combine(today, time(23, 30), tzinfo=timezone)
    due_utc = local_due.astimezone(UTC)

    course = course_factory()
    assignment_factory(
        course["id"], title="Late local", due_at=due_utc.isoformat()
    )

    body = client.get("/api/dashboard").json()
    assert body["timezone"] == "America/Toronto"
    assert [item["title"] for item in body["today"]] == ["Late local"]


def test_calendar_returns_every_day_of_the_month(
    client: TestClient, course_factory, assignment_factory
) -> None:
    _set_timezone(client, "UTC")
    today = datetime.now(UTC).date()
    month = today.strftime("%Y-%m")
    day_fifteen = today.replace(day=15)
    course = course_factory()
    assignment_factory(
        course["id"],
        title="Mid-month deadline",
        due_at=datetime.combine(day_fifteen, time(12), tzinfo=UTC).isoformat(),
    )

    response = client.get("/api/calendar", params={"month": month})
    assert response.status_code == 200
    body = response.json()
    expected_days = calendar_module.monthrange(today.year, today.month)[1]
    assert len(body["days"]) == expected_days
    selected = next(
        item for item in body["days"] if item["date"] == day_fifteen.isoformat()
    )
    assert selected["count"] == 1
    assert selected["items"][0]["title"] == "Mid-month deadline"


def test_invalid_dashboard_queries(client: TestClient) -> None:
    assert client.get("/api/calendar", params={"month": "2026-13"}).status_code == 422
    assert client.get("/api/calendar", params={"month": "October"}).status_code == 422
    assert client.get("/api/upcoming", params={"days": 0}).status_code == 422
    assert client.get("/api/upcoming", params={"days": 61}).status_code == 422


def test_invalid_timezone_is_rejected(client: TestClient) -> None:
    response = client.put("/api/config", json={"timezone": "Mars/Olympus"})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_config"


def test_calendar_range_spans_weeks_and_timezones(
    client: TestClient, course_factory, assignment_factory
) -> None:
    _set_timezone(client, "America/Toronto")
    timezone = ZoneInfo("America/Toronto")
    start = datetime(2026, 10, 19, tzinfo=UTC).date()
    due = datetime(2026, 10, 21, 23, 30, tzinfo=timezone).astimezone(UTC)
    course = course_factory()
    assignment_factory(course["id"], title="Late night", due_at=due.isoformat())

    response = client.get(
        "/api/calendar/range", params={"start": start.isoformat(), "days": 7}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["timezone"] == "America/Toronto"
    assert len(body["days"]) == 7
    assert body["days"][0]["date"] == "2026-10-19"
    assert body["days"][2]["date"] == "2026-10-21"
    assert [item["title"] for item in body["days"][2]["items"]] == ["Late night"]
    assert client.get(
        "/api/calendar/range", params={"start": start.isoformat(), "days": 63}
    ).status_code == 422

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta

from fastapi.testclient import TestClient


def test_assignment_crud_with_checklist(
    client: TestClient, course_factory, assignment_factory
) -> None:
    course = course_factory()
    assignment = assignment_factory(
        course["id"],
        title="Problem set 1",
        checklist=["Read chapter 1", "Answer questions"],
    )

    assert assignment["course_name"] == "CS 101"
    assert assignment["course_color"] == "#2563EB"
    assert assignment["status"] == "todo"
    assert assignment["priority"] == "med"
    assert [item["text"] for item in assignment["checklist"]] == [
        "Read chapter 1",
        "Answer questions",
    ]

    fetched = client.get(f"/api/assignments/{assignment['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["checklist"][0]["done"] is False

    updated = client.patch(
        f"/api/assignments/{assignment['id']}",
        json={
            "title": "Problem set 1 (revised)",
            "description": "Updated brief",
            "priority": "high",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Problem set 1 (revised)"
    assert updated.json()["priority"] == "high"

    status_response = client.patch(
        f"/api/assignments/{assignment['id']}/status",
        json={"status": "doing"},
    )
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "doing"

    listed = client.get("/api/assignments").json()
    assert len(listed) == 1
    assert listed[0]["checklist_done"] == 0
    assert listed[0]["checklist_total"] == 2

    added = client.post(
        f"/api/assignments/{assignment['id']}/checklist",
        json={"text": "Submit on time"},
    )
    assert added.status_code == 201
    item_id = added.json()["id"]

    toggled = client.patch(
        f"/api/assignments/{assignment['id']}/checklist/{item_id}",
        json={"done": True, "text": "Submit early"},
    )
    assert toggled.status_code == 200
    assert toggled.json()["done"] is True
    assert toggled.json()["text"] == "Submit early"

    assert (
        client.delete(
            f"/api/assignments/{assignment['id']}/checklist/{item_id}"
        ).status_code
        == 204
    )
    assert (
        client.patch(
            f"/api/assignments/{assignment['id']}/checklist/{item_id}",
            json={"done": True},
        ).status_code
        == 404
    )

    assert client.delete(f"/api/assignments/{assignment['id']}").status_code == 204
    assert client.get(f"/api/assignments/{assignment['id']}").status_code == 404
    assert client.get("/api/assignments").json() == []


def test_assignment_filters(
    client: TestClient, course_factory, assignment_factory
) -> None:
    first_course = course_factory(name="CS 101")
    second_course = course_factory(name="PHIL 210")
    today = datetime.now(UTC).date()
    tomorrow = datetime.combine(today + timedelta(days=1), time(12), tzinfo=UTC)
    next_week = datetime.combine(today + timedelta(days=5), time(12), tzinfo=UTC)

    assignment_factory(
        first_course["id"], title="Tomorrow", due_at=tomorrow.isoformat()
    )
    assignment_factory(
        first_course["id"], title="Next week", due_at=next_week.isoformat()
    )
    assignment_factory(
        second_course["id"], title="Other course", due_at=tomorrow.isoformat()
    )

    by_course = client.get(
        "/api/assignments", params={"course_id": first_course["id"]}
    ).json()
    assert {item["title"] for item in by_course} == {"Tomorrow", "Next week"}

    by_status = client.get("/api/assignments", params={"status": "doing"}).json()
    assert by_status == []

    by_date = client.get(
        "/api/assignments",
        params={
            "from_date": tomorrow.date().isoformat(),
            "to_date": tomorrow.date().isoformat(),
        },
    ).json()
    assert {item["title"] for item in by_date} == {"Tomorrow", "Other course"}


def test_duplicate_assignment_title_is_rejected(
    client: TestClient, course_factory, assignment_factory
) -> None:
    course = course_factory()
    assignment_factory(course["id"], title="Problem set 1")
    response = client.post(
        "/api/assignments",
        json={
            "course_id": course["id"],
            "title": "problem set 1",
            "due_at": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "duplicate_assignment"


def test_assignment_requires_an_existing_course(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/assignments",
        json={
            "course_id": "missing",
            "title": "Problem set",
            "due_at": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
        },
    )
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "course_not_found"


def test_assignment_validation(
    client: TestClient, course_factory
) -> None:
    course = course_factory()
    base = {
        "course_id": course["id"],
        "title": "Problem set",
        "due_at": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
    }

    naive = client.post(
        "/api/assignments",
        json={**base, "due_at": datetime.now().isoformat()},
    )
    assert naive.status_code == 422

    bad_timezone = client.post(
        "/api/assignments",
        json={**base, "timezone": "Mars/Olympus"},
    )
    assert bad_timezone.status_code == 422
    assert bad_timezone.json()["detail"]["code"] == "invalid_assignment"

    empty_title = client.post(
        "/api/assignments", json={**base, "title": "   "}
    )
    assert empty_title.status_code == 422
    assert empty_title.json()["detail"]["code"] == "invalid_assignment"

    bad_status = client.post(
        "/api/assignments", json={**base, "status": "later"}
    )
    assert bad_status.status_code == 422


def test_past_due_dates_are_allowed(
    client: TestClient, course_factory
) -> None:
    course = course_factory()
    response = client.post(
        "/api/assignments",
        json={
            "course_id": course["id"],
            "title": "Late submission",
            "due_at": (datetime.now(UTC) - timedelta(days=2)).isoformat(),
        },
    )
    assert response.status_code == 201


def test_blank_checklist_text_is_rejected(
    client: TestClient, course_factory, assignment_factory
) -> None:
    course = course_factory()
    assignment = assignment_factory(course["id"])
    response = client.post(
        f"/api/assignments/{assignment['id']}/checklist",
        json={"text": "   "},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_assignment"


def test_checklist_item_belongs_to_the_assignment(
    client: TestClient, course_factory, assignment_factory
) -> None:
    course = course_factory()
    first = assignment_factory(course["id"], title="First")
    second = assignment_factory(course["id"], title="Second")
    item = client.post(
        f"/api/assignments/{first['id']}/checklist",
        json={"text": "Only on first"},
    ).json()

    response = client.patch(
        f"/api/assignments/{second['id']}/checklist/{item['id']}",
        json={"done": True},
    )
    assert response.status_code == 404


def test_assignment_delete_is_soft(
    client: TestClient, app_context, course_factory, assignment_factory
) -> None:
    course = course_factory()
    assignment = assignment_factory(course["id"])
    assert client.delete(f"/api/assignments/{assignment['id']}").status_code == 204
    assert client.get("/api/assignments").json() == []

    from kivora.models import Assignment

    with app_context.db.session() as session:
        stored = session.get(Assignment, assignment["id"])
        assert stored is not None
        assert stored.deleted_at is not None


def test_reorder_assignments_persists_positions(
    client: TestClient, course_factory, assignment_factory
) -> None:
    course = course_factory()
    other = course_factory(name="PHIL 210")
    first = assignment_factory(course["id"], title="First")
    second = assignment_factory(course["id"], title="Second")
    third = assignment_factory(course["id"], title="Third")
    foreign = assignment_factory(other["id"], title="Foreign")

    reordered = client.put(
        "/api/assignments/order",
        json={
            "course_id": course["id"],
            "assignment_ids": [third["id"], first["id"], second["id"]],
        },
    )
    assert reordered.status_code == 204, reordered.text

    fetched = {
        item["id"]: item
        for item in client.get(
            "/api/assignments", params={"course_id": course["id"]}
        ).json()
    }
    assert fetched[third["id"]]["position"] == 0
    assert fetched[first["id"]]["position"] == 1
    assert fetched[second["id"]]["position"] == 2

    missing = client.put(
        "/api/assignments/order",
        json={"course_id": course["id"], "assignment_ids": [third["id"]]},
    )
    assert missing.status_code == 422
    assert missing.json()["detail"]["code"] == "invalid_assignment"

    wrong_course = client.put(
        "/api/assignments/order",
        json={
            "course_id": course["id"],
            "assignment_ids": [third["id"], first["id"], foreign["id"]],
        },
    )
    assert wrong_course.status_code == 422

    duplicate = client.put(
        "/api/assignments/order",
        json={
            "course_id": course["id"],
            "assignment_ids": [third["id"], third["id"], first["id"]],
        },
    )
    assert duplicate.status_code == 422

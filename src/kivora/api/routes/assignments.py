from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from kivora.api.deps import get_context
from kivora.core.context import AppContext
from kivora.schemas import (
    AssignmentCreate,
    AssignmentOut,
    AssignmentReorder,
    AssignmentStatus,
    AssignmentSummary,
    AssignmentUpdate,
    ChecklistItemCreate,
    ChecklistItemOut,
    ChecklistItemUpdate,
    StatusUpdate,
)
from kivora.services.assignments import (
    AssignmentNotFoundError,
    AssignmentService,
    AssignmentValidationError,
    DuplicateAssignmentError,
)
from kivora.services.courses import CourseNotFoundError

router = APIRouter()


def _service(context: AppContext = Depends(get_context)) -> AssignmentService:
    return AssignmentService(context)


def _not_found(code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"code": code, "message": message},
    )


def _invalid(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail={"code": "invalid_assignment", "message": message},
    )


@router.get("/assignments", response_model=list[AssignmentSummary])
def list_assignments(
    course_id: str | None = Query(default=None),
    assignment_status: AssignmentStatus | None = Query(default=None, alias="status"),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    service: AssignmentService = Depends(_service),
) -> list[AssignmentSummary]:
    return service.list(
        course_id=course_id,
        status=assignment_status,
        from_date=from_date,
        to_date=to_date,
    )


@router.put("/assignments/order", status_code=status.HTTP_204_NO_CONTENT)
def reorder_assignments(
    payload: AssignmentReorder,
    service: AssignmentService = Depends(_service),
) -> Response:
    try:
        service.reorder(payload.course_id, payload.assignment_ids)
    except CourseNotFoundError as exc:
        raise _not_found("course_not_found", "Course not found") from exc
    except AssignmentValidationError as exc:
        raise _invalid(str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/assignments", response_model=AssignmentOut, status_code=status.HTTP_201_CREATED
)
def create_assignment(
    payload: AssignmentCreate, service: AssignmentService = Depends(_service)
) -> AssignmentOut:
    try:
        return service.create(payload)
    except CourseNotFoundError as exc:
        raise _not_found("course_not_found", "Course not found") from exc
    except DuplicateAssignmentError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "duplicate_assignment",
                "message": str(exc),
            },
        ) from exc
    except AssignmentValidationError as exc:
        raise _invalid(str(exc)) from exc


@router.get("/assignments/{assignment_id}", response_model=AssignmentOut)
def get_assignment(
    assignment_id: str, service: AssignmentService = Depends(_service)
) -> AssignmentOut:
    try:
        return service.get(assignment_id)
    except AssignmentNotFoundError as exc:
        raise _not_found("assignment_not_found", "Assignment not found") from exc


@router.patch("/assignments/{assignment_id}", response_model=AssignmentOut)
def update_assignment(
    assignment_id: str,
    payload: AssignmentUpdate,
    service: AssignmentService = Depends(_service),
) -> AssignmentOut:
    try:
        return service.update(assignment_id, payload)
    except AssignmentNotFoundError as exc:
        raise _not_found("assignment_not_found", "Assignment not found") from exc
    except CourseNotFoundError as exc:
        raise _not_found("course_not_found", "Course not found") from exc
    except DuplicateAssignmentError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "duplicate_assignment",
                "message": str(exc),
            },
        ) from exc
    except AssignmentValidationError as exc:
        raise _invalid(str(exc)) from exc


@router.delete("/assignments/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_assignment(
    assignment_id: str, service: AssignmentService = Depends(_service)
) -> Response:
    try:
        service.delete(assignment_id)
    except AssignmentNotFoundError as exc:
        raise _not_found("assignment_not_found", "Assignment not found") from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/assignments/{assignment_id}/status", response_model=AssignmentOut)
def set_assignment_status(
    assignment_id: str,
    payload: StatusUpdate,
    service: AssignmentService = Depends(_service),
) -> AssignmentOut:
    try:
        return service.set_status(assignment_id, payload.status)
    except AssignmentNotFoundError as exc:
        raise _not_found("assignment_not_found", "Assignment not found") from exc


@router.post(
    "/assignments/{assignment_id}/checklist",
    response_model=ChecklistItemOut,
    status_code=status.HTTP_201_CREATED,
)
def add_checklist_item(
    assignment_id: str,
    payload: ChecklistItemCreate,
    service: AssignmentService = Depends(_service),
) -> ChecklistItemOut:
    try:
        return service.add_checklist_item(assignment_id, payload)
    except AssignmentNotFoundError as exc:
        raise _not_found("assignment_not_found", "Assignment not found") from exc
    except AssignmentValidationError as exc:
        raise _invalid(str(exc)) from exc


@router.patch(
    "/assignments/{assignment_id}/checklist/{item_id}",
    response_model=ChecklistItemOut,
)
def update_checklist_item(
    assignment_id: str,
    item_id: str,
    payload: ChecklistItemUpdate,
    service: AssignmentService = Depends(_service),
) -> ChecklistItemOut:
    try:
        return service.update_checklist_item(assignment_id, item_id, payload)
    except AssignmentNotFoundError as exc:
        raise _not_found("checklist_item_not_found", "Checklist item not found") from exc
    except AssignmentValidationError as exc:
        raise _invalid(str(exc)) from exc


@router.delete(
    "/assignments/{assignment_id}/checklist/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_checklist_item(
    assignment_id: str,
    item_id: str,
    service: AssignmentService = Depends(_service),
) -> Response:
    try:
        service.delete_checklist_item(assignment_id, item_id)
    except AssignmentNotFoundError as exc:
        raise _not_found("checklist_item_not_found", "Checklist item not found") from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status

from kivora.api.deps import get_context
from kivora.core.context import AppContext
from kivora.schemas import CourseCreate, CourseOut, CourseUpdate
from kivora.services.courses import (
    CourseNotFoundError,
    CourseService,
    CourseValidationError,
    DuplicateCourseError,
)

router = APIRouter()


def _service(context: AppContext = Depends(get_context)) -> CourseService:
    return CourseService(context)


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"code": "course_not_found", "message": "Course not found"},
    )


def _duplicate() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={
            "code": "duplicate_course",
            "message": "A course with that name already exists",
        },
    )


def _invalid(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail={"code": "invalid_course", "message": message},
    )


@router.get("/courses", response_model=list[CourseOut])
def list_courses(service: CourseService = Depends(_service)) -> list[CourseOut]:
    return service.list()


@router.post("/courses", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
def create_course(
    payload: CourseCreate, service: CourseService = Depends(_service)
) -> CourseOut:
    try:
        return service.create(payload)
    except DuplicateCourseError as exc:
        raise _duplicate() from exc
    except CourseValidationError as exc:
        raise _invalid(str(exc)) from exc


@router.get("/courses/{course_id}", response_model=CourseOut)
def get_course(
    course_id: str, service: CourseService = Depends(_service)
) -> CourseOut:
    try:
        return service.get(course_id)
    except CourseNotFoundError as exc:
        raise _not_found() from exc


@router.patch("/courses/{course_id}", response_model=CourseOut)
def update_course(
    course_id: str,
    payload: CourseUpdate,
    service: CourseService = Depends(_service),
) -> CourseOut:
    try:
        return service.update(course_id, payload)
    except CourseNotFoundError as exc:
        raise _not_found() from exc
    except DuplicateCourseError as exc:
        raise _duplicate() from exc
    except CourseValidationError as exc:
        raise _invalid(str(exc)) from exc


@router.delete("/courses/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(
    course_id: str, service: CourseService = Depends(_service)
) -> Response:
    try:
        service.delete(course_id)
    except CourseNotFoundError as exc:
        raise _not_found() from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)

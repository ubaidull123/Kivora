from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from kivora.api.deps import get_context
from kivora.core.context import AppContext
from kivora.schemas import (
    NoteCreate,
    NoteOut,
    NoteSummary,
    NoteSummaryRecordOut,
    NoteUpdate,
)
from kivora.services.notes import (
    NoteNotFoundError,
    NoteService,
    NoteStaleError,
    NoteTooLargeError,
    NoteValidationError,
)

router = APIRouter()


def _service(context: AppContext = Depends(get_context)) -> NoteService:
    return NoteService(context)


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"code": "note_not_found", "message": "Note not found"},
    )


@router.get("/notes", response_model=list[NoteSummary])
def list_notes(
    course_id: str | None = Query(default=None),
    assignment_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    service: NoteService = Depends(_service),
) -> list[NoteSummary]:
    return service.list(
        course_id=course_id,
        assignment_id=assignment_id,
        limit=limit,
    )


@router.post("/notes", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
def create_note(
    payload: NoteCreate, service: NoteService = Depends(_service)
) -> NoteOut:
    try:
        return service.create(payload)
    except NoteTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail={"code": "note_too_large", "message": str(exc)},
        ) from exc
    except NoteValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "invalid_note", "message": str(exc)},
        ) from exc


@router.get(
    "/notes/{note_id}/summaries", response_model=list[NoteSummaryRecordOut]
)
def list_summaries(
    note_id: str,
    limit: int = Query(default=20, ge=1, le=50),
    service: NoteService = Depends(_service),
) -> list[NoteSummaryRecordOut]:
    try:
        return service.list_summaries(note_id, limit=limit)
    except NoteNotFoundError as exc:
        raise _not_found() from exc


@router.get("/notes/{note_id}", response_model=NoteOut)
def get_note(
    note_id: str, service: NoteService = Depends(_service)
) -> NoteOut:
    try:
        return service.get(note_id)
    except NoteNotFoundError as exc:
        raise _not_found() from exc


@router.patch("/notes/{note_id}", response_model=NoteOut)
def update_note(
    note_id: str,
    payload: NoteUpdate,
    service: NoteService = Depends(_service),
) -> NoteOut:
    try:
        return service.update(note_id, payload)
    except NoteNotFoundError as exc:
        raise _not_found() from exc
    except NoteStaleError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "stale_note",
                "message": "This note changed elsewhere. Reload the saved version.",
                "server_version": exc.server_version,
                "server_body": exc.server_body,
            },
        ) from exc
    except NoteTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail={"code": "note_too_large", "message": str(exc)},
        ) from exc
    except NoteValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "invalid_note", "message": str(exc)},
        ) from exc


@router.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(
    note_id: str, service: NoteService = Depends(_service)
) -> Response:
    try:
        service.delete(note_id)
    except NoteNotFoundError as exc:
        raise _not_found() from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)

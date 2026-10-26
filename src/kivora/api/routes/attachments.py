from __future__ import annotations

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse

from kivora.api.deps import get_context
from kivora.core.context import AppContext
from kivora.schemas import AttachmentOut
from kivora.services.attachments import (
    AttachmentLimitError,
    AttachmentNotFoundError,
    AttachmentService,
    AttachmentTooLargeError,
    AttachmentValidationError,
)

router = APIRouter()


def _service(context: AppContext = Depends(get_context)) -> AttachmentService:
    return AttachmentService(context)


def _not_found(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"code": "attachment_not_found", "message": message},
    )


@router.post(
    "/notes/{note_id}/attachment",
    response_model=AttachmentOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_attachment(
    note_id: str,
    file: UploadFile = File(...),
    service: AttachmentService = Depends(_service),
) -> AttachmentOut:
    try:
        return await service.upload_to_note(note_id, file)
    except AttachmentNotFoundError as exc:
        raise _not_found("Note not found") from exc
    except AttachmentLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "attachment_limit", "message": str(exc)},
        ) from exc
    except AttachmentTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail={"code": "attachment_too_large", "message": str(exc)},
        ) from exc
    except AttachmentValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail={"code": "unsupported_attachment", "message": str(exc)},
        ) from exc


@router.post(
    "/attachments",
    response_model=AttachmentOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_target_attachment(
    file: UploadFile = File(...),
    target_type: str = Form(..., pattern="^(note|course|assignment|conversation)$"),
    target_id: str = Form(...),
    purpose: str = Form(default="reference"),
    service: AttachmentService = Depends(_service),
) -> AttachmentOut:
    try:
        return await service.upload(target_type, target_id, file, purpose)
    except AttachmentNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "attachment_target_not_found", "message": str(exc)},
        ) from exc
    except AttachmentLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "attachment_limit", "message": str(exc)},
        ) from exc
    except AttachmentTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail={"code": "attachment_too_large", "message": str(exc)},
        ) from exc
    except AttachmentValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail={"code": "unsupported_attachment", "message": str(exc)},
        ) from exc


@router.get("/attachments", response_model=list[AttachmentOut])
def list_target_attachments(
    target_type: str = Query(...),
    target_id: str = Query(...),
    service: AttachmentService = Depends(_service),
) -> list[AttachmentOut]:
    try:
        return service.list_for_target(target_type, target_id)
    except AttachmentNotFoundError as exc:
        raise _not_found(str(exc)) from exc


@router.get("/notes/{note_id}/attachments", response_model=list[AttachmentOut])
def list_attachments(
    note_id: str, service: AttachmentService = Depends(_service)
) -> list[AttachmentOut]:
    try:
        return service.list_for_note(note_id)
    except AttachmentNotFoundError as exc:
        raise _not_found("Note not found") from exc


@router.get("/notes/{note_id}/attachment", response_model=AttachmentOut)
def get_attachment(
    note_id: str, service: AttachmentService = Depends(_service)
) -> AttachmentOut:
    try:
        return service.get_for_note(note_id)
    except AttachmentNotFoundError as exc:
        raise _not_found(str(exc)) from exc


@router.delete(
    "/notes/{note_id}/attachment", status_code=status.HTTP_204_NO_CONTENT
)
def delete_attachment(
    note_id: str, service: AttachmentService = Depends(_service)
) -> Response:
    try:
        service.delete_for_note(note_id)
    except AttachmentNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/attachments/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_attachment_by_id(
    attachment_id: str, service: AttachmentService = Depends(_service)
) -> Response:
    try:
        service.delete(attachment_id)
    except AttachmentNotFoundError as exc:
        raise _not_found(str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/attachments/{attachment_id}/blob")
def download_attachment(
    attachment_id: str,
    inline: bool = Query(default=False),
    service: AttachmentService = Depends(_service),
) -> FileResponse:
    try:
        attachment, path = service.path_for(attachment_id)
    except AttachmentValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "invalid_attachment_path", "message": str(exc)},
        ) from exc
    except AttachmentNotFoundError as exc:
        raise _not_found(str(exc)) from exc

    return FileResponse(
        path,
        media_type=attachment.mime,
        filename=attachment.file_name,
        content_disposition_type="inline" if inline else "attachment",
    )

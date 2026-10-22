from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, Response

from kivora.api.deps import get_context
from kivora.core.context import AppContext
from kivora.schemas import (
    BackupOut,
    DataCounts,
    DataSummaryOut,
    ImportResultOut,
    ResetRequest,
    RestoreResultOut,
)
from kivora.services import data as data_service

router = APIRouter()


def _import_error(exc: data_service.DataImportError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail={
            "code": "invalid_import",
            "message": "The import has errors. Nothing was written.",
            "errors": exc.errors,
        },
    )


@router.get("/data/summary", response_model=DataSummaryOut)
def summary(context: AppContext = Depends(get_context)) -> DataSummaryOut:
    export = data_service.build_export(context)
    return DataSummaryOut(
        counts=DataCounts(**export["counts"]),
        backups=[BackupOut(**item) for item in data_service.list_backups(context)],
        reset_phrase=data_service.RESET_PHRASE,
    )


@router.get("/data/export/json")
def export_json(
    include_files: bool = Query(default=False),
    context: AppContext = Depends(get_context),
) -> Response:
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    suffix = "-with-files" if include_files else ""
    return Response(
        content=data_service.export_json_bytes(
            context, include_files=include_files
        ),
        media_type="application/json",
        headers={
            "Content-Disposition": (
                f'attachment; filename="kivora-export-{stamp}{suffix}.json"'
            )
        },
    )


@router.get("/data/export/csv")
def export_csv(context: AppContext = Depends(get_context)) -> Response:
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    return Response(
        content=data_service.export_assignments_csv(context),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="kivora-assignments-{stamp}.csv"'
        },
    )


@router.get("/data/export/zip")
def export_zip(context: AppContext = Depends(get_context)) -> Response:
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    return Response(
        content=data_service.export_zip_bytes(context),
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="kivora-export-{stamp}.zip"'
        },
    )


@router.post("/data/import", response_model=ImportResultOut)
async def import_data(
    file: UploadFile = File(...),
    dry_run: bool = Query(default=False),
    context: AppContext = Depends(get_context),
) -> ImportResultOut:
    content = await file.read(data_service.MAX_IMPORT_BYTES + 1)
    try:
        result = data_service.import_file(
            context,
            content,
            file.filename or "",
            dry_run=dry_run,
        )
    except data_service.DataImportError as exc:
        raise _import_error(exc) from exc
    return ImportResultOut(**result.as_dict())


@router.get("/data/backups", response_model=list[BackupOut])
def list_backups(context: AppContext = Depends(get_context)) -> list[BackupOut]:
    return [BackupOut(**item) for item in data_service.list_backups(context)]


@router.post("/data/backup", response_model=BackupOut, status_code=201)
def create_backup(context: AppContext = Depends(get_context)) -> BackupOut:
    return BackupOut(**data_service.create_backup(context))


@router.delete("/data/backups/{name}", status_code=status.HTTP_204_NO_CONTENT)
def delete_backup(name: str, context: AppContext = Depends(get_context)) -> Response:
    try:
        data_service.delete_backup(context, name)
    except data_service.DataRestoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "backup_not_found", "message": str(exc)},
        ) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/data/backups/{name}")
def download_backup(
    name: str, context: AppContext = Depends(get_context)
) -> FileResponse:
    try:
        path = data_service.backup_path(context, name)
    except data_service.DataRestoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "backup_not_found", "message": str(exc)},
        ) from exc
    return FileResponse(
        path,
        media_type="application/zip",
        filename=name,
        content_disposition_type="attachment",
    )


@router.post("/data/restore", response_model=RestoreResultOut)
async def restore_data(
    file: UploadFile = File(...),
    context: AppContext = Depends(get_context),
) -> RestoreResultOut:
    content = await file.read(data_service.MAX_BACKUP_BYTES + 1)
    try:
        result = data_service.restore_backup(context, content)
    except data_service.DataRestoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "invalid_backup", "message": str(exc)},
        ) from exc
    return RestoreResultOut(**result)


@router.post("/data/reset", response_model=DataSummaryOut)
def reset_data(
    request: ResetRequest, context: AppContext = Depends(get_context)
) -> DataSummaryOut:
    try:
        data_service.reset_data(context, request.confirmation)
    except data_service.DataError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "reset_confirmation_required", "message": str(exc)},
        ) from exc
    export = data_service.build_export(context)
    return DataSummaryOut(
        counts=DataCounts(**export["counts"]),
        backups=[],
        reset_phrase=data_service.RESET_PHRASE,
    )

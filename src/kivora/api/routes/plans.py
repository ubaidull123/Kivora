from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from kivora.api.deps import get_context
from kivora.core.context import AppContext
from kivora.schemas import (
    ArtifactOut,
    PackageOut,
    PlanCreate,
    PlanListOut,
    PlanOut,
    PlanPatch,
    PlanStepIn,
    PlanStepPatch,
    PlanStepRunsOut,
    StepStatusUpdate,
)
from kivora.services.packaging import (
    PackageError,
    PackageNotFoundError,
    PackagingService,
)
from kivora.services.plans import (
    PlanConflictError,
    PlanNotFoundError,
    PlanService,
    PlanValidationError,
)

router = APIRouter()


def _service(context: AppContext = Depends(get_context)) -> PlanService:
    return PlanService(context)


def _error(exc: Exception) -> HTTPException:
    if isinstance(exc, PlanNotFoundError):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "plan_not_found", "message": str(exc)},
        )
    if isinstance(exc, PlanConflictError):
        return HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "plan_conflict", "message": str(exc)},
        )
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail={"code": "invalid_plan", "message": str(exc)},
    )


@router.post("/plans", response_model=PlanOut, status_code=status.HTTP_201_CREATED)
def create_plan(
    payload: PlanCreate, service: PlanService = Depends(_service)
) -> PlanOut:
    try:
        return service.create(payload)
    except (PlanNotFoundError, PlanValidationError) as exc:
        raise _error(exc) from exc


@router.get("/plans", response_model=PlanListOut)
def list_plans(
    assignment_id: str | None = Query(default=None, max_length=26),
    service: PlanService = Depends(_service),
) -> PlanListOut:
    plans = service.list_plans(assignment_id)
    return PlanListOut(plans=plans, total=len(plans))


@router.get("/plans/{plan_id}", response_model=PlanOut)
def get_plan(plan_id: str, service: PlanService = Depends(_service)) -> PlanOut:
    try:
        return service.get_plan(plan_id)
    except PlanNotFoundError as exc:
        raise _error(exc) from exc


@router.patch("/plans/{plan_id}", response_model=PlanOut)
def patch_plan(
    plan_id: str, payload: PlanPatch, service: PlanService = Depends(_service)
) -> PlanOut:
    try:
        return service.patch(plan_id, payload)
    except (PlanNotFoundError, PlanConflictError, PlanValidationError) as exc:
        raise _error(exc) from exc


@router.put("/plans/{plan_id}/steps", response_model=PlanOut)
def replace_steps(
    plan_id: str,
    steps: list[PlanStepIn],
    service: PlanService = Depends(_service),
) -> PlanOut:
    try:
        return service.replace_steps(plan_id, steps)
    except (PlanNotFoundError, PlanConflictError, PlanValidationError) as exc:
        raise _error(exc) from exc


@router.patch("/plans/{plan_id}/steps/{step_id}", response_model=PlanOut)
def patch_step(
    plan_id: str,
    step_id: str,
    payload: PlanStepPatch,
    service: PlanService = Depends(_service),
) -> PlanOut:
    try:
        return service.patch_step(plan_id, step_id, payload)
    except (PlanNotFoundError, PlanConflictError, PlanValidationError) as exc:
        raise _error(exc) from exc


@router.post("/plans/{plan_id}/transition", response_model=PlanOut)
def transition_plan(
    plan_id: str,
    payload: dict[str, Any],
    service: PlanService = Depends(_service),
) -> PlanOut:
    to_status = str(payload.get("status") or "")
    try:
        return service.transition(plan_id, to_status)
    except PlanNotFoundError as exc:
        raise _error(exc) from exc
    except (PlanConflictError, PlanValidationError) as exc:
        raise _error(exc) from exc


@router.get("/plans/{plan_id}/steps/{step_id}/runs", response_model=PlanStepRunsOut)
def list_step_runs(
    plan_id: str, step_id: str, service: PlanService = Depends(_service)
) -> PlanStepRunsOut:
    try:
        return PlanStepRunsOut(runs=service.step_runs(plan_id, step_id))  # type: ignore[arg-type]
    except (PlanNotFoundError, PlanConflictError, PlanValidationError) as exc:
        raise _error(exc) from exc


@router.post("/plans/{plan_id}/steps/{step_id}/status", response_model=PlanOut)
def update_step_status(
    plan_id: str,
    step_id: str,
    payload: StepStatusUpdate,
    service: PlanService = Depends(_service),
) -> PlanOut:
    try:
        return service.update_step_status(plan_id, step_id, payload)
    except (PlanNotFoundError, PlanConflictError, PlanValidationError) as exc:
        raise _error(exc) from exc


@router.post("/plans/{plan_id}/rubric/{criterion_id}", response_model=PlanOut)
def mark_criterion(
    plan_id: str,
    criterion_id: str,
    payload: dict[str, Any],
    service: PlanService = Depends(_service),
) -> PlanOut:
    status_value = str(payload.get("status") or "unverified")
    evidence = str(payload.get("evidence") or "")
    try:
        return service.mark_criterion(
            plan_id, criterion_id, status_value, evidence  # type: ignore[arg-type]
        )
    except (PlanNotFoundError, PlanConflictError, PlanValidationError) as exc:
        raise _error(exc) from exc


@router.post("/plans/{plan_id}/package", response_model=PackageOut)
def package_plan(
    plan_id: str, context: AppContext = Depends(get_context)
) -> PackageOut:
    try:
        result = PackagingService(context).build(plan_id)
    except PackageNotFoundError as exc:
        raise _error(PlanNotFoundError(str(exc))) from exc
    except PackageError as exc:
        raise _error(exc) from exc
    return PackageOut(
        artifact=ArtifactOut(
            id=result.artifact.id,
            title=result.artifact.title,
            format=result.artifact.format,
            mime=result.artifact.mime,
            size_bytes=result.artifact.size_bytes,
            status=result.artifact.status,
            created_at=result.artifact.created_at,
            download_url=f"/api/artifacts/{result.artifact.id}/download",
            validation=result.artifact.validation_json or {},
            assignment_id=result.artifact.assignment_id,
        ),
        manifest=result.manifest,
    )


@router.delete("/plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_plan(
    plan_id: str, service: PlanService = Depends(_service)
) -> Response:
    if not service.delete(plan_id):
        raise _error(PlanNotFoundError("Plan not found"))
    return Response(status_code=status.HTTP_204_NO_CONTENT)

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from kivora.api.deps import get_context
from kivora.core.context import AppContext
from kivora.schemas import ExecutionOut, ExecutionRecordIn
from kivora.services.execution import ExecutionService, ExecutionValidationError
from kivora.services.plans import PlanConflictError

router = APIRouter()


def _service(context: AppContext = Depends(get_context)) -> ExecutionService:
    return ExecutionService(context)


@router.post(
    "/executions", response_model=ExecutionOut, status_code=status.HTTP_201_CREATED
)
def record_execution(
    payload: ExecutionRecordIn, service: ExecutionService = Depends(_service)
) -> ExecutionOut:
    try:
        return service.record(payload)
    except ExecutionValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "invalid_execution", "message": str(exc)},
        ) from exc
    except PlanConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "plan_conflict", "message": str(exc)},
        ) from exc

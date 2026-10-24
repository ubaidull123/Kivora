from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse

from kivora.api.deps import get_context
from kivora.core.context import AppContext
from kivora.schemas import (
    AgentCreateRequest,
    AgentCreateResponse,
    AgentTaskRequest,
    AgentTaskStarted,
    BreakdownRequest,
    BreakdownResponse,
    PlanExtractRequest,
    PlanExtractResponse,
    SummarizeRequest,
    SummarizeResponse,
)
from kivora.services.agent_tasks import (
    AgentTaskNotFoundError,
    registry,
)
from kivora.services.agents import (
    AgentPlanError,
    AgentQuotaError,
    AgentService,
    AgentTargetNotFoundError,
    AgentValidationError,
    AIDisabledError,
    AIProviderError,
)

router = APIRouter()


def _service(context: AppContext = Depends(get_context)) -> AgentService:
    return AgentService(context)


def _disabled() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={
            "code": "ai_disabled",
            "message": "Enable AI in Settings before using this feature.",
        },
    )


def _provider() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={
            "code": "ai_unavailable",
            "message": "AI is unavailable right now. The rest of the app still works.",
        },
    )


def _quota(exc: AgentQuotaError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail={"code": exc.code, "message": str(exc)},
        headers={"Retry-After": str(exc.retry_after)},
    )


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"code": "agent_target_not_found", "message": "The target was not found."},
    )


@router.post("/agents/summarize", response_model=SummarizeResponse)
def summarize(
    payload: SummarizeRequest, service: AgentService = Depends(_service)
) -> SummarizeResponse:
    try:
        return service.summarize(payload.note_id)
    except AgentTargetNotFoundError as exc:
        raise _not_found() from exc
    except AIDisabledError as exc:
        raise _disabled() from exc
    except AgentQuotaError as exc:
        raise _quota(exc) from exc
    except AIProviderError as exc:
        raise _provider() from exc


@router.post("/agents/breakdown", response_model=BreakdownResponse)
def breakdown(
    payload: BreakdownRequest, service: AgentService = Depends(_service)
) -> BreakdownResponse:
    try:
        return service.breakdown(payload.assignment_id)
    except AgentTargetNotFoundError as exc:
        raise _not_found() from exc
    except AIDisabledError as exc:
        raise _disabled() from exc
    except AgentQuotaError as exc:
        raise _quota(exc) from exc
    except AIProviderError as exc:
        raise _provider() from exc


@router.post("/agents/plan/extract", response_model=PlanExtractResponse)
def extract_plan(
    payload: PlanExtractRequest, service: AgentService = Depends(_service)
) -> PlanExtractResponse:
    try:
        plan, run_id = service.extract_plan(payload.assignment_id)
    except AgentTargetNotFoundError as exc:
        raise _not_found() from exc
    except AIDisabledError as exc:
        raise _disabled() from exc
    except AgentQuotaError as exc:
        raise _quota(exc) from exc
    except AIProviderError as exc:
        raise _provider() from exc
    except AgentPlanError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"code": "plan_proposal_failed", "message": str(exc)},
        ) from exc
    return PlanExtractResponse(agent_run_id=run_id, plan=plan)


@router.post(
    "/agents/create",
    response_model=AgentCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create(
    payload: AgentCreateRequest, service: AgentService = Depends(_service)
) -> AgentCreateResponse:
    try:
        return service.create(payload)
    except AgentTargetNotFoundError as exc:
        raise _not_found() from exc
    except AIDisabledError as exc:
        raise _disabled() from exc
    except AgentQuotaError as exc:
        raise _quota(exc) from exc
    except AIProviderError as exc:
        raise _provider() from exc
    except AgentValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "invalid_agent_request", "message": str(exc)},
        ) from exc


@router.post(
    "/agents/tasks",
    response_model=AgentTaskStarted,
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_agent_task(
    payload: AgentTaskRequest,
    context: AppContext = Depends(get_context),
) -> AgentTaskStarted:
    return registry.start(context, payload, asyncio.get_running_loop())


@router.get("/agents/tasks/{task_id}/events")
async def agent_task_events(task_id: str) -> StreamingResponse:
    try:
        task = registry.get(task_id)
    except AgentTaskNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "agent_task_not_found", "message": "Task not found"},
        ) from exc

    async def events():  # noqa: ANN202
        while True:
            try:
                event = await asyncio.wait_for(task.queue.get(), timeout=15)
            except TimeoutError:
                yield ": keepalive\n\n"
                continue
            yield (
                f"event: {event.event}\n"
                f"data: {json.dumps(event.data, ensure_ascii=False)}\n\n"
            )
            if event.event in {"completed", "failed", "cancelled"}:
                break

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/agents/tasks/{task_id}/cancel")
def cancel_agent_task(task_id: str) -> dict[str, str | bool]:
    try:
        task = registry.cancel(task_id)
    except AgentTaskNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "agent_task_not_found", "message": "Task not found"},
        ) from exc
    return {"task_id": task.id, "cancelled": True, "status": task.status}

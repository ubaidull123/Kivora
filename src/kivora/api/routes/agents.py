from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from kivora.api.deps import get_context
from kivora.core.context import AppContext
from kivora.schemas import (
    AgentCreateRequest,
    AgentCreateResponse,
    BreakdownRequest,
    BreakdownResponse,
    SummarizeRequest,
    SummarizeResponse,
)
from kivora.services.agents import (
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

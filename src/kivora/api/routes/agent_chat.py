from __future__ import annotations

import asyncio
import json
import time
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from fastapi.responses import Response, StreamingResponse

from kivora.agent.event_adapter import envelope
from kivora.api.deps import get_context
from kivora.core.context import AppContext
from kivora.schemas import (
    ChatApprovalRequest,
    ChatConversationCreate,
    ChatConversationList,
    ChatConversationOut,
    ChatConversationSummary,
    ChatConversationUpdate,
    ChatMessageCreate,
    ChatMessageStarted,
    ChatRunStatus,
)
from kivora.services.chat import (
    ACTIVE_STATUSES,
    FINAL_EVENTS,
    TOOL_CATALOGUE,
    ChatAIDisabledError,
    ChatConflictError,
    ChatNotFoundError,
    ChatProviderError,
    ChatQuotaError,
    ChatService,
    ChatValidationError,
)
from kivora.services.chat_runs import ChatTaskNotFoundError, registry

router = APIRouter()


def _service(context: AppContext = Depends(get_context)) -> ChatService:
    return ChatService(context)


def _error(exc: Exception) -> HTTPException:
    if isinstance(exc, ChatNotFoundError):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": exc.code, "message": str(exc)},
        )
    if isinstance(exc, ChatValidationError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": exc.code, "message": str(exc)},
        )
    if isinstance(exc, ChatConflictError):
        return HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": exc.code, "message": str(exc)},
        )
    if isinstance(exc, ChatAIDisabledError):
        return HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": exc.code, "message": str(exc)},
        )
    if isinstance(exc, ChatProviderError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": exc.code, "message": str(exc)},
        )
    if isinstance(exc, ChatQuotaError):
        return HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"code": exc.code, "message": str(exc)},
            headers={"Retry-After": str(exc.retry_after or 60)},
        )
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail={"code": "internal_error", "message": "The Agent request failed."},
    )


@router.get("/agent/conversations", response_model=ChatConversationList)
def list_conversations(
    q: str | None = Query(default=None, max_length=200),
    archived: bool = False,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=5_000),
    service: ChatService = Depends(_service),
) -> ChatConversationList:
    return service.list_conversations(
        query=q,
        archived=archived,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/agent/conversations",
    response_model=ChatConversationSummary,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    payload: ChatConversationCreate | None = None,
    service: ChatService = Depends(_service),
) -> ChatConversationSummary:
    try:
        return service.create_conversation(payload)
    except Exception as exc:  # noqa: BLE001
        raise _error(exc) from exc


@router.get(
    "/agent/conversations/{conversation_id}",
    response_model=ChatConversationOut,
)
def get_conversation(
    conversation_id: str, service: ChatService = Depends(_service)
) -> ChatConversationOut:
    try:
        return service.get_conversation(conversation_id)
    except Exception as exc:  # noqa: BLE001
        raise _error(exc) from exc


@router.patch(
    "/agent/conversations/{conversation_id}",
    response_model=ChatConversationSummary,
)
def update_conversation(
    conversation_id: str,
    payload: ChatConversationUpdate,
    service: ChatService = Depends(_service),
) -> ChatConversationSummary:
    try:
        return service.update_conversation(conversation_id, payload)
    except Exception as exc:  # noqa: BLE001
        raise _error(exc) from exc


@router.delete(
    "/agent/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_conversation(
    conversation_id: str, service: ChatService = Depends(_service)
) -> Response:
    try:
        service.delete_conversation(conversation_id)
    except Exception as exc:  # noqa: BLE001
        raise _error(exc) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/agent/conversations/{conversation_id}/messages",
    response_model=ChatMessageStarted,
    status_code=status.HTTP_202_ACCEPTED,
)
def send_message(
    conversation_id: str,
    payload: ChatMessageCreate,
    context: AppContext = Depends(get_context),
) -> ChatMessageStarted:
    service = ChatService(context)
    try:
        started = service.start_message(conversation_id, payload)
        if not started.duplicate:
            registry.start(
                context, started.run.id, started.run.conversation_id
            )
        return started
    except Exception as exc:  # noqa: BLE001
        raise _error(exc) from exc


@router.post(
    "/agent/conversations/{conversation_id}/messages/{message_id}/retry",
    response_model=ChatMessageStarted,
    status_code=status.HTTP_202_ACCEPTED,
)
def retry_message(
    conversation_id: str,
    message_id: str,
    context: AppContext = Depends(get_context),
) -> ChatMessageStarted:
    service = ChatService(context)
    try:
        started = service.retry_message(conversation_id, message_id)
        registry.start(
            context, started.run.id, started.run.conversation_id
        )
        return started
    except Exception as exc:  # noqa: BLE001
        raise _error(exc) from exc


def _live_run(service: ChatService, run_id: str) -> ChatRunStatus:
    run = service.get_run(run_id)
    task = registry.maybe_get(run_id)
    if task is not None:
        events = task.after(0)
        run = run.model_copy(
            update={
                "events": [
                    {"seq": item.seq, "event": item.event, "data": item.data}
                    for item in events
                ]
            }
        )
    return ChatRunStatus(run=run)


@router.get("/agent/runs/{run_id}", response_model=ChatRunStatus)
def get_run(
    run_id: str, service: ChatService = Depends(_service)
) -> ChatRunStatus:
    try:
        return _live_run(service, run_id)
    except Exception as exc:  # noqa: BLE001
        raise _error(exc) from exc


@router.post("/agent/runs/{run_id}/approve")
def approve_run(
    run_id: str,
    payload: ChatApprovalRequest,
    context: AppContext = Depends(get_context),
) -> dict[str, str]:
    service = ChatService(context)
    decisions: list[dict[str, Any]] = []
    for decision in payload.decisions:
        item = decision.model_dump(exclude_none=True)
        if item.get("type") == "reject" and not item.get("message"):
            item["message"] = (
                "The user rejected this action. Do not retry it unless the "
                "user asks again."
            )
        decisions.append(item)
    try:
        conversation_id, _assistant_id = service.approve_run(run_id, decisions)
        registry.start_resume(context, run_id, conversation_id, decisions)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "chat_busy", "message": str(exc)},
        ) from exc
    except Exception as exc:  # noqa: BLE001
        raise _error(exc) from exc
    return {"run_id": run_id, "status": "running"}


@router.post("/agent/runs/{run_id}/cancel")
def cancel_run(
    run_id: str, context: AppContext = Depends(get_context)
) -> dict[str, str]:
    service = ChatService(context)
    if service.cancel_awaiting_run(run_id):
        task = registry.maybe_get(run_id)
        if task is not None:
            task.status = "cancelled"
            task.add_event(
                "generation_cancelled",
                {
                    "run_id": run_id,
                    "message": "Generation cancelled.",
                    "status": "cancelled",
                },
            )
        return {"run_id": run_id, "status": "cancelled"}
    try:
        task = registry.cancel(run_id)
        service.mark_cancelling(run_id)
    except ChatTaskNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "chat_run_not_found", "message": "Run not found"},
        ) from exc
    return {"run_id": task.run_id, "status": "cancelling"}


def _sse(item: dict[str, Any]) -> str:
    event = str(item.pop("event"))
    return (
        f"id: {item['seq']}\n"
        f"event: {event}\n"
        f"data: {json.dumps(item, ensure_ascii=False)}\n\n"
    )


@router.get("/agent/runs/{run_id}/events")
async def run_events(
    run_id: str,
    after: int = Query(default=0, ge=0, le=1_000_000),
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
    context: AppContext = Depends(get_context),
) -> StreamingResponse:
    """Ordered, resumable SSE stream.

    ``Last-Event-ID`` (sent automatically by ``EventSource`` on reconnect) or
    ``?after=`` selects where to resume. Live runs stream from memory; finished
    runs and runs from before a restart replay from the durable journal.
    """
    resume_from = after
    if last_event_id is not None:
        try:
            resume_from = max(resume_from, int(last_event_id))
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "invalid_last_event_id",
                    "message": "Last-Event-ID must be an event number.",
                },
            ) from None
    service = ChatService(context)
    task = registry.maybe_get(run_id)
    if task is None:
        try:
            service.get_run(run_id)  # 404 when the run truly does not exist
        except ChatNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "chat_run_not_found", "message": "Run not found"},
            ) from exc

    async def replay():  # noqa: ANN202
        for item in service.journal_after(run_id, resume_from):
            yield _sse(item)

    async def live():  # noqa: ANN202
        assert task is not None
        seen = resume_from
        last_keepalive = time.monotonic()
        while True:
            pending = task.after(seen)
            for item in pending:
                seen = item.seq
                payload = envelope(
                    run_id=run_id,
                    seq=item.seq,
                    event=item.event,
                    data=item.data,
                    timestamp=item.created_at,
                )
                payload["event"] = item.event
                yield _sse(payload)
            if task.terminal() and not task.after(seen):
                break
            if time.monotonic() - last_keepalive >= 15:
                yield ": keepalive\n\n"
                last_keepalive = time.monotonic()
            await asyncio.sleep(0.12)

    return StreamingResponse(
        live() if task is not None else replay(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/agent/runs/{run_id}/receipts")
def run_receipts(
    run_id: str, service: ChatService = Depends(_service)
) -> dict[str, Any]:
    """Tool receipts for a run: what actually executed, with outcomes."""
    try:
        return {"run_id": run_id, "receipts": service.list_receipts(run_id)}
    except Exception as exc:  # noqa: BLE001
        raise _error(exc) from exc


@router.get("/agent/capabilities")
def capabilities() -> dict[str, Any]:
    return {
        "tools": TOOL_CATALOGUE,
        "external_integrations": False,
        "note": (
            "Kivora currently exposes built-in local tools only. External MCP "
            "servers and third-party plugins are deferred by the v1 non-goal."
        ),
        "active_statuses": sorted(ACTIVE_STATUSES),
        "final_events": sorted(FINAL_EVENTS),
    }

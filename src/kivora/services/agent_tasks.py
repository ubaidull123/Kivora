from __future__ import annotations

import asyncio
import contextlib
import logging
from dataclasses import dataclass, field
from threading import Event, Thread
from typing import Any

from kivora.core.context import AppContext
from kivora.core.ids import new_id
from kivora.schemas import (
    AgentCreateRequest,
    AgentTaskRequest,
    AgentTaskStarted,
)
from kivora.services.agents import (
    AgentCancelledError,
    AgentQuotaError,
    AgentService,
    AgentTargetNotFoundError,
    AgentValidationError,
    AIDisabledError,
    AIProviderError,
)

logger = logging.getLogger(__name__)


@dataclass
class AgentTaskEvent:
    event: str
    data: dict[str, Any]


@dataclass
class AgentTask:
    id: str
    kind: str
    queue: asyncio.Queue[AgentTaskEvent]
    cancel_event: Event = field(default_factory=Event)
    thread: Thread | None = None
    status: str = "queued"
    result: dict[str, Any] | None = None
    error: str | None = None


class AgentTaskNotFoundError(LookupError):
    pass


class AgentTaskRegistry:
    def __init__(self) -> None:
        self._tasks: dict[str, AgentTask] = {}

    def start(
        self,
        context: AppContext,
        request: AgentTaskRequest,
        loop: asyncio.AbstractEventLoop,
    ) -> AgentTaskStarted:
        task = AgentTask(
            id=new_id(),
            kind=request.kind,
            queue=asyncio.Queue(),
        )
        self._prune()
        self._tasks[task.id] = task
        task.thread = Thread(
            target=self._run,
            args=(task, context, request, loop),
            name=f"kivora-agent-{task.id}",
            daemon=True,
        )
        task.thread.start()
        config = context.config.ai
        return AgentTaskStarted(
            task_id=task.id,
            kind=request.kind,
            provider=config.provider,
            model=config.model,
        )

    def get(self, task_id: str) -> AgentTask:
        task = self._tasks.get(task_id)
        if task is None:
            raise AgentTaskNotFoundError("Task not found")
        return task

    def cancel(self, task_id: str) -> AgentTask:
        task = self.get(task_id)
        task.cancel_event.set()
        if task.status in {"queued", "running"}:
            task.status = "cancelling"
            task.queue.put_nowait(
                AgentTaskEvent(
                    "stage",
                    {"stage": "cancelling", "message": "Cancelling the task"},
                )
            )
        return task

    def _prune(self) -> None:
        if len(self._tasks) < 100:
            return
        finished = [
            task
            for task in self._tasks.values()
            if task.status in {"completed", "failed", "cancelled"}
        ]
        for task in finished[: len(self._tasks) - 80]:
            self._tasks.pop(task.id, None)

    @staticmethod
    def _emit(
        task: AgentTask,
        loop: asyncio.AbstractEventLoop,
        event: str,
        data: dict[str, Any],
    ) -> None:
        with contextlib.suppress(RuntimeError):
            loop.call_soon_threadsafe(
                task.queue.put_nowait, AgentTaskEvent(event, data)
            )

    def _run(
        self,
        task: AgentTask,
        context: AppContext,
        request: AgentTaskRequest,
        loop: asyncio.AbstractEventLoop,
    ) -> None:
        def stage(value: str) -> None:
            self._emit(
                task,
                loop,
                "stage",
                {"stage": value, "message": _stage_message(value)},
            )

        try:
            task.status = "running"
            service = AgentService(context)
            if request.kind == "summarize":
                if not request.note_id:
                    raise AgentValidationError("Choose a note to summarize.")
                result = service.summarize(
                    request.note_id,
                    cancel_event=task.cancel_event,
                    on_stage=stage,
                )
            elif request.kind == "breakdown":
                if not request.assignment_id:
                    raise AgentValidationError("Choose an assignment to break down.")
                result = service.breakdown(
                    request.assignment_id,
                    cancel_event=task.cancel_event,
                    on_stage=stage,
                )
            else:
                if not request.request or not request.request.strip():
                    raise AgentValidationError("Describe what the file should contain.")
                result = service.create(
                    AgentCreateRequest(
                        request=request.request,
                        format=request.format or "docx",
                        title=request.title,
                        note_id=request.note_id,
                        assignment_id=request.assignment_id,
                    ),
                    cancel_event=task.cancel_event,
                    on_stage=stage,
                )
            task.status = "completed"
            task.result = result.model_dump(mode="json")
            self._emit(task, loop, "completed", task.result)
        except AgentCancelledError:
            task.status = "cancelled"
            task.error = "The task was cancelled."
            self._emit(
                task,
                loop,
                "cancelled",
                {"message": "The task was cancelled."},
            )
        except AgentQuotaError as exc:
            task.status = "failed"
            task.error = str(exc)
            self._emit(
                task,
                loop,
                "failed",
                {"code": exc.code, "message": str(exc)},
            )
        except AIDisabledError as exc:
            task.status = "failed"
            task.error = str(exc)
            self._emit(
                task,
                loop,
                "failed",
                {"code": "ai_disabled", "message": str(exc)},
            )
        except AIProviderError as exc:
            task.status = "failed"
            task.error = str(exc)
            self._emit(
                task,
                loop,
                "failed",
                {"code": "ai_unavailable", "message": str(exc)},
            )
        except AgentTargetNotFoundError as exc:
            task.status = "failed"
            task.error = str(exc)
            self._emit(
                task,
                loop,
                "failed",
                {"code": "agent_target_not_found", "message": "The target was not found."},
            )
        except (AgentValidationError, ValueError) as exc:
            task.status = "failed"
            task.error = str(exc)
            self._emit(
                task,
                loop,
                "failed",
                {"code": "invalid_agent_request", "message": str(exc)},
            )
        except Exception:  # noqa: BLE001
            logger.exception("Agent task failed")
            task.status = "failed"
            task.error = "The task failed unexpectedly."
            self._emit(
                task,
                loop,
                "failed",
                {
                    "code": "internal_error",
                    "message": "The task failed unexpectedly. Check the local log.",
                },
            )


_STAGE_MESSAGES = {
    "preparing": "Preparing the request",
    "provider": "Waiting for the provider",
    "validating": "Validating the result",
    "saving": "Saving the result",
    "cancelling": "Cancelling the task",
}


def _stage_message(stage: str) -> str:
    return _STAGE_MESSAGES.get(stage, stage.replace("_", " ").capitalize())


registry = AgentTaskRegistry()

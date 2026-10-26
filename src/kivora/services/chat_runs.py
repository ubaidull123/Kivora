from __future__ import annotations

import contextlib
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import Event, Lock, Thread
from typing import Any

from kivora.agent.errors import classify_exception, write_diagnostic
from kivora.core.context import AppContext
from kivora.services.chat import FINAL_EVENTS, ChatService

logger = logging.getLogger(__name__)


@dataclass
class ChatTaskEvent:
    seq: int
    event: str
    data: dict[str, Any]
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class ChatTask:
    run_id: str
    conversation_id: str
    events: list[ChatTaskEvent] = field(default_factory=list)
    lock: Lock = field(default_factory=Lock)
    cancel_event: Event = field(default_factory=Event)
    thread: Thread | None = None
    status: str = "queued"
    next_seq: int = 1

    def add_event(self, event: str, data: dict[str, Any]) -> int:
        with self.lock:
            seq = self.next_seq
            self.next_seq += 1
            self.events.append(ChatTaskEvent(seq=seq, event=event, data=data))
            # Keep a long-running local task bounded even if a consumer is gone.
            if len(self.events) > 1_000:
                self.events = self.events[-800:]
            return seq

    def after(self, seq: int) -> list[ChatTaskEvent]:
        with self.lock:
            return [item for item in self.events if item.seq > seq]

    def terminal(self) -> bool:
        if self.status in {
            "completed",
            "failed",
            "cancelled",
            "interrupted",
            "awaiting_approval",
        }:
            return True
        with self.lock:
            return bool(self.events and self.events[-1].event in FINAL_EVENTS)


class ChatTaskNotFoundError(LookupError):
    pass


class ChatRunRegistry:
    def __init__(self) -> None:
        self._tasks: dict[str, ChatTask] = {}

    def start(
        self,
        context: AppContext,
        run_id: str,
        conversation_id: str,
        *,
        resume_decisions: list[dict[str, Any]] | None = None,
    ) -> ChatTask:
        task = ChatTask(run_id=run_id, conversation_id=conversation_id)
        self._prune()
        old = self._tasks.get(run_id)
        if old is not None and old.thread is not None and old.thread.is_alive():
            raise RuntimeError("The run is still active.")
        self._tasks[run_id] = task
        task.thread = Thread(
            target=self._run,
            args=(task, context, resume_decisions),
            name=f"kivora-chat-{run_id}",
            daemon=True,
        )
        task.thread.start()
        return task

    def start_resume(
        self,
        context: AppContext,
        run_id: str,
        conversation_id: str,
        decisions: list[dict[str, Any]],
    ) -> ChatTask:
        return self.start(
            context,
            run_id,
            conversation_id,
            resume_decisions=decisions,
        )

    def get(self, run_id: str) -> ChatTask:
        task = self._tasks.get(run_id)
        if task is None:
            raise ChatTaskNotFoundError("Run not found")
        return task

    def maybe_get(self, run_id: str) -> ChatTask | None:
        return self._tasks.get(run_id)

    def cancel(self, run_id: str) -> ChatTask:
        task = self.get(run_id)
        task.cancel_event.set()
        if task.status in {"queued", "running"}:
            task.status = "cancelling"
        return task

    def _prune(self) -> None:
        if len(self._tasks) < 100:
            return
        finished = [
            item
            for item in self._tasks.values()
            if item.terminal()
        ]
        for task in finished[: max(0, len(self._tasks) - 80)]:
            self._tasks.pop(task.run_id, None)

    def _run(
        self,
        task: ChatTask,
        context: AppContext,
        resume_decisions: list[dict[str, Any]] | None = None,
    ) -> None:
        task.status = "running"
        service = ChatService(context)
        # A resumed run continues the journal's numbering, so ``event_id`` stays
        # monotonic for the run and ``Last-Event-ID`` is never ambiguous.
        with contextlib.suppress(Exception):
            task.next_seq = max(task.next_seq, service.last_event_seq(task.run_id) + 1)

        def emit(event: str, data: dict[str, Any]) -> None:
            seq = task.add_event(event, data)
            # Deltas are intentionally not persisted; the current partial
            # content is saved separately so recovery stays truthful.
            service.append_event(task.run_id, seq, event, data)

        try:
            final = service.execute_run(
                task.run_id,
                task.cancel_event,
                emit,
                resume_decisions=resume_decisions,
            )
            task.status = final if final != "missing" else "failed"
            if final == "missing":
                service.mark_run_failed(
                    task.run_id, "The Agent run could not be loaded."
                )
        except Exception as exc:  # noqa: BLE001
            failure = classify_exception(exc)
            logger.exception("Chat run worker failed (trace %s)", failure.trace_id)
            task.status = "failed"
            with contextlib.suppress(Exception):
                write_diagnostic(
                    context.paths.logs, failure, exc, run_id=task.run_id
                )
                service.mark_run_failed(
                    task.run_id, failure.user_message, failure=failure
                )


registry = ChatRunRegistry()

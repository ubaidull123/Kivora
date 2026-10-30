from __future__ import annotations

import json
import logging
import time
import traceback
from collections.abc import Callable
from dataclasses import dataclass
from threading import Event
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from kivora.agent.config import (
    build_work_agent,
    delete_thread,
)
from kivora.agent.config import (
    thread_id as agent_thread_id,
)
from kivora.agent.guard import ToolLoopGuard
from kivora.agent.prompts import work_system_prompt
from kivora.agent.receipts import ReceiptStore
from kivora.agent.tool_selection import ToolSelection, select_tools
from kivora.ai.provider import redact
from kivora.core.context import AppContext

logger = logging.getLogger(__name__)

Emit = Callable[[str, dict[str, Any]], None]


class WorkAgentCancelled(RuntimeError):
    pass


class WorkToolCallingUnsupported(RuntimeError):
    pass


class WorkBudgetExceeded(RuntimeError):
    pass


@dataclass
class WorkOutcome:
    status: str
    content: str
    plan: list[str]
    result: dict[str, Any]
    pending_approval: list[dict[str, Any]]


def _content_text(content: object) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict) and isinstance(block.get("text"), str):
                parts.append(block["text"])
            elif isinstance(block, str):
                parts.append(block)
        return "".join(parts)
    return ""


def _safe_json(value: object) -> str:
    try:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    except (TypeError, ValueError):
        return json.dumps({"error": "The tool returned an unreadable result."}, separators=(",", ":"))


APPROVAL_ARG_CHARS = 30_000


def _args_summary(args: dict[str, Any], limit: int = 500) -> dict[str, Any]:
    """Keep tool receipts small and avoid dumping whole note bodies.

    Approval requests pass a much larger limit: a person approving a document
    must be able to see all of it, not just its first lines.
    """
    summary: dict[str, Any] = {}
    for key, value in args.items():
        if isinstance(value, str):
            summary[key] = value[:limit]
        elif isinstance(value, (int, float, bool)) or value is None:
            summary[key] = value
        else:
            summary[key] = str(value)[:300]
    return summary


def _is_tool_binding_error(exc: BaseException) -> bool:
    if "bind_tools" in str(exc):
        return True
    return any(
        "bind_tools" in (frame.name or "") or "bind_tools" in (frame.line or "")
        for frame in traceback.extract_tb(exc.__traceback__)
    )


class WorkAgentRuntime:
    """Deep Agents Work runtime with a local LangGraph checkpointer.

    Ask mode never enters this class. Work mode uses a real tool-calling loop
    from ``create_deep_agent``; the compact structured-output helpers remain
    available as the tools ``summarize_note``, ``breakdown_assignment``, and
    ``create_artifact``.
    """

    def __init__(
        self,
        context: AppContext,
        *,
        model: Any,
        model_name: str,
        run_id: str,
        conversation_id: str,
        assistant_message_id: str,
        context_type: str | None,
        context_id: str | None,
        context_label: str | None,
        context_text: str,
        history_text: str,
        checkpoints_path: str,
        emit: Emit,
        cancel_event: Event,
        prior_tool_calls: int = 0,
        token_allowance: int | None = None,
        plan_scope: dict[str, Any] | None = None,
    ) -> None:
        self.context = context
        self.model = model
        self.model_name = model_name
        self.run_id = run_id
        self.conversation_id = conversation_id
        self.assistant_message_id = assistant_message_id
        self.context_type = context_type
        self.context_id = context_id
        self.context_label = context_label
        self.context_text = context_text
        self.history_text = history_text
        self.checkpoints_path = checkpoints_path
        self.emit = emit
        self.cancel_event = cancel_event
        self._seen_calls: dict[str, dict[str, Any]] = {}
        self._seen_results: set[str] = set()
        self._seen_signatures: set[str] = set()
        self._tool_count = 0
        self._total_tool_calls = 0
        self._text_emitted = False
        self._budget_stopped = False
        self._started = time.monotonic()
        self._plan: list[str] = []
        self._tool_call_limit = context.settings.agent_tool_call_limit
        self.guard = ToolLoopGuard(
            max_calls=self._tool_call_limit,
            initial_calls=prior_tool_calls,
            receipts=ReceiptStore(
                context, run_id=run_id, conversation_id=conversation_id
            ),
        )
        self._token_allowance = token_allowance
        self._usage_by_message: dict[str, tuple[int, int]] = {}
        # An approved plan pre-authorizes its declared deliverables.
        self._plan_scope = plan_scope
        # Chosen once per run from the request, then reused when an approval
        # resume rebuilds the agent.
        self._selection: ToolSelection | None = None
        self._request_text = ""
        self._allowed_formats = {
            str(item.get("format"))
            for item in (plan_scope or {}).get("deliverables", [])
            if isinstance(item, dict) and item.get("format")
        }

    # ------------------------------------------------------------------
    # Public runtime
    # ------------------------------------------------------------------

    def execute(
        self,
        *,
        input_text: str | None = None,
        resume_decisions: list[dict[str, Any]] | None = None,
    ) -> WorkOutcome:
        """Run the agent; drop this run's checkpoints unless it awaits approval."""
        outcome: WorkOutcome | None = None
        try:
            outcome = self._execute(
                input_text=input_text, resume_decisions=resume_decisions
            )
            while True:
                if outcome.status != "awaiting_approval" or not self._plan_scope:
                    return outcome
                decisions = self._auto_decisions(outcome.pending_approval)
                if decisions is None:
                    return outcome  # something outside the plan scope needs a person
                self.emit(
                    "status_changed",
                    {
                        "run_id": self.run_id,
                        "status": "running",
                        "message": "Covered by the approved plan — continuing",
                    },
                )
                outcome = self._execute(
                    input_text=None,
                    resume_decisions=decisions,
                )
        finally:
            if outcome is None or outcome.status != "awaiting_approval":
                delete_thread(
                    self.checkpoints_path, self.conversation_id, self.run_id
                )

    def _auto_decisions(
        self, pending: list[dict[str, Any]]
    ) -> list[dict[str, Any]] | None:
        """Approve only actions the approved plan already declared."""
        if not pending or not self._allowed_formats:
            return None
        decisions: list[dict[str, Any]] = []
        for item in pending:
            if item.get("name") != "create_artifact":
                return None
            raw_args = item.get("args")
            args: dict[str, Any] = raw_args if isinstance(raw_args, dict) else {}
            if str(args.get("format") or "") not in self._allowed_formats:
                return None
            decisions.append({"type": "approve"})
        return decisions

    def _execute(
        self,
        *,
        input_text: str | None,
        resume_decisions: list[dict[str, Any]] | None,
    ) -> WorkOutcome:
        if input_text is not None:
            self._request_text = input_text
            self._selection = select_tools(
                input_text,
                context_type=self.context_type,
                plan_scoped=self._plan_scope is not None,
            )
        # A resume carries no new request text (and may rebuild this runtime).
        # Never narrow the menu there: the pending tool call must be found, or
        # an approved action would silently never run.
        if not isinstance(self.model, BaseChatModel):
            raise WorkToolCallingUnsupported(
                "This model cannot call tools. Choose a tool-capable model "
                "for Work mode, or switch to Ask."
            )
        config = {
            "configurable": {
                "thread_id": agent_thread_id(self.conversation_id, self.run_id)
            },
            "recursion_limit": self.context.settings.agent_recursion_limit,
        }
        with SqliteSaver.from_conn_string(self.checkpoints_path) as saver:
            agent = build_work_agent(
                model=self.model,
                tools=self._build_tools(),
                checkpointer=saver,
                system_prompt=self._system_prompt(),
            )
            graph_input: dict[str, Any] | Command
            if resume_decisions is not None:
                graph_input = Command(
                    resume={"decisions": resume_decisions}
                )
            else:
                graph_input = {
                    "messages": [
                        HumanMessage(content=redact(input_text or ""))
                    ]
                }
            return self._consume(agent, graph_input, config)

    def _consume(
        self,
        agent: Any,
        graph_input: dict[str, Any] | Command,
        config: dict[str, Any],
    ) -> WorkOutcome:
        full_text: list[str] = []
        pending: list[dict[str, Any]] = []
        try:
            for item in agent.stream(
                graph_input,
                config=config,
                stream_mode=["messages", "updates"],
            ):
                self._check_budget()
                if (
                    self._tool_count > self._tool_call_limit + 4
                    or self._total_tool_calls > self._tool_call_limit * 3
                ):
                    self._budget_stopped = True
                    break
                if not isinstance(item, tuple) or len(item) != 2:
                    continue
                mode, data = item
                if mode == "messages":
                    chunk, _metadata = data
                    if not isinstance(chunk, (AIMessage, AIMessageChunk)):
                        continue
                    content = _content_text(getattr(chunk, "content", ""))
                    if content:
                        full_text.append(content)
                        self._text_emitted = True
                        self.emit("message_delta", {"text": content})
                    usage = getattr(chunk, "usage_metadata", None)
                    if isinstance(usage, dict):
                        self._record_usage(chunk, usage)
                elif mode == "updates" and isinstance(data, dict):
                    if "__interrupt__" in data:
                        pending = self._approval_requests(data["__interrupt__"])
                        covered = (
                            self._auto_decisions(pending) is not None
                            if pending
                            else False
                        )
                        if pending and not covered:
                            has_clarification = any(
                                a.get("name") == "request_user_clarification"
                                for a in pending
                            )
                            if has_clarification:
                                cl_action = next(
                                    a
                                    for a in pending
                                    if a.get("name") == "request_user_clarification"
                                )
                                self.emit(
                                    "clarification_required",
                                    {
                                        "run_id": self.run_id,
                                        "message": (
                                            cl_action.get("description")
                                            or "Clarification needed before proceeding."
                                        ),
                                        "clarification": (
                                            cl_action.get("clarification")
                                            or cl_action.get("args")
                                        ),
                                        "actions": pending,
                                    },
                                )
                            self.emit(
                                "approval_required",
                                {
                                    "run_id": self.run_id,
                                    "message": (
                                        "Clarification needed before generating your deliverable."
                                        if has_clarification
                                        else (
                                            "The Agent needs approval before it can "
                                            "change your workspace or create a file."
                                        )
                                    ),
                                    "actions": pending,
                                },
                            )
                            break
                    self._handle_updates(data)
        except NotImplementedError as exc:
            if _is_tool_binding_error(exc):
                raise WorkToolCallingUnsupported(
                    "This model cannot call tools. Choose a tool-capable model "
                    "for Work mode, or switch to Ask."
                ) from exc
            raise
        except WorkAgentCancelled:
            raise
        except Exception as exc:  # noqa: BLE001
            if self.cancel_event.is_set():
                raise WorkAgentCancelled("Generation cancelled.") from exc
            raise

        if self.cancel_event.is_set():
            raise WorkAgentCancelled("Generation cancelled.")
        if pending:
            approval_result: dict[str, Any] = {
                "action": "deep_agent",
                "plan": self._plan,
                "pending_approval": pending,
            }
            approval_step = (self._plan_scope or {}).get("step_id")
            if approval_step:
                approval_result["plan_step_id"] = approval_step
            return WorkOutcome(
                status="awaiting_approval",
                content="".join(full_text).strip(),
                plan=self._plan,
                result=approval_result,
                pending_approval=pending,
            )

        input_tokens, output_tokens = self._usage_totals()
        final_text = "".join(full_text).strip()
        if self._budget_stopped:
            final_text = (
                final_text
                or "I stopped after reaching the Work tool budget. "
                "The results above are what completed before the stop."
            )
        try:
            state = agent.get_state(config)
            values = getattr(state, "values", {}) or {}
            messages = values.get("messages", []) if isinstance(values, dict) else []
            for message in reversed(messages):
                if isinstance(message, AIMessage):
                    content = _content_text(message.content).strip()
                    if content:
                        final_text = content
                        break
            plan = self._plan_from_state(values.get("todos"))
            if plan:
                self._set_plan(plan)
        except Exception:  # noqa: BLE001
            logger.debug("Could not read final Deep Agents state", exc_info=True)

        selection = self._selection
        result: dict[str, Any] = {
            "action": "deep_agent",
            "plan": self._plan,
            "tool_count": self._tool_count,
            "tool_profile": selection.profile if selection else "all",
            "tools_bound": len(selection.names) if selection else 0,
            "guard_calls": self.guard.calls,
            "budget_stopped": self._budget_stopped,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
        }
        scope_step = (self._plan_scope or {}).get("step_id")
        if scope_step:
            result["plan_step_id"] = scope_step
        return WorkOutcome(
            status="completed",
            content=final_text,
            plan=self._plan,
            result=result,
            pending_approval=[],
        )

    def _record_usage(self, chunk: Any, usage: dict[str, Any]) -> None:
        """Track tokens per model call, then sum the calls.

        Streamed chunks repeat running totals for one call, so the largest
        value per message id is that call's usage; a Work run makes many calls.
        """
        key = str(getattr(chunk, "id", None) or "call")
        used_in = int(usage.get("input_tokens", 0) or 0)
        used_out = int(usage.get("output_tokens", 0) or 0)
        old_in, old_out = self._usage_by_message.get(key, (0, 0))
        self._usage_by_message[key] = (max(old_in, used_in), max(old_out, used_out))

    def _usage_totals(self) -> tuple[int, int]:
        return (
            sum(item[0] for item in self._usage_by_message.values()),
            sum(item[1] for item in self._usage_by_message.values()),
        )

    def _check_budget(self) -> None:
        if self.cancel_event.is_set():
            raise WorkAgentCancelled("Generation cancelled.")
        if self._token_allowance is not None:
            used_in, used_out = self._usage_totals()
            if used_in + used_out >= self._token_allowance:
                raise WorkBudgetExceeded(
                    "This task reached today's AI token allowance. Stop here "
                    "or raise the allowance in Settings."
                )
        if time.monotonic() - self._started > self.context.settings.agent_wall_seconds:
            raise WorkBudgetExceeded(
                "The Agent reached its time limit. Stop and narrow the task."
            )

    def _handle_updates(self, data: dict[str, Any]) -> None:
        for node_data in data.values():
            if not isinstance(node_data, dict):
                continue
            if "todos" in node_data:
                plan = self._plan_from_state(node_data.get("todos"))
                if plan:
                    self._set_plan(plan)
            messages = node_data.get("messages")
            if not isinstance(messages, list):
                continue
            for message in messages:
                self._consume_message(message)

    def _consume_message(self, message: Any) -> None:
        if isinstance(message, AIMessage):
            for call in message.tool_calls or []:
                call_id = str(call.get("id") or "")
                name = str(call.get("name") or "tool")
                if call_id in self._seen_calls:
                    continue
                args = call.get("args") or {}
                self._seen_calls[call_id] = {"name": name, "args": args}
                if name != "write_todos":
                    signature = json.dumps(
                        [name, args], sort_keys=True, default=str
                    )
                    self._total_tool_calls += 1
                    if signature not in self._seen_signatures:
                        self._seen_signatures.add(signature)
                        self._tool_count += 1
                    if self._text_emitted:
                        self._text_emitted = False
                        self.emit(
                            "message_started",
                            {
                                "run_id": self.run_id,
                                "conversation_id": self.conversation_id,
                                "message_id": self.assistant_message_id,
                                "mode": "work",
                                "reset": True,
                            },
                        )
                self.emit(
                    "tool_started",
                    {
                        "tool": name,
                        "label": self._tool_label(name),
                        "args": _args_summary(args if isinstance(args, dict) else {}),
                    },
                )
                if name == "task":
                    self.emit(
                        "subagent_started",
                        {"tool": name, "name": str(args.get("subagent_type", "subagent"))},
                    )
        elif isinstance(message, ToolMessage):
            call_id = str(getattr(message, "tool_call_id", "") or "")
            if call_id in self._seen_results:
                return
            self._seen_results.add(call_id)
            call = self._seen_calls.get(call_id, {})
            name = str(call.get("name") or getattr(message, "name", "") or "tool")
            content = _content_text(message.content)
            parsed = self._parse_tool_result(content)
            if isinstance(parsed, dict) and parsed.get("error"):
                self.emit(
                    "tool_failed",
                    {
                        "tool": name,
                        "message": str(parsed["error"])[:500],
                    },
                )
            else:
                summary = self._tool_summary(name, parsed)
                self.emit(
                    "tool_completed",
                    {
                        "tool": name,
                        "status": "completed",
                        "summary": summary,
                    },
                )
                artifact = parsed.get("artifact") if isinstance(parsed, dict) else None
                if isinstance(artifact, dict):
                    self.emit("artifact_created", {"tool": name, "artifact": artifact})
                if name in {"generate_quiz", "generate_flashcards"} and isinstance(parsed, dict):
                    learning_kind = "quiz" if name == "generate_quiz" else "flashcards"
                    self.emit(
                        "learning_item_created",
                        {"kind": learning_kind, "learning_item": parsed},
                    )
            if name == "task":
                self.emit(
                    "subagent_completed",
                    {
                        "tool": name,
                        "name": str((call.get("args") or {}).get("subagent_type", "subagent")),
                    },
                )

    @staticmethod
    def _parse_tool_result(content: str) -> Any:
        text = content.strip()
        if not text:
            return ""
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text[:2000]

    @staticmethod
    def _tool_summary(name: str, parsed: Any) -> str:
        if isinstance(parsed, dict):
            if "artifact" in parsed and isinstance(parsed["artifact"], dict):
                artifact = parsed["artifact"]
                return f"Created {artifact.get('title', 'a file')}."
            if "summary" in parsed:
                return str(parsed["summary"])[:500]
            if "message" in parsed:
                return str(parsed["message"])[:500]
            if "steps" in parsed and isinstance(parsed["steps"], list):
                return f"Prepared {len(parsed['steps'])} checklist step(s)."
            if "results" in parsed and isinstance(parsed["results"], list):
                return f"Found {len(parsed['results'])} item(s)."
            if "entries" in parsed and isinstance(parsed["entries"], list):
                return f"Found {len(parsed['entries'])} file(s)."
            if "files" in parsed and isinstance(parsed["files"], list):
                return f"Found {len(parsed['files'])} file(s)."
            if "memories" in parsed and isinstance(parsed["memories"], list):
                return f"Found {len(parsed['memories'])} memory item(s)."
            if "skills" in parsed and isinstance(parsed["skills"], list):
                return f"Discovered {len(parsed['skills'])} skill(s)."
            if "plan_id" in parsed:
                return f"Plan updated: {parsed.get('plan_id')}."
        return f"{name.replace('_', ' ')} completed."

    @staticmethod
    def _tool_label(name: str) -> str:
        return {
            "workspace_overview": "Reading workspace map",
            "search_knowledge": "Searching knowledge index",
            "search_workspace": "Searching workspace",
            "workspace_search": "Searching workspace",
            "list_items": "Listing items",
            "get_note": "Reading note",
            "read_note": "Reading note",
            "update_note": "Updating note",
            "get_assignment": "Reading assignment",
            "list_files": "Listing files",
            "list_workspace_files": "Listing files",
            "read_file": "Reading file",
            "write_file": "Writing file",
            "edit_file": "Editing file",
            "move_file": "Moving file",
            "diff_file": "Comparing file diff",
            "read_artifact": "Reading artifact",
            "inspect_artifact": "Inspecting artifact",
            "create_artifact": "Creating a file",
            "request_user_clarification": "Requirements clarification",
            "summarize_note": "Summarizing a note",
            "breakdown_assignment": "Building a checklist",
            "request_folder_access": "Requesting folder access",
            "list_memories": "Listing memories",
            "save_memory": "Saving memory",
            "delete_memory": "Deleting memory",
            "list_skills": "Discovering skills",
            "load_skill": "Loading skill workflow",
            "create_plan": "Creating structured plan",
            "get_plan": "Reading structured plan",
            "update_plan_step": "Updating plan progress",
            "execute_code": "Executing sandboxed code",
            "generate_flashcards": "Generating flashcards",
            "generate_quiz": "Building quiz",
            "list_plugins": "Listing plugins",
            "set_plugin_status": "Updating plugin status",
            "write_todos": "Updating the plan",
        }.get(name, name.replace("_", " ").capitalize())

    @staticmethod
    def _plan_from_state(todos: object) -> list[str]:
        if not isinstance(todos, list):
            return []
        result: list[str] = []
        for item in todos:
            if isinstance(item, dict):
                text = item.get("content") or item.get("text") or item.get("task")
                if isinstance(text, str) and text.strip():
                    status = item.get("status")
                    if status == "completed":
                        result.append(f"✓ {text.strip()}")
                    elif status == "in_progress":
                        result.append(f"→ {text.strip()}")
                    else:
                        result.append(text.strip())
        return result[:20]

    def _set_plan(self, plan: list[str]) -> None:
        if plan:
            self._plan = plan
            self.emit(
                "status_changed",
                {"status": "planning", "message": "Plan updated", "plan": plan},
            )

    @staticmethod
    def _approval_requests(interrupts: object) -> list[dict[str, Any]]:
        items = interrupts if isinstance(interrupts, (list, tuple)) else [interrupts]
        requests: list[dict[str, Any]] = []
        for item in items:
            value = getattr(item, "value", item)
            if not isinstance(value, dict):
                continue
            configs = {
                str(config.get("action_name")): config
                for config in value.get("review_configs", [])
                if isinstance(config, dict)
            }
            for action in value.get("action_requests", []):
                if not isinstance(action, dict):
                    continue
                name = str(action.get("name") or "tool")
                request = configs.get(name, {})
                action_args = action.get("args")
                if not isinstance(action_args, dict):
                    action_args = {}
                allowed = list(
                    request.get(
                        "allowed_decisions",
                        ["respond"] if name == "request_user_clarification" else ["approve", "reject"]
                    )
                )
                req_item: dict[str, Any] = {
                    "name": name,
                    "label": WorkAgentRuntime._tool_label(name),
                    "args": action_args if name == "request_user_clarification" else _args_summary(action_args, APPROVAL_ARG_CHARS),
                    "description": str(action.get("description") or "")[:500],
                    "allowed_decisions": allowed,
                }
                if name == "request_user_clarification":
                    from kivora.agent.clarification import validate_clarification_schema
                    try:
                        validated = validate_clarification_schema(action_args)
                        req_item["clarification"] = validated.model_dump()
                    except Exception:
                        req_item["clarification"] = action_args
                requests.append(req_item)
        return requests

    # ------------------------------------------------------------------
    # Tool creation
    # ------------------------------------------------------------------

    def _build_tools(self) -> list[Any]:
        from kivora.agent.tool_registry import ToolRegistry

        emit = self.emit

        def progress(tool_name: str, stage: str) -> None:
            labels = {
                "preparing": "Preparing the request",
                "provider": "Waiting for the provider",
                "validating": "Validating the result",
                "saving": "Saving the result",
                "cancelling": "Cancelling",
            }
            emit(
                "tool_progress",
                {
                    "tool": tool_name,
                    "stage": stage,
                    "message": labels.get(
                        stage, stage.replace("_", " ").capitalize()
                    ),
                },
            )

        registry = ToolRegistry(
            self.context,
            guard=self.guard,
            model_name=self.model_name,
            run_id=self.run_id,
            conversation_id=self.conversation_id,
            context_type=self.context_type,
            context_id=self.context_id,
            cancel_event=self.cancel_event,
            emit_progress=progress,
        )
        tools = registry.build_tools()
        selection = self._selection
        if selection is None:
            # Resumed run (or a caller that supplied no request): bind all.
            return tools
        if not selection.restricted:
            return tools
        chosen = [item for item in tools if getattr(item, "name", "") in selection.names]
        # A selection that matches nothing would leave the agent blind; fall
        # back to the full menu rather than degrade into a frozen run.
        return chosen or tools

    def _system_prompt(self) -> str:
        return work_system_prompt(
            context_type=self.context_type,
            context_id=self.context_id,
            context_label=self.context_label,
            context_text=self.context_text,
            history_text=self.history_text,
            tool_limit=self._tool_call_limit,
            plan_scope=self._plan_scope,
        )

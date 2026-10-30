"""Task-scoped tool selection for Work mode.

A Work run used to bind every tool Kivora owns — currently 34 of them — on
every request. Cheap models pick worse from a long menu: descriptions blur
together, argument schemas crowd the prompt, and unrelated tools invite
speculative calls.

This module narrows the menu with a *deterministic* reading of the request.
No model call is spent deciding what to show the model. The rules are ordered
and additive:

1. Every request can read the workspace.
2. Explicit signals add a group (make a file, build a quiz, run code, ...).
3. When nothing matches, the read set plus artifact creation is used, which
   covers the two common outcomes: answer a question, or produce a document.

Selection is a prompt-shaping optimisation, never a security boundary: the
approval policy, path scoping and execution sandbox stay in force regardless
of which tools are visible.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

# Tools that only read. Always available: a task may need evidence even when
# its first instruction is to write something.
READ_TOOLS: frozenset[str] = frozenset(
    {
        "workspace_overview",
        "search_knowledge",
        "search_workspace",
        "list_items",
        "get_note",
        "read_note",
        "get_assignment",
        "list_files",
        "list_workspace_files",
        "read_file",
        "read_artifact",
        "inspect_artifact",
        "list_memories",
    }
)

ARTIFACT_TOOLS: frozenset[str] = frozenset(
    {"create_artifact", "read_artifact", "inspect_artifact", "request_user_clarification"}
)
CLARIFICATION_TOOLS: frozenset[str] = frozenset({"request_user_clarification"})
NOTE_WRITE_TOOLS: frozenset[str] = frozenset(
    {"update_note", "summarize_note", "breakdown_assignment"}
)
FILE_TOOLS: frozenset[str] = frozenset(
    {"write_file", "edit_file", "move_file", "diff_file", "request_folder_access"}
)
QUIZ_TOOLS: frozenset[str] = frozenset({"generate_quiz", "generate_flashcards"})
CODE_TOOLS: frozenset[str] = frozenset({"execute_code"})
PLAN_TOOLS: frozenset[str] = frozenset(
    {"create_plan", "get_plan", "update_plan_step"}
)
MEMORY_TOOLS: frozenset[str] = frozenset(
    {"save_memory", "delete_memory", "list_memories"}
)
SKILL_TOOLS: frozenset[str] = frozenset({"list_skills", "load_skill"})
PLUGIN_TOOLS: frozenset[str] = frozenset({"list_plugins", "set_plugin_status"})

#: Everything, used when selection is disabled.
ALL_GROUPS: tuple[frozenset[str], ...] = (
    READ_TOOLS,
    ARTIFACT_TOOLS,
    CLARIFICATION_TOOLS,
    NOTE_WRITE_TOOLS,
    FILE_TOOLS,
    QUIZ_TOOLS,
    CODE_TOOLS,
    PLAN_TOOLS,
    MEMORY_TOOLS,
    SKILL_TOOLS,
    PLUGIN_TOOLS,
)

#: What a request with no recognisable signal gets: evidence plus the ability
#: to produce a file. Deliberately excludes code execution, plugins and the
#: memory writers, which are only shown when asked for.
DEFAULT_GROUPS: tuple[frozenset[str], ...] = (READ_TOOLS, ARTIFACT_TOOLS, PLAN_TOOLS)

_DELIVERABLE_FORMATS = (
    "docx|pdf|pptx|xlsx|ipynb|markdown|md|html|slides?|deck|presentation|"
    "report|essay|handout|worksheet|document|spreadsheet|notebook"
)

# (intent, pattern, groups). Patterns are matched against the lower-cased
# request; they are intentionally specific so a stray word does not widen the
# menu by much.
_RULES: tuple[tuple[str, re.Pattern[str], tuple[frozenset[str], ...]], ...] = (
    (
        "quiz",
        re.compile(r"\b(quiz|quizzes|flashcards?|multiple[- ]choice|mcq|"
                   r"practice questions?|test questions?)\b"),
        (QUIZ_TOOLS,),
    ),
    (
        "code",
        re.compile(r"\b(code|coding|script|python|notebook|pandas|dataframe|"
                   r"dataset|csv|analyse|analyze|analysis|calculate|compute|"
                   r"statistics?|chart|plot|graph)\b"),
        (CODE_TOOLS,),
    ),
    (
        "plan",
        re.compile(r"\b(plan|schedule|break (?:it )?down|breakdown|milestones?|"
                   r"checklist|study plan|revision plan)\b"),
        (PLAN_TOOLS,),
    ),
    (
        "artifact",
        re.compile(rf"\b(create|make|write|draft|generate|produce|build|export|"
                   rf"turn .* into)\b[^.]*\b({_DELIVERABLE_FORMATS})\b"),
        (ARTIFACT_TOOLS,),
    ),
    (
        "artifact_format",
        re.compile(rf"\b({_DELIVERABLE_FORMATS})\b"),
        (ARTIFACT_TOOLS,),
    ),
    (
        "note_write",
        re.compile(r"\b(update|edit|rewrite|revise|append|summar(?:y|ise|ize)|"
                   r"shorten|expand|fix)\b(?:\s+[\w'-]+){0,4}?\s+(note|notes)\b"),
        (NOTE_WRITE_TOOLS,),
    ),
    (
        "files",
        re.compile(r"\b(move|rename|delete|write|save|edit) (?:the |a |this )?"
                   r"(file|folder|directory)\b"),
        (FILE_TOOLS,),
    ),
    (
        "memory",
        re.compile(r"\b(remember|forget|memor(?:y|ies)|preference|preferences)\b"),
        (MEMORY_TOOLS,),
    ),
    (
        "plugins",
        re.compile(r"\b(plugins?|extensions?)\b"),
        (PLUGIN_TOOLS,),
    ),
    (
        "skills",
        re.compile(r"\b(skills?|workflows?|recipes?)\b"),
        (SKILL_TOOLS,),
    ),
)

#: Groups that only make sense when the user is asking to change something.
#: Their mere presence in the request is not enough; the rule above decides.
_WRITE_GROUPS = frozenset().union(
    ARTIFACT_TOOLS, NOTE_WRITE_TOOLS, FILE_TOOLS, MEMORY_TOOLS
)


@dataclass(frozen=True)
class ToolSelection:
    """The names to bind, plus why, so a run can report what it was given."""

    names: frozenset[str]
    profile: str
    intents: tuple[str, ...] = field(default=())

    @property
    def restricted(self) -> bool:
        return self.profile != "all"


def selection_enabled() -> bool:
    """Escape hatch: set KIVORA_AGENT_TOOL_SELECTION=0 to bind every tool."""
    return os.environ.get("KIVORA_AGENT_TOOL_SELECTION", "1").strip() not in {
        "0",
        "false",
        "no",
    }


def select_tools(
    request: str,
    *,
    context_type: str | None = None,
    selected_context_type: str | None = None,
    has_attachments: bool = False,
    plan_scoped: bool = False,
    available: frozenset[str] | None = None,
) -> ToolSelection:
    """Choose the tool groups a Work request needs.

    ``available`` limits the result to tools the registry actually built, so a
    name listed here but missing from the registry can never leak into a run.
    """
    text = (request or "").lower()
    text_intents: list[str] = []
    context_intents: list[str] = []
    groups: list[frozenset[str]] = [READ_TOOLS]

    for intent, pattern, extra in _RULES:
        if pattern.search(text) and intent not in text_intents:
            text_intents.append(intent)
            groups.extend(extra)

    # Context tells us as much as wording: working inside a note usually ends
    # in an edit to it, and inside an assignment usually means planning.
    area = context_type or selected_context_type
    if area == "note":
        context_intents.append("context_note")
        groups.append(NOTE_WRITE_TOOLS)
    elif area == "assignment":
        context_intents.append("context_assignment")
        groups.append(PLAN_TOOLS)

    if plan_scoped and "artifact" not in text_intents and "artifact_format" not in text_intents:
        # A plan step is executed to produce a declared file.
        context_intents.append("plan_deliverable")
        groups.append(ARTIFACT_TOOLS)

    if has_attachments and "artifact" not in text_intents:
        context_intents.append("attachments")
        groups.append(ARTIFACT_TOOLS)

    if not text_intents:
        # Nothing specific was asked for. Context alone should not narrow the
        # menu, so the defaults still apply; the context groups are additive.
        groups.extend(DEFAULT_GROUPS)
        profile = "default" if not context_intents else "default+" + "+".join(context_intents)
    else:
        profile = "+".join(text_intents + context_intents)

    names: set[str] = set()
    for group in groups:
        names.update(group)

    if available is not None:
        names &= set(available)

    if not selection_enabled():
        everything: set[str] = set()
        for group in ALL_GROUPS:
            everything.update(group)
        if available is not None:
            everything &= set(available)
        return ToolSelection(frozenset(everything), "all", ())

    return ToolSelection(frozenset(names), profile, tuple(text_intents + context_intents))

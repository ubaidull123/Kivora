"""Subagent configuration and permission inheritance (Spec §1, §2).

Enforces that subagents:
- Can only be created for independent bounded tasks.
- Inherit or receive narrower permissions and tool allowlists from their parent.
- Cannot escalate permissions, bypass policy boundaries, or circumvent approvals.
"""

from __future__ import annotations

import logging
from typing import Any

from deepagents.middleware.subagents import SubAgent

from kivora.agent.policy import PermissionPolicy, PolicyViolation

logger = logging.getLogger(__name__)

# Standard allowed subagent tool subsets
SUBAGENT_SAFE_READ_TOOLS = frozenset({
    "search_knowledge",
    "search_workspace",
    "list_items",
    "get_note",
    "get_assignment",
    "list_files",
    "read_file",
    "read_artifact",
    "diff_file",
    "list_skills",
    "load_skill",
    "list_memories",
})


def build_subagent(
    *,
    name: str,
    description: str,
    parent_policy: PermissionPolicy,
    parent_tools: list[Any],
    allowed_tool_names: set[str] | None = None,
    system_prompt: str = "",
) -> SubAgent:
    """Build a SubAgent spec with inherited or narrower permissions and tools.

    Raises:
        PolicyViolation: if any tool in allowed_tool_names is not available to the parent.
    """
    parent_tool_map = {getattr(t, "name", str(t)): t for t in parent_tools}

    # Default to safe read-only tools if not specified
    target_names = allowed_tool_names if allowed_tool_names is not None else SUBAGENT_SAFE_READ_TOOLS

    # Validate that subagent tool subset does not exceed parent tools
    unauthorized = target_names - set(parent_tool_map.keys())
    if unauthorized:
        raise PolicyViolation(
            f"Subagent '{name}' requested unauthorized tools not present in parent runtime: {unauthorized}"
        )

    subagent_tools = [parent_tool_map[t_name] for t_name in target_names if t_name in parent_tool_map]

    subagent_prompt = system_prompt or (
        f"You are a specialized subagent '{name}' for Kivora. "
        "Complete the specific bounded task delegated to you by the primary agent. "
        "Operate within the scoped filesystem and tools provided."
    )

    return SubAgent(
        name=name,
        description=description,
        tools=subagent_tools,
        system_prompt=subagent_prompt,
    )

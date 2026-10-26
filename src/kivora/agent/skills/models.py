"""Typed skill manifest and progressive workflow models (Spec §6).

Defines the structure of versioned skills: workflows, required capabilities,
permission scopes, step-by-step guidance, and validation criteria.
Skills provide domain workflow instructions; they do not grant capabilities.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class SkillManifest(BaseModel):
    """A versioned, typed skill manifest defining an agent workflow."""

    id: str = Field(description="Unique skill identifier, e.g. 'academic-report'")
    version: str = Field(default="1.0.0", description="Semantic version string")
    name: str = Field(description="Human-readable title")
    description: str = Field(description="Summary of what the skill accomplishes")
    when_to_use: str = Field(description="Clear trigger description for when the agent should pick this skill")
    required_tools: list[str] = Field(default_factory=list, description="Tools required for this workflow")
    read_scopes: list[str] = Field(default_factory=list, description="Filesystem namespaces read by this workflow")
    write_scopes: list[str] = Field(default_factory=list, description="Filesystem namespaces written by this workflow")
    dependencies: list[str] = Field(default_factory=list, description="External format or rendering dependencies")
    steps: list[str] = Field(default_factory=list, description="High-level sequence of phases")
    validation: list[str] = Field(default_factory=list, description="Quality checklist items to verify before finishing")
    limits: dict[str, Any] = Field(default_factory=dict, description="Operational limits, budgets, or caps")
    output_types: list[str] = Field(default_factory=list, description="Deliverable formats produced, e.g. docx, pdf, pptx")
    instructions: str = Field(description="Detailed step-by-step instructions guiding the model")

    def summary(self) -> dict[str, Any]:
        """Compact discovery summary for progressive loading."""
        return {
            "id": self.id,
            "version": self.version,
            "name": self.name,
            "description": self.description,
            "when_to_use": self.when_to_use,
            "required_tools": self.required_tools,
            "output_types": self.output_types,
        }

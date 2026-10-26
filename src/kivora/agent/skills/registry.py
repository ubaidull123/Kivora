"""Skill registry and progressive discovery service (Spec §6).

Enables progressive loading of workflow instructions so model context is not
overwhelmed with all skill catalogs upfront.
"""

from __future__ import annotations

import logging
from typing import Any

from kivora.agent.skills.definitions import FIRST_PARTY_SKILLS
from kivora.agent.skills.models import SkillManifest

logger = logging.getLogger(__name__)


class SkillRegistry:
    """Registry of first-party and extension agent skills."""

    def __init__(self) -> None:
        self._skills: dict[str, SkillManifest] = dict(FIRST_PARTY_SKILLS)

    def list_skills(self) -> list[dict[str, Any]]:
        """Return discovery summaries for all registered skills."""
        return [skill.summary() for skill in self._skills.values()]

    def get_skill(self, skill_id: str) -> SkillManifest | None:
        """Retrieve full skill manifest by ID."""
        clean_id = skill_id.lower().strip()
        return self._skills.get(clean_id)

    def load_skill(self, skill_id: str) -> dict[str, Any] | None:
        """Load full workflow, instructions, and checklist for progressive inclusion."""
        skill = self.get_skill(skill_id)
        if skill is None:
            return None
        return skill.model_dump()

    def register(self, manifest: SkillManifest) -> None:
        """Register a new or updated skill manifest."""
        self._skills[manifest.id] = manifest


_default_registry = SkillRegistry()


def get_skill_registry() -> SkillRegistry:
    """Return the global default skill registry."""
    return _default_registry

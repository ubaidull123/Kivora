"""Learning tools and plugin models (Spec §6, §12 Gate 6)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass
class FlashcardItem:
    id: str
    front: str
    back: str
    source_reference: str  # e.g. "page 2, Section 3.1"
    review_interval: int = 1  # in days
    ease_factor: float = 2.5
    repetitions: int = 0
    last_reviewed_at: str | None = None
    next_review_due: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FlashcardDeck:
    id: str
    title: str
    cards: list[FlashcardItem]
    source_document: str = ""
    course_id: str | None = None
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["cards"] = [c.to_dict() for c in self.cards]
        return data


@dataclass
class QuizQuestion:
    id: str
    question: str
    options: list[str]
    correct_answer_index: int
    explanation: str
    source_reference: str  # e.g. "page 2, Newtonian viscous drag"
    topic: str = "General"
    difficulty: str = "medium"  # "easy", "medium", "hard"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Quiz:
    id: str
    title: str
    questions: list[QuizQuestion]
    source_document: str = ""
    course_id: str | None = None
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["questions"] = [q.to_dict() for q in self.questions]
        return data


@dataclass
class LearningProgress:
    deck_id: str
    total_cards: int
    mastered_cards: int
    due_today: int
    reviews_completed: int
    history: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class PluginManifest:
    id: str
    name: str
    version: str
    description: str
    permissions: list[str]  # e.g. ["read:knowledge", "execute:isolated"]
    status: str = "enabled"  # "enabled", "disabled", "revoked"
    is_trusted: bool = True
    author: str = "Kivora First-Party"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class PluginCallResult:
    plugin_id: str
    success: bool
    output: Any
    error: str | None = None
    isolated_failure: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

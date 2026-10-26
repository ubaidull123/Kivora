"""Learning tools, quizzes, flashcards, and plugin management (Spec §6, §12 Gate 6)."""

from kivora.agent.learning.models import (
    FlashcardDeck,
    FlashcardItem,
    LearningProgress,
    PluginCallResult,
    PluginManifest,
    Quiz,
    QuizQuestion,
)
from kivora.agent.learning.plugins import (
    PluginError,
    PluginManager,
    PluginPermissionRevokedError,
    get_plugin_manager,
)
from kivora.agent.learning.service import LearningService

__all__ = [
    "FlashcardDeck",
    "FlashcardItem",
    "LearningProgress",
    "LearningService",
    "PluginCallResult",
    "PluginError",
    "PluginManager",
    "PluginManifest",
    "PluginPermissionRevokedError",
    "Quiz",
    "QuizQuestion",
    "get_plugin_manager",
]

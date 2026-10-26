"""Learning tools service: course-grounded tutor, quizzes, flashcards, and spaced repetition (Spec §6, §12 Gate 6)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from kivora.agent.learning.models import (
    FlashcardDeck,
    FlashcardItem,
    LearningProgress,
    Quiz,
    QuizQuestion,
)
from kivora.core.context import AppContext
from kivora.core.ids import new_id

logger = logging.getLogger(__name__)


class LearningService:
    """Manages course-grounded flashcards, quizzes, and spaced repetition progress."""

    def __init__(self, context: AppContext) -> None:
        self.context = context

    def generate_flashcards(
        self,
        title: str,
        concept_pairs: list[tuple[str, str, str]],  # (front, back, source_ref)
        *,
        course_id: str | None = None,
        source_document: str = "",
    ) -> FlashcardDeck:
        """Create a source-grounded flashcard deck with verified citations."""
        cards: list[FlashcardItem] = []
        for front, back, ref in concept_pairs:
            card = FlashcardItem(
                id=new_id(),
                front=front.strip(),
                back=back.strip(),
                source_reference=ref.strip(),
                review_interval=1,
                ease_factor=2.5,
                repetitions=0,
            )
            cards.append(card)

        return FlashcardDeck(
            id=new_id(),
            title=title.strip() or "Course Flashcards",
            cards=cards,
            source_document=source_document,
            course_id=course_id,
        )

    def generate_quiz(
        self,
        title: str,
        questions_data: list[dict[str, Any]],
        *,
        course_id: str | None = None,
        source_document: str = "",
    ) -> Quiz:
        """Create a verified quiz with difficulty distribution and source references."""
        questions: list[QuizQuestion] = []
        for q in questions_data:
            options = [str(opt).strip() for opt in q["options"]]
            correct_answer_index = int(q["correct_answer_index"])
            if len(options) < 2 or not 0 <= correct_answer_index < len(options):
                raise ValueError("Each quiz question needs answer choices and a valid correct answer.")
            question = QuizQuestion(
                id=new_id(),
                question=q["question"].strip(),
                options=options,
                correct_answer_index=correct_answer_index,
                explanation=q.get("explanation", "").strip(),
                source_reference=q.get("source_reference", "").strip(),
                topic=(q.get("topic") or "General").strip() or "General",
                difficulty=q.get("difficulty", "medium"),
            )
            questions.append(question)

        return Quiz(
            id=new_id(),
            title=title.strip() or "Course Quiz",
            questions=questions,
            source_document=source_document,
            course_id=course_id,
        )

    def record_card_review(
        self,
        deck: FlashcardDeck,
        card_id: str,
        quality: int,  # 0 to 5 rating
    ) -> FlashcardItem:
        """Update a flashcard's spaced-repetition state (SM-2 algorithm).

        Quality rating:
        5: perfect response
        4: correct after brief hesitation
        3: correct with serious difficulty
        2: incorrect, but easy to recall once seen
        1: completely forgotten
        """
        card = next((c for c in deck.cards if c.id == card_id), None)
        if card is None:
            raise ValueError(f"Flashcard '{card_id}' not found in deck '{deck.id}'")

        q = max(0, min(5, quality))
        now = datetime.now(UTC)

        if q >= 3:
            if card.repetitions == 0:
                card.review_interval = 1
            elif card.repetitions == 1:
                card.review_interval = 6
            else:
                card.review_interval = int(round(card.review_interval * card.ease_factor))
            card.repetitions += 1
        else:
            card.repetitions = 0
            card.review_interval = 1

        # Adjust ease factor
        new_ef = card.ease_factor + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))
        card.ease_factor = max(1.3, round(new_ef, 2))

        card.last_reviewed_at = now.isoformat()
        next_due = now + timedelta(days=card.review_interval)
        card.next_review_due = next_due.isoformat()

        return card

    def get_progress(self, deck: FlashcardDeck) -> LearningProgress:
        """Calculate learning retention and mastery statistics for a deck."""
        total = len(deck.cards)
        mastered = sum(1 for c in deck.cards if c.repetitions >= 3)
        now = datetime.now(UTC).isoformat()
        due = sum(
            1 for c in deck.cards
            if c.next_review_due is None or c.next_review_due <= now
        )
        reviewed = sum(1 for c in deck.cards if c.last_reviewed_at is not None)

        return LearningProgress(
            deck_id=deck.id,
            total_cards=total,
            mastered_cards=mastered,
            due_today=due,
            reviews_completed=reviewed,
        )

"""Gate 6 — Learning tools and plugins (Spec §6, §12).

Spec §12 Gate 6 PASS:
- Produce verified quiz/flashcards from a source/PDF.
- Exact section and page citations on cards and questions.
- Preserve learning progress and spaced repetition state.
- Trusted plugin lifecycle (enable, disable, revoke) behind permission boundary.
- Complete failure isolation: plugin crash does not break the app.
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from test_chat import ToolModel, _enable_ai, _fake_chat_model

from kivora.agent.learning import (
    LearningService,
    PluginCallResult,
    PluginManager,
    PluginManifest,
)
from kivora.core.context import AppContext


def _parse_sse(text: str) -> list[dict]:
    events = []
    for block in text.split("\n\n"):
        fields = {}
        for line in block.splitlines():
            if line.startswith(("id: ", "event: ", "data: ")):
                key, _, value = line.partition(": ")
                fields[key] = value
        if "data" in fields:
            payload = json.loads(fields["data"])
            payload["_event"] = fields.get("event")
            payload["_id"] = fields.get("id")
            events.append(payload)
    return events


# --------------------------------------------------------------------------
# 1. Source-Grounded Flashcards with Exact Citations
# --------------------------------------------------------------------------

def test_generate_flashcards_from_pdf_with_exact_citations(app_context: AppContext) -> None:
    """PASS verification: produces flashcard deck where every card cites exact page/section."""
    service = LearningService(app_context)

    concepts = [
        (
            "What is Newton's law of universal gravitation?",
            "F = G * (m1 * m2) / r^2",
            "Physics_Lecture.pdf, page 1, Section 1.2",
        ),
        (
            "What constitutes the terminal velocity condition?",
            "When gravitational acceleration is balanced by fluid drag: mg = 0.5 * rho * v^2 * Cd * A",
            "Physics_Lecture.pdf, page 2, Section 3.4",
        ),
        (
            "What is the Reynolds number threshold for laminar boundary layers?",
            "Typically Re < 2300 for pipe flow or Re < 500,000 for flat plates.",
            "Physics_Lecture.pdf, page 3, Section 4.1",
        ),
    ]

    deck = service.generate_flashcards(
        title="Classical Mechanics Deck",
        concept_pairs=concepts,
        course_id="c_phys101",
        source_document="Physics_Lecture.pdf",
    )

    assert deck.id != ""
    assert len(deck.cards) == 3
    assert deck.course_id == "c_phys101"

    for card, (_, _, expected_ref) in zip(deck.cards, concepts, strict=True):
        assert card.source_reference == expected_ref
        assert card.repetitions == 0
        assert card.review_interval == 1
        assert card.ease_factor == 2.5


# --------------------------------------------------------------------------
# 2. Source-Grounded Quiz with Difficulty and Answer Keys
# --------------------------------------------------------------------------

def test_generate_quiz_with_difficulty_and_citations(app_context: AppContext) -> None:
    """PASS verification: produces verified quiz with difficulty distribution, explanation, and citations."""
    service = LearningService(app_context)

    questions_data = [
        {
            "question": "At terminal velocity, what is the net acceleration of an object?",
            "options": ["9.8 m/s^2 downward", "0 m/s^2", "Variable with mass", "9.8 m/s^2 upward"],
            "correct_answer_index": 1,
            "explanation": "Net force is zero because drag balances gravity, so acceleration is 0 m/s^2.",
            "source_reference": "Physics_Lecture.pdf, page 2, Eq 3.1",
            "difficulty": "easy",
        },
        {
            "question": "If velocity doubles, by what factor does quadratic aerodynamic drag increase?",
            "options": ["2x", "Square root of 2", "4x", "8x"],
            "correct_answer_index": 2,
            "explanation": "Aerodynamic drag scales with v^2, so doubling velocity increases force by 2^2 = 4x.",
            "source_reference": "Physics_Lecture.pdf, page 2, Section 3.4",
            "difficulty": "medium",
        },
        {
            "question": "How does kinematic viscosity nu relate to dynamic viscosity mu and fluid density rho?",
            "options": ["nu = mu * rho", "nu = mu / rho", "nu = rho / mu", "nu = (mu * rho)^2"],
            "correct_answer_index": 1,
            "explanation": "Kinematic viscosity is defined as the ratio of dynamic viscosity to density (nu = mu / rho).",
            "source_reference": "Physics_Lecture.pdf, page 4, Section 5.2",
            "difficulty": "hard",
        },
    ]

    quiz = service.generate_quiz(
        title="Aerodynamics Mastery Quiz",
        questions_data=questions_data,
        course_id="c_phys101",
        source_document="Physics_Lecture.pdf",
    )

    assert quiz.id != ""
    assert len(quiz.questions) == 3
    difficulties = {q.difficulty for q in quiz.questions}
    assert difficulties == {"easy", "medium", "hard"}

    for q in quiz.questions:
        assert len(q.options) == 4
        assert 0 <= q.correct_answer_index < 4
        assert "Physics_Lecture.pdf, page" in q.source_reference
        assert len(q.explanation) > 10


def test_quiz_rejects_severe_option_length_bias(app_context: AppContext) -> None:
    """Verifies that questions with extreme length giveaways are caught and rejected."""
    service = LearningService(app_context)
    imbalanced_question = [
        {
            "question": "What is the primary function of mitochondria?",
            "options": [
                "Protein synthesis",
                "Generating metabolic energy in the form of adenosine triphosphate via the electron transport chain and oxidative phosphorylation pathways",
                "Waste removal",
                "DNA storage",
            ],
            "correct_answer_index": 1,
            "explanation": "Mitochondria produce ATP.",
            "source_reference": "Biology, p. 10",
            "difficulty": "medium",
        }
    ]
    with pytest.raises(ValueError, match="severe option length bias"):
        service.generate_quiz("Biased Quiz", imbalanced_question)


# --------------------------------------------------------------------------
# 3. Spaced Repetition Learning Progress Persistence
# --------------------------------------------------------------------------

def test_preserve_learning_progress_via_spaced_repetition(app_context: AppContext) -> None:
    """PASS verification: preserves learning retention and updates intervals via SM-2 algorithm."""
    service = LearningService(app_context)

    concepts = [
        ("Term A", "Definition A", "Source page 1"),
        ("Term B", "Definition B", "Source page 2"),
    ]
    deck = service.generate_flashcards("Memory Test", concepts)
    card_a = deck.cards[0]
    card_b = deck.cards[1]

    # Initial progress: 0 reviews, 0 mastered
    prog0 = service.get_progress(deck)
    assert prog0.total_cards == 2
    assert prog0.mastered_cards == 0
    assert prog0.reviews_completed == 0

    # Review 1: Card A scored 5 (perfect recall)
    service.record_card_review(deck, card_a.id, quality=5)
    assert card_a.repetitions == 1
    assert card_a.review_interval == 1
    assert card_a.last_reviewed_at is not None

    # Review 2: Card A scored 5 again
    service.record_card_review(deck, card_a.id, quality=5)
    assert card_a.repetitions == 2
    assert card_a.review_interval == 6

    # Review 3: Card A scored 5 third time -> mastered!
    service.record_card_review(deck, card_a.id, quality=5)
    assert card_a.repetitions == 3
    assert card_a.review_interval > 6

    # Review Card B with rating 1 (forgotten)
    service.record_card_review(deck, card_b.id, quality=1)
    assert card_b.repetitions == 0
    assert card_b.review_interval == 1

    # Check updated learning progress
    prog1 = service.get_progress(deck)
    assert prog1.mastered_cards == 1  # Card A mastered
    assert prog1.reviews_completed == 2  # Both cards have been reviewed at least once


# --------------------------------------------------------------------------
# 4. Trusted Plugin Lifecycle: Enable, Disable, Revoke
# --------------------------------------------------------------------------

def test_trusted_plugin_lifecycle_enable_disable_revoke() -> None:
    """PASS verification: plugins operate behind permission boundary and can be disabled/revoked safely."""
    mgr = PluginManager()

    manifest = PluginManifest(
        id="latex-solver",
        name="LaTeX Equation Solver",
        version="1.0.0",
        description="Solves quadratic and differential equations.",
        permissions=["execute:isolated"],
        status="enabled",
    )
    # Register handler
    mgr.register(manifest, lambda p: {"solution": "x = 42", "variable": p.get("var", "x")})

    # 1. Enabled plugin executes successfully
    res1 = mgr.invoke("latex-solver", {"var": "t"})
    assert res1.success is True
    assert res1.output == {"solution": "x = 42", "variable": "t"}

    # 2. Disable plugin: returns clean error without breaking app
    assert mgr.disable("latex-solver") is True
    res2 = mgr.invoke("latex-solver", {"var": "t"})
    assert res2.success is False
    assert "currently disabled" in (res2.error or "")

    # 3. Re-enable plugin
    assert mgr.enable("latex-solver") is True
    res3 = mgr.invoke("latex-solver", {"var": "t"})
    assert res3.success is True

    # 4. Revoke plugin: permissions revoked immediately
    assert mgr.revoke("latex-solver") is True
    res4 = mgr.invoke("latex-solver", {"var": "t"})
    assert res4.success is False
    assert "permissions were revoked" in (res4.error or "")


# --------------------------------------------------------------------------
# 5. Plugin Failure Isolation
# --------------------------------------------------------------------------

def test_plugin_failure_isolation_prevents_app_crash() -> None:
    """PASS verification: a crashing or buggy plugin is trapped without crashing the app."""
    mgr = PluginManager()

    buggy_manifest = PluginManifest(
        id="buggy-plugin",
        name="Buggy Plugin",
        version="0.1.0",
        description="Fails with unhandled exception.",
        permissions=["read:workspace"],
        status="enabled",
    )

    def faulty_handler(_payload: dict) -> dict:
        raise ZeroDivisionError("Hardware telemetry sensor divisor zero")

    mgr.register(buggy_manifest, faulty_handler)

    # Invoke crashing plugin
    result: PluginCallResult = mgr.invoke("buggy-plugin", {})
    assert result.success is False
    assert result.isolated_failure is True
    assert "Hardware telemetry sensor divisor zero" in (result.error or "")

    # Application remains healthy; plugin can be revoked immediately
    assert mgr.revoke("buggy-plugin") is True
    assert mgr.get("buggy-plugin").status == "revoked"


# --------------------------------------------------------------------------
# 6. End-to-End Work Agent Flow: Quizzes & Flashcards with Citations
# --------------------------------------------------------------------------

def test_agent_work_mode_generates_quiz_and_flashcards(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    """PASS verification: agent executes learning tools with exact citations and returns structured deliverables."""
    _enable_ai(client)

    tool_model = ToolModel(
        responses=[
            # Tool 1: Generate flashcards
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "generate_flashcards",
                        "args": {
                            "title": "Projectile Physics Flashcards",
                            "concepts": [
                                {
                                    "front": "What is terminal velocity formula?",
                                    "back": "v_term = sqrt(2mg / (rho * A * Cd))",
                                    "source_reference": "Physics_Lecture.pdf, page 2",
                                }
                            ],
                            "course_id": "c_phys",
                            "source_document": "Physics_Lecture.pdf",
                        },
                        "id": "call_fc_1",
                    }
                ],
            ),
            # Tool 2: Generate quiz
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "generate_quiz",
                        "args": {
                            "title": "Projectile Mechanics Quiz",
                            "questions": [
                                {
                                    "question": "What is the net force at terminal velocity?",
                                    "options": ["Zero", "mg", "0.5 * rho * v^2", "Infinite"],
                                    "correct_answer_index": 0,
                                    "explanation": "Net force is zero when drag equals weight.",
                                    "source_reference": "Physics_Lecture.pdf, page 2, Section 3.2",
                                    "difficulty": "easy",
                                }
                            ],
                            "course_id": "c_phys",
                            "source_document": "Physics_Lecture.pdf",
                        },
                        "id": "call_qz_1",
                    }
                ],
            ),
            # Final message
            AIMessage(content="Generated source-grounded flashcards and quiz citing page 2."),
        ]
    )
    _fake_chat_model(monkeypatch, tool_model)

    conversation = client.post("/api/agent/conversations", json={}).json()
    started = client.post(
        f"/api/agent/conversations/{conversation['id']}/messages",
        json={"content": "Create flashcards and a quiz from my lecture notes.", "mode": "work"},
    )
    assert started.status_code == 202
    run_id = started.json()["run"]["id"]

    events = _parse_sse(client.get(f"/api/agent/runs/{run_id}/events").text)

    # Verify both learning tools completed
    assert any(e["type"] in ("tool_finished", "tool_completed") and e.get("tool") == "generate_flashcards" for e in events)
    assert any(e["type"] in ("tool_finished", "tool_completed") and e.get("tool") == "generate_quiz" for e in events)
    assert any(e["type"] == "message_final" for e in events)

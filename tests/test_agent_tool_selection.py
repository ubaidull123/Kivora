"""Task-scoped tool selection: the menu a Work run is given."""

from __future__ import annotations

import pytest

from kivora.agent.tool_selection import (
    ALL_GROUPS,
    READ_TOOLS,
    select_tools,
    selection_enabled,
)


def names(request: str, **kwargs) -> frozenset[str]:
    return select_tools(request, **kwargs).names


def test_read_tools_are_always_available() -> None:
    """Evidence comes first: even a pure writing task may need to look around."""
    for request in ["", "make a report on attention", "build a quiz"]:
        assert names(request) >= READ_TOOLS


def test_a_plain_question_gets_no_write_tools() -> None:
    """The common case must not include code execution or plugin control."""
    result = select_tools("What does scaled dot-product attention do?")
    assert "execute_code" not in result.names
    assert "generate_quiz" not in result.names
    assert "set_plugin_status" not in result.names
    assert "create_artifact" in result.names
    assert result.profile == "default"


def test_asking_for_a_document_adds_the_artifact_tool() -> None:
    result = select_tools("Create a DOCX report about my lab results")
    assert "create_artifact" in result.names
    assert "artifact" in result.intents
    assert result.restricted


def test_quizzes_select_quiz_tools_only_for_quiz_requests() -> None:
    quiz = select_tools("Make me 10 flashcards from lecture 7")
    assert {"generate_quiz", "generate_flashcards"} <= quiz.names
    assert "quiz" in quiz.intents

    prose = select_tools("Summarise lecture 7 for me")
    assert "generate_quiz" not in prose.names


def test_data_work_selects_the_code_runner() -> None:
    result = select_tools("Analyse this CSV and plot the RMSE by epoch")
    assert "execute_code" in result.names
    assert "code" in result.intents


def test_planning_requests_select_plan_tools() -> None:
    result = select_tools("Break down my revision into a study plan")
    assert {"create_plan", "get_plan", "update_plan_step"} <= result.names


def test_editing_a_note_selects_note_writers() -> None:
    result = select_tools("Rewrite my notes on eigenvalues")
    assert "update_note" in result.names
    assert "note_write" in result.intents


def test_moving_a_file_selects_filesystem_tools() -> None:
    result = select_tools("Move the file report.docx into the archive folder")
    assert "move_file" in result.names


def test_memory_and_plugins_are_opt_in() -> None:
    assert "save_memory" in select_tools("Remember that I prefer bullet points").names
    assert "save_memory" not in select_tools("Explain eigenvectors").names
    assert "list_plugins" in select_tools("Which plugins are installed?").names
    assert "list_plugins" not in select_tools("Summarise my notes").names


def test_context_can_supply_the_signal() -> None:
    """A note context means edits are likely, even if the wording is vague."""
    result = select_tools("fix this up", context_type="note")
    assert "update_note" in result.names
    assert "context_note" in result.intents


def test_attachments_suggest_an_artifact() -> None:
    result = select_tools("go through it", has_attachments=True)
    assert "create_artifact" in result.names


def test_selection_filters_against_bound_tools() -> None:
    """A selection can never widen beyond what the planner built."""
    available = frozenset({"read_file", "write_file", "create_artifact"})
    result = select_tools("Rewrite the notes in this file", available=available)
    assert result.names <= available
    assert "read_file" in result.names


def test_selection_switch_binds_everything(monkeypatch) -> None:
    monkeypatch.setenv("KIVORA_AGENT_TOOL_SELECTION", "0")
    assert selection_enabled() is False
    everything = frozenset().union(*ALL_GROUPS)
    result = select_tools("What is attention?")
    assert result.names == everything
    assert result.profile == "all"
    assert not result.restricted


@pytest.mark.parametrize(
    "text,intent",
    [
        ("Create slides for my presentation", "artifact"),
        ("Generate a PDF summary", "artifact"),
        ("Write a python script to parse the csv", "code"),
        ("Make practice questions from the lecture", "quiz"),
        ("Remember that my exam is in May", "memory"),
    ],
)
def test_intents_are_reported(text: str, intent: str) -> None:
    assert intent in select_tools(text).intents


def test_assignment_context_keeps_the_artifact_tool() -> None:
    """A plan step may only say "create the deliverable"; it still needs the
    writer, and context alone must not suppress the default groups."""
    result = select_tools(
        "Create the declared deliverable for this step.",
        context_type="assignment",
    )
    assert "create_artifact" in result.names
    assert "create_plan" in result.names
    assert result.profile.startswith("default")


def test_plan_scoped_run_always_can_create_its_deliverable() -> None:
    """A plan step is executed to produce a declared file.

    Regression: the step prompt names the deliverable as "analysis.ipynb", and
    the sentence-shaped artifact rule stopped at the dot in the filename, so
    create_artifact was filtered out and the package step finished with no file.
    """
    prompt = (
        'Step 2: Train the model in a notebook. Create the deliverable '
        '"analysis.ipynb" (format: ipynb). Work only on this step.'
    )
    selected = select_tools(prompt, context_type="assignment", plan_scoped=True)
    assert "create_artifact" in selected.names

    # Even without the format word, a plan run keeps the writer.
    bare = select_tools("Train the model.", context_type="assignment", plan_scoped=True)
    assert "create_artifact" in bare.names


def test_a_deliverable_format_alone_selects_the_artifact_tool() -> None:
    selected = select_tools("Produce analysis.ipynb for the assignment")
    assert "create_artifact" in selected.names
    assert "artifact_format" in selected.intents

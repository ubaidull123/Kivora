"""A created file is not a verified file."""

from __future__ import annotations

from kivora.agent.tool_registry import artifact_verdict


def test_passing_validation_is_reported_as_verified() -> None:
    verified, errors, notice = artifact_verdict(
        {"ok": True, "details": {"paragraphs": 12}, "errors": []}, "Saved."
    )
    assert verified is True
    assert errors == []
    assert notice == "Saved."


def test_failed_validation_is_not_a_success() -> None:
    verified, errors, notice = artifact_verdict(
        {"ok": False, "errors": ["DOCX has no text content"]}, "Saved."
    )
    assert verified is False
    assert errors == ["DOCX has no text content"]
    # The model is told what to say, rather than inferring success from an id.
    assert notice is not None
    assert "failed validation" in notice
    assert "do not claim it succeeded" in notice.lower()


def test_missing_or_malformed_validation_is_failed_closed() -> None:
    for payload in (None, {}, {"ok": "yes"}, {"errors": ["x"]}):
        verified, _errors, notice = artifact_verdict(payload, None)
        assert verified is False
        assert notice is not None


def test_validation_errors_are_bounded() -> None:
    _, errors, _ = artifact_verdict(
        {"ok": False, "errors": [f"problem {index}" for index in range(20)]}, None
    )
    assert len(errors) == 5

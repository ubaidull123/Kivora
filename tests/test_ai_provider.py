from __future__ import annotations

from types import SimpleNamespace

from kivora.ai import provider
from kivora.core.config import AIConfig


def test_redaction_removes_emails_keys_and_long_numbers() -> None:
    text = (
        "Email maya@example.com, key sk-abcdefghijklmnopqrstuv, "
        "backup ghp_abcdefghijklmnopqrstuvwxyz, card 1234567890123456"
    )
    redacted = provider.redact(text)
    assert "maya@example.com" not in redacted
    assert "sk-abcdefghijklmnopqrstuv" not in redacted
    assert "ghp_abcdefghijklmnopqrstuvwxyz" not in redacted
    assert "1234567890123456" not in redacted
    assert "[REDACTED_EMAIL]" in redacted
    assert "[REDACTED_KEY]" in redacted
    assert "[REDACTED_NUMBER]" in redacted


def test_prompt_hash_is_stable_and_redacted() -> None:
    first = provider.prompt_hash("hello maya@example.com")
    second = provider.prompt_hash("hello maya@example.com")
    other_email = provider.prompt_hash("hello tomas@example.com")
    other_text = provider.prompt_hash("hello, different content")
    assert first == second
    # Different emails redact to the same placeholder, so the hash matches.
    assert first == other_email
    assert first != other_text


def test_connection_success(monkeypatch) -> None:
    class FakeModel:
        def invoke(self, _prompt: str) -> SimpleNamespace:
            return SimpleNamespace(content="OK")

    monkeypatch.setattr(provider, "build_model", lambda config, key: FakeModel())
    result = provider.test_connection(AIConfig(enabled=True), "test-key")
    assert result.ok is True
    assert result.message == "OK"
    assert result.model == "gpt-4.1-mini"


def test_connection_against_a_real_openai_compatible_server(
    mock_openai_server: str,
) -> None:
    config = AIConfig(
        enabled=True,
        provider="custom",
        base_url=mock_openai_server,
        model="mock-model",
        temperature=0.1,
        max_tokens=16,
    )
    result = provider.test_connection(config, "test-key")
    assert result.ok is True, result.message
    assert "OK" in result.message
    assert result.model == "mock-model"


def test_connection_failure_is_returned_not_raised(monkeypatch) -> None:
    def fail(config, key):  # noqa: ANN001
        raise RuntimeError("provider unavailable")

    monkeypatch.setattr(provider, "build_model", fail)
    result = provider.test_connection(AIConfig(enabled=True), "test-key")
    assert result.ok is False
    assert "RuntimeError" in result.message
    assert "provider unavailable" in result.message


def test_build_model_rejects_incomplete_config() -> None:
    config = AIConfig(base_url="", model="")
    try:
        provider.build_model(config, "key")
    except provider.AIUnavailableError as exc:
        assert "base URL" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected AIUnavailableError")

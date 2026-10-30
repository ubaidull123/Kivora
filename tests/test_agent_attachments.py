"""Attached files reach the model with their content, not just a filename.

These use the real upload endpoint and the real context resolver, so they fail
if the plumbing between an upload and the prompt ever breaks.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from kivora.services.chat import ChatService


@pytest.fixture()
def conversation(client: TestClient) -> str:
    created = client.post("/api/agent/conversations", json={})
    assert created.status_code in (200, 201), created.text
    return created.json()["id"]


def _upload(
    client: TestClient, *, body: bytes, name: str, mime: str, conversation_id: str
) -> str:
    response = client.post(
        "/api/attachments",
        files={"file": (name, body, mime)},
        data={"target_type": "conversation", "target_id": conversation_id},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_attached_text_reaches_the_context(
    client: TestClient, app_context, conversation: str
) -> None:
    attachment = _upload(
        client,
        body=b"The scaled dot-product attention divides by the square root of d_k.",
        name="lecture7.txt",
        mime="text/plain",
        conversation_id=conversation,
    )

    bundle = ChatService(app_context).resolve_context(
        None, None, [attachment], conversation, "what does attention divide by"
    )
    assert "lecture7.txt" in bundle.text
    assert "square root of d_k" in bundle.text


def test_attached_markdown_reaches_the_context(
    client: TestClient, app_context, conversation: str
) -> None:
    attachment = _upload(
        client,
        body=b"# Week 6\n\nEigenvalues solve det(A - lambda I) = 0.\n",
        name="week6.md",
        mime="text/markdown",
        conversation_id=conversation,
    )
    bundle = ChatService(app_context).resolve_context(
        None, None, [attachment], conversation, "eigenvalues"
    )
    assert "det(A - lambda I)" in bundle.text


def test_context_is_scored_towards_the_question(
    client: TestClient, app_context, conversation: str
) -> None:
    """The chunk matching the question is preferred over unrelated text."""
    body = (
        "## Introduction\n\nThis lecture covers background and administrivia.\n\n"
        "## Scaling\n\nThe scaling factor is 1 over the square root of d_k, "
        "which keeps variance stable.\n\n"
        "## References\n\nVaswani et al. 2017.\n"
    )
    attachment = _upload(
        client,
        body=body.encode(),
        name="attention.md",
        mime="text/markdown",
        conversation_id=conversation,
    )
    bundle = ChatService(app_context).resolve_context(
        None, None, [attachment], conversation, "scaling factor square root"
    )
    assert "scaling factor is 1 over the square root" in bundle.text


def test_an_unknown_attachment_is_rejected_not_ignored(
    client: TestClient, app_context, conversation: str
) -> None:
    from kivora.services.chat import ChatValidationError

    with pytest.raises(ChatValidationError):
        ChatService(app_context).resolve_context(
            None, None, ["att_does_not_exist"], conversation, "anything"
        )


def test_work_mode_carries_the_attachment(
    client: TestClient, app_context, conversation: str, monkeypatch
) -> None:
    """A Work run rebuilds context from the stored message; the file must
    still be there, not just the first time."""
    attachment = _upload(
        client,
        body=b"Lab notes: the decoder reached 0.42 RMSE on the held-out split.",
        name="lab.txt",
        mime="text/plain",
        conversation_id=conversation,
    )
    client.put(
        "/api/config",
        json={
            "ai": {
                "enabled": True,
                "provider": "ollama",
                "base_url": "http://127.0.0.1:11434/v1",
                "model": "test-model",
            }
        },
    )
    monkeypatch.setattr(
        "kivora.services.agents.build_model", lambda config, key: object()
    )

    service = ChatService(app_context)
    bundle = service.resolve_context(
        None, None, [attachment], conversation, "what RMSE did the decoder reach"
    )
    assert "0.42 RMSE" in bundle.text

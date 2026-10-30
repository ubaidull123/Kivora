"""Context packing must not pay twice for the same passage."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from kivora.models import Attachment, ChatConversation, Course
from kivora.services.chat import ChatService


@pytest.fixture()
def two_uploads_with_the_same_page(app_context):
    with app_context.db.session() as session:
        course = Course(name="Natural Language Processing", code="CS 224N")
        conversation = ChatConversation(title="Context")
        session.add_all([course, conversation])
        session.flush()
        for name, path in (("lecture7.pdf", "a.pdf"), ("lecture7-copy.pdf", "b.pdf")):
            session.add(
                Attachment(
                    target_type="course",
                    target_id=course.id,
                    purpose="course_reading",
                    file_name=name,
                    mime="application/pdf",
                    size_bytes=120,
                    storage_path=path,
                    sha256="0" * 64,
                    preview_safe=True,
                )
            )
        session.commit()
        return course.id


class _FakeIngestion:
    """Two uploads whose first page is byte-for-byte the same text."""

    def __init__(self, _context) -> None:
        pass

    def read_attachment(self, _attachment_id):
        return SimpleNamespace(
            status="ok",
            chunks=[
                SimpleNamespace(
                    reference="page 1",
                    text="Scaled dot-product attention divides by the square root of d_k.",
                ),
                SimpleNamespace(
                    reference="page 2",
                    text="Multi-head attention concatenates the heads before projection.",
                ),
            ],
        )


def test_duplicate_passages_are_sent_once(
    app_context, two_uploads_with_the_same_page, monkeypatch
) -> None:
    monkeypatch.setattr("kivora.services.chat.IngestionService", _FakeIngestion)
    service = ChatService(app_context)
    text = service._read_context_files(
        "course", two_uploads_with_the_same_page, [], None, "attention"
    )

    assert text.count("divides by the square root") == 1
    assert text.count("Multi-head attention concatenates") == 1
    # Both uploads are still named, so the model knows where the text came from.
    assert "lecture7.pdf" in text
    assert "lecture7-copy.pdf" in text


def test_distinct_passages_are_all_kept(
    app_context, two_uploads_with_the_same_page, monkeypatch
) -> None:
    class _Distinct(_FakeIngestion):
        def read_attachment(self, attachment_id):
            base = super().read_attachment(attachment_id)
            return SimpleNamespace(
                status="ok",
                chunks=[
                    SimpleNamespace(
                        reference=chunk.reference,
                        text=f"{chunk.text} Upload {attachment_id[-4:]}",
                    )
                    for chunk in base.chunks
                ],
            )

    monkeypatch.setattr("kivora.services.chat.IngestionService", _Distinct)
    service = ChatService(app_context)
    text = service._read_context_files(
        "course", two_uploads_with_the_same_page, [], None, "attention"
    )
    assert text.count("divides by the square root") == 2

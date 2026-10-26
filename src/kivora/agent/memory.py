"""Workspace intelligence, knowledge indexing, and durable memory store (Spec §5).

Builds a reliable, searchable workspace knowledge index from canonical SQLite
records and parsed document chunks (PDFs, DOCX, XLSX, notebooks, notes).

Enforces exact source citations (page, cell, line range), truthful provenance,
and user-controlled durable memory retention with delete/inspect actions.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from sqlalchemy import func, select

from kivora.agent.policy import PermissionPolicy
from kivora.core.context import AppContext
from kivora.models import (
    AgentMemory,
    Artifact,
    Assignment,
    Attachment,
    Course,
    Note,
    SourceRef,
    utcnow,
)
from kivora.services.ingestion import IngestionService
from kivora.services.search import SearchService

logger = logging.getLogger(__name__)

TOKEN_RE = re.compile(r"[\w@.\-]+", re.UNICODE)


class WorkspaceKnowledgeIndex:
    """Workspace map and chunk-level knowledge index with exact citations."""

    def __init__(self, context: AppContext) -> None:
        self.context = context
        self.search_service = SearchService(context)
        self.ingestion = IngestionService(context)
        self.policy = PermissionPolicy(context)

    # ------------------------------------------------------------------
    # Workspace overview
    # ------------------------------------------------------------------

    def overview(self, limit: int = 10) -> dict[str, Any]:
        """Return a structured, bounded overview of courses, assignments, notes, and mounts."""
        with self.context.db.session() as session:
            # Active courses
            courses = session.scalars(
                select(Course)
                .where(Course.deleted_at.is_(None))
                .order_by(Course.name)
            ).all()

            # Active assignments with upcoming due dates
            assignments = session.scalars(
                select(Assignment)
                .where(Assignment.deleted_at.is_(None))
                .order_by(Assignment.due_at)
                .limit(limit)
            ).all()

            # Recent notes
            notes = session.scalars(
                select(Note)
                .where(Note.deleted_at.is_(None))
                .order_by(Note.updated_at.desc())
                .limit(limit)
            ).all()

            # File counts
            attachment_count = session.scalar(select(func.count(Attachment.id))) or 0
            artifact_count = session.scalar(
                select(func.count(Artifact.id)).where(Artifact.deleted_at.is_(None))
            ) or 0

            # Active external mounts
            grants = self.policy.list_active_grants()

            return {
                "courses": [
                    {
                        "id": c.id,
                        "name": c.name,
                        "code": c.code,
                        "term": c.term,
                        "color": c.color,
                    }
                    for c in courses
                ],
                "assignments": [
                    {
                        "id": a.id,
                        "title": a.title,
                        "due_at": a.due_at.isoformat(),
                        "priority": a.priority,
                        "status": a.status,
                        "course_id": a.course_id,
                    }
                    for a in assignments
                ],
                "recent_notes": [
                    {
                        "id": n.id,
                        "title": n.title,
                        "tags": n.tags,
                        "course_id": n.course_id,
                        "updated_at": n.updated_at.isoformat() if n.updated_at else None,
                    }
                    for n in notes
                ],
                "file_summary": {
                    "attachments": attachment_count,
                    "artifacts": artifact_count,
                },
                "mounts": [
                    {
                        "grant_id": g.id,
                        "path": f"/external/{g.id}",
                        "label": g.label,
                        "scope": g.scope,
                    }
                    for g in grants
                ],
                "namespaces": ["/workspace", "/scratch"] + [f"/external/{g.id}" for g in grants],
            }

    # ------------------------------------------------------------------
    # Knowledge search with chunk citations
    # ------------------------------------------------------------------

    def search_knowledge(self, query: str, limit: int = 8) -> list[dict[str, Any]]:
        """Search notes, assignments, and ingested document chunks.

        Returns ranked results with exact citation references (e.g. 'p. 2', 'Sheet1!A1:D10').
        """
        clean_query = query.strip()
        if not clean_query:
            return []

        tokens = [t.lower() for t in TOKEN_RE.findall(clean_query) if len(t) >= 2]
        results: list[dict[str, Any]] = []

        # 1. Search domain notes/assignments/courses via FTS
        try:
            fts_resp = self.search_service.search(clean_query[:200], limit=limit)
            for item in fts_resp.results:
                results.append({
                    "source_type": item.kind,
                    "source_id": item.id,
                    "title": item.title,
                    "course_name": item.course_name,
                    "reference": "note body" if item.kind == "note" else "assignment",
                    "excerpt": item.snippet.replace("[[", "").replace("]]", ""),
                    "score": 1.0,
                })
        except Exception:
            logger.debug("FTS search encountered error; falling back to chunk scan", exc_info=True)

        # 2. Search extracted chunks from attachments and artifacts
        try:
            files = self.ingestion.list_files()
            for file_entry in files:
                src_type = file_entry.get("source_type")
                src_id = file_entry.get("source_id")
                file_name = file_entry.get("name", "Document")
                course_name = file_entry.get("course_name")

                if not src_type or not src_id:
                    continue

                try:
                    if src_type == "attachment":
                        extraction = self.ingestion.read_attachment(src_id)
                    else:
                        extraction = self.ingestion.read_artifact(src_id)
                except Exception:
                    continue

                for chunk in extraction.chunks:
                    text_lower = chunk.text.lower()
                    matched_tokens = sum(1 for tok in tokens if tok in text_lower)
                    if matched_tokens > 0:
                        score = matched_tokens / max(len(tokens), 1)
                        # Extract a snippet around the matched token
                        first_pos = min(
                            (text_lower.find(tok) for tok in tokens if tok in text_lower),
                            default=0,
                        )
                        start = max(0, first_pos - 60)
                        end = min(len(chunk.text), first_pos + 200)
                        excerpt = chunk.text[start:end].strip()
                        if start > 0:
                            excerpt = "…" + excerpt
                        if end < len(chunk.text):
                            excerpt = excerpt + "…"

                        results.append({
                            "source_type": src_type,
                            "source_id": src_id,
                            "title": file_name,
                            "course_name": course_name,
                            "reference": chunk.reference,
                            "excerpt": excerpt,
                            "score": round(score, 2),
                        })
        except Exception:
            logger.warning("Error searching document chunks", exc_info=True)

        # Sort by score descending
        results.sort(key=lambda x: x.get("score", 0), reverse=True)
        return results[:limit]

    # ------------------------------------------------------------------
    # Citations record
    # ------------------------------------------------------------------

    def record_citation(
        self,
        run_id: str,
        source_type: str,
        source_id: str,
        reference: str,
        excerpt: str,
    ) -> SourceRef:
        """Store an audited citation link for a run."""
        with self.context.db.session() as session:
            ref = SourceRef(
                run_id=run_id,
                source_type=source_type,
                source_id=source_id,
                reference=reference,
                excerpt=excerpt[:2000],
            )
            session.add(ref)
            session.commit()
            session.refresh(ref)
            return ref


class DurableMemoryStore:
    """User-controlled durable facts, preferences, and course memories (Spec §5)."""

    def __init__(self, context: AppContext) -> None:
        self.context = context

    def list_memories(self, category: str | None = None) -> list[dict[str, Any]]:
        """List durable memories, optionally filtered by category."""
        with self.context.db.session() as session:
            stmt = select(AgentMemory).order_by(AgentMemory.updated_at.desc())
            if category:
                stmt = stmt.where(AgentMemory.category == category)
            rows = session.scalars(stmt).all()
            return [
                {
                    "id": m.id,
                    "category": m.category,
                    "key": m.key,
                    "content": m.content,
                    "source_ref": m.source_ref,
                    "created_at": m.created_at.isoformat(),
                    "updated_at": m.updated_at.isoformat(),
                }
                for m in rows
            ]

    def save_memory(
        self,
        key: str,
        content: str,
        category: str = "preference",
        source_ref: str | None = None,
    ) -> dict[str, Any]:
        """Save or update a durable memory entry."""
        clean_key = key.strip()[:128]
        if not clean_key:
            raise ValueError("Memory key cannot be empty.")
        clean_content = content.strip()
        if not clean_content:
            raise ValueError("Memory content cannot be empty.")

        with self.context.db.session() as session:
            stmt = select(AgentMemory).where(
                AgentMemory.key == clean_key,
                AgentMemory.category == category,
            )
            existing = session.scalars(stmt).first()
            if existing:
                existing.content = clean_content
                existing.source_ref = source_ref
                existing.updated_at = utcnow()
                session.commit()
                memory_id = existing.id
            else:
                new_mem = AgentMemory(
                    category=category,
                    key=clean_key,
                    content=clean_content,
                    source_ref=source_ref,
                )
                session.add(new_mem)
                session.commit()
                session.refresh(new_mem)
                memory_id = new_mem.id

            return {
                "id": memory_id,
                "category": category,
                "key": clean_key,
                "status": "saved",
            }

    def delete_memory(self, memory_id: str) -> bool:
        """Delete a durable memory entry."""
        with self.context.db.session() as session:
            mem = session.get(AgentMemory, memory_id)
            if mem is None:
                return False
            session.delete(mem)
            session.commit()
            return True

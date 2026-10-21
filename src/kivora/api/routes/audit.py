from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select

from kivora.api.deps import get_context
from kivora.core.context import AppContext
from kivora.models import AgentRun, Artifact, Assignment, Note
from kivora.schemas import AuditArtifactOut, AuditOut, AuditRunOut

router = APIRouter()


@router.get("/audit", response_model=AuditOut)
def audit(
    limit: int = Query(default=100, ge=1, le=500),
    context: AppContext = Depends(get_context),
) -> AuditOut:
    with context.db.session() as session:
        runs = list(
            session.scalars(
                select(AgentRun).order_by(AgentRun.started_at.desc()).limit(limit)
            ).all()
        )
        artifacts = list(
            session.scalars(
                select(Artifact)
                .where(Artifact.deleted_at.is_(None))
                .order_by(Artifact.created_at.desc())
                .limit(limit)
            ).all()
        )
        note_ids = {
            run.input_ref_id
            for run in runs
            if run.input_ref_type == "note" and run.input_ref_id
        }
        assignment_ids = {
            run.input_ref_id
            for run in runs
            if run.input_ref_type == "assignment" and run.input_ref_id
        }
        note_titles = {}
        if note_ids:
            note_titles = dict(
                session.execute(
                    select(Note.id, Note.title).where(Note.id.in_(note_ids))
                ).all()
            )
        assignment_titles = {}
        if assignment_ids:
            assignment_titles = dict(
                session.execute(
                    select(Assignment.id, Assignment.title).where(
                        Assignment.id.in_(assignment_ids)
                    )
                ).all()
            )

        return AuditOut(
            runs=[
                AuditRunOut(
                    id=run.id,
                    agent_type=run.agent_type,
                    status=run.status,
                    input_ref_type=run.input_ref_type,
                    input_ref_id=run.input_ref_id,
                    input_title=(
                        note_titles.get(run.input_ref_id or "")
                        if run.input_ref_type == "note"
                        else assignment_titles.get(run.input_ref_id or "")
                    ),
                    provider=run.provider,
                    model=run.model,
                    input_tokens=run.input_tokens,
                    output_tokens=run.output_tokens,
                    duration_ms=run.duration_ms,
                    error_code=run.error_code,
                    started_at=run.started_at,
                    finished_at=run.finished_at,
                )
                for run in runs
            ],
            artifacts=[
                AuditArtifactOut(
                    id=artifact.id,
                    title=artifact.title,
                    format=artifact.format,
                    status=artifact.status,
                    size_bytes=artifact.size_bytes,
                    created_at=artifact.created_at,
                )
                for artifact in artifacts
            ],
        )

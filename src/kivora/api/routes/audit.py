from __future__ import annotations

from datetime import UTC, datetime, timedelta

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
    agent_type: str | None = Query(default=None, max_length=32),
    run_status: str | None = Query(default=None, alias="status", max_length=16),
    days: int | None = Query(default=None, ge=1, le=3650),
    context: AppContext = Depends(get_context),
) -> AuditOut:
    cutoff = datetime.now(UTC) - timedelta(days=days) if days else None
    with context.db.session() as session:
        run_query = select(AgentRun).order_by(AgentRun.started_at.desc())
        artifact_query = (
            select(Artifact)
            .where(Artifact.deleted_at.is_(None))
            .order_by(Artifact.created_at.desc())
        )
        if agent_type:
            run_query = run_query.where(AgentRun.agent_type == agent_type)
        if run_status:
            run_query = run_query.where(AgentRun.status == run_status)
        if cutoff is not None:
            run_query = run_query.where(AgentRun.started_at >= cutoff)
            artifact_query = artifact_query.where(Artifact.created_at >= cutoff)
        runs = list(session.scalars(run_query.limit(limit)).all())
        artifacts = list(session.scalars(artifact_query.limit(limit)).all())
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

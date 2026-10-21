from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from kivora.core.context import AppContext
from kivora.models import Assignment, ChecklistItem, Course, utcnow
from kivora.schemas import (
    AssignmentCreate,
    AssignmentOut,
    AssignmentSummary,
    AssignmentUpdate,
    ChecklistItemCreate,
    ChecklistItemOut,
    ChecklistItemUpdate,
)
from kivora.services.courses import CourseNotFoundError
from kivora.services.time import (
    day_end_utc,
    day_start_utc,
    timezone_or_utc,
    validate_timezone,
)


class AssignmentNotFoundError(LookupError):
    pass


class DuplicateAssignmentError(ValueError):
    pass


class AssignmentValidationError(ValueError):
    pass


class AssignmentService:
    def __init__(self, context: AppContext) -> None:
        self.context = context

    def _timezone(self) -> str:
        return timezone_or_utc(self.context.config.timezone)

    def _base_query(self):  # noqa: ANN201
        return (
            select(Assignment)
            .join(Course, Assignment.course_id == Course.id)
            .where(
                Assignment.deleted_at.is_(None),
                Course.deleted_at.is_(None),
            )
            .options(
                selectinload(Assignment.course),
                selectinload(Assignment.checklist),
            )
        )

    def _find_model(self, session, assignment_id: str) -> Assignment:  # noqa: ANN001
        assignment = session.scalar(
            self._base_query().where(Assignment.id == assignment_id)
        )
        if assignment is None:
            raise AssignmentNotFoundError("Assignment not found")
        return assignment

    @staticmethod
    def _ensure_course(session, course_id: str) -> Course:  # noqa: ANN001
        course = session.scalar(
            select(Course).where(
                Course.id == course_id, Course.deleted_at.is_(None)
            )
        )
        if course is None:
            raise CourseNotFoundError("Course not found")
        return course

    @staticmethod
    def _ensure_unique_title(
        session, course_id: str, title: str, exclude_id: str | None = None
    ) -> None:  # noqa: ANN001
        query = select(Assignment.id).where(
            Assignment.course_id == course_id,
            func.lower(Assignment.title) == title.lower(),
            Assignment.deleted_at.is_(None),
        )
        if exclude_id:
            query = query.where(Assignment.id != exclude_id)
        if session.scalar(query) is not None:
            raise DuplicateAssignmentError(
                "An assignment with that title already exists in this course"
            )

    @staticmethod
    def _summary(assignment: Assignment) -> AssignmentSummary:
        checklist = assignment.checklist or []
        done = sum(1 for item in checklist if item.done)
        return AssignmentSummary(
            id=assignment.id,
            course_id=assignment.course_id,
            course_name=assignment.course.name,
            course_color=assignment.course.color,
            title=assignment.title,
            due_at=assignment.due_at,
            priority=assignment.priority,  # type: ignore[arg-type]
            status=assignment.status,  # type: ignore[arg-type]
            position=assignment.position,
            checklist_done=done,
            checklist_total=len(checklist),
        )

    @staticmethod
    def _out(assignment: Assignment) -> AssignmentOut:
        return AssignmentOut(
            id=assignment.id,
            course_id=assignment.course_id,
            course_name=assignment.course.name,
            course_color=assignment.course.color,
            title=assignment.title,
            description=assignment.description,
            due_at=assignment.due_at,
            timezone=assignment.timezone,
            status=assignment.status,  # type: ignore[arg-type]
            priority=assignment.priority,  # type: ignore[arg-type]
            position=assignment.position,
            checklist=[
                ChecklistItemOut(
                    id=item.id,
                    text=item.text,
                    done=item.done,
                    position=item.position,
                )
                for item in sorted(assignment.checklist or [], key=lambda item: item.position)
            ],
            created_at=assignment.created_at,
            updated_at=assignment.updated_at,
        )

    def list(
        self,
        course_id: str | None = None,
        status: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
    ) -> list[AssignmentSummary]:
        timezone = self._timezone()
        query = self._base_query()
        if course_id:
            query = query.where(Assignment.course_id == course_id)
        if status:
            query = query.where(Assignment.status == status)
        if from_date:
            query = query.where(Assignment.due_at >= day_start_utc(from_date, timezone))
        if to_date:
            query = query.where(Assignment.due_at < day_end_utc(to_date, timezone))
        query = query.order_by(Assignment.due_at, Assignment.position)

        with self.context.db.session() as session:
            assignments = list(session.scalars(query).all())
            return [self._summary(item) for item in assignments]

    def get(self, assignment_id: str) -> AssignmentOut:
        with self.context.db.session() as session:
            return self._out(self._find_model(session, assignment_id))

    def reorder(self, course_id: str, assignment_ids: list[str]) -> None:
        with self.context.db.session() as session:
            self._ensure_course(session, course_id)
            rows = list(
                session.scalars(
                    select(Assignment).where(
                        Assignment.course_id == course_id,
                        Assignment.deleted_at.is_(None),
                    )
                ).all()
            )
            by_id = {row.id: row for row in rows}
            if len(assignment_ids) != len(set(assignment_ids)):
                raise AssignmentValidationError(
                    "Assignment order contains duplicate ids"
                )
            if set(assignment_ids) != set(by_id):
                raise AssignmentValidationError(
                    "Assignment order must include every assignment in the course"
                )
            for position, assignment_id in enumerate(assignment_ids):
                by_id[assignment_id].position = position
            session.commit()

    def create(self, data: AssignmentCreate) -> AssignmentOut:
        title = data.title.strip()
        if not title:
            raise AssignmentValidationError("Assignment title is required")
        timezone = data.timezone or self._timezone()
        try:
            validate_timezone(timezone)
        except ValueError as exc:
            raise AssignmentValidationError(str(exc)) from exc

        with self.context.db.session() as session:
            self._ensure_course(session, data.course_id)
            self._ensure_unique_title(session, data.course_id, title)
            max_position = (
                session.scalar(
                    select(func.max(Assignment.position)).where(
                        Assignment.course_id == data.course_id,
                        Assignment.deleted_at.is_(None),
                    )
                )
                or 0
            )
            assignment = Assignment(
                course_id=data.course_id,
                title=title,
                description=(data.description or "").strip() or None,
                due_at=data.due_at,
                timezone=timezone,
                status=data.status,
                priority=data.priority,
                position=data.position if data.position is not None else max_position + 1,
            )
            session.add(assignment)
            session.flush()
            for index, text in enumerate(data.checklist):
                cleaned = text.strip()
                if cleaned:
                    session.add(
                        ChecklistItem(
                            assignment_id=assignment.id,
                            text=cleaned,
                            position=index,
                        )
                    )
            session.commit()
            session.refresh(assignment)
            return self._out(self._find_model(session, assignment.id))

    def update(self, assignment_id: str, data: AssignmentUpdate) -> AssignmentOut:
        with self.context.db.session() as session:
            assignment = self._find_model(session, assignment_id)
            course_id = data.course_id or assignment.course_id

            if data.course_id is not None and data.course_id != assignment.course_id:
                self._ensure_course(session, data.course_id)
                assignment.course_id = data.course_id

            if data.title is not None:
                title = data.title.strip()
                if not title:
                    raise AssignmentValidationError("Assignment title is required")
                self._ensure_unique_title(
                    session,
                    course_id,
                    title,
                    exclude_id=assignment_id,
                )
                assignment.title = title

            if data.description is not None:
                assignment.description = data.description.strip() or None
            if data.due_at is not None:
                assignment.due_at = data.due_at
            if data.timezone is not None:
                try:
                    validate_timezone(data.timezone)
                except ValueError as exc:
                    raise AssignmentValidationError(str(exc)) from exc
                assignment.timezone = data.timezone
            if data.status is not None:
                assignment.status = data.status
            if data.priority is not None:
                assignment.priority = data.priority
            if data.position is not None:
                assignment.position = data.position

            session.commit()
            return self._out(self._find_model(session, assignment_id))

    def delete(self, assignment_id: str) -> None:
        with self.context.db.session() as session:
            assignment = self._find_model(session, assignment_id)
            assignment.deleted_at = utcnow()
            session.commit()

    def set_status(self, assignment_id: str, status: str) -> AssignmentOut:
        with self.context.db.session() as session:
            assignment = self._find_model(session, assignment_id)
            assignment.status = status
            session.commit()
            return self._out(self._find_model(session, assignment_id))

    def _find_item(self, session, assignment_id: str, item_id: str) -> ChecklistItem:  # noqa: ANN001
        self._find_model(session, assignment_id)
        item = session.scalar(
            select(ChecklistItem).where(
                ChecklistItem.id == item_id,
                ChecklistItem.assignment_id == assignment_id,
            )
        )
        if item is None:
            raise AssignmentNotFoundError("Checklist item not found")
        return item

    def add_checklist_item(
        self, assignment_id: str, data: ChecklistItemCreate
    ) -> ChecklistItemOut:
        with self.context.db.session() as session:
            self._find_model(session, assignment_id)
            max_position = (
                session.scalar(
                    select(func.max(ChecklistItem.position)).where(
                        ChecklistItem.assignment_id == assignment_id
                    )
                )
                or 0
            )
            text = data.text.strip()
            if not text:
                raise AssignmentValidationError("Checklist text is required")
            item = ChecklistItem(
                assignment_id=assignment_id,
                text=text,
                position=data.position
                if data.position is not None
                else max_position + 1,
            )
            session.add(item)
            session.commit()
            session.refresh(item)
            return ChecklistItemOut(
                id=item.id, text=item.text, done=item.done, position=item.position
            )

    def update_checklist_item(
        self, assignment_id: str, item_id: str, data: ChecklistItemUpdate
    ) -> ChecklistItemOut:
        with self.context.db.session() as session:
            item = self._find_item(session, assignment_id, item_id)
            if data.text is not None:
                text = data.text.strip()
                if not text:
                    raise AssignmentValidationError("Checklist text is required")
                item.text = text
            if data.done is not None:
                item.done = data.done
            if data.position is not None:
                item.position = data.position
            session.commit()
            session.refresh(item)
            return ChecklistItemOut(
                id=item.id, text=item.text, done=item.done, position=item.position
            )

    def delete_checklist_item(self, assignment_id: str, item_id: str) -> None:
        with self.context.db.session() as session:
            item = self._find_item(session, assignment_id, item_id)
            session.delete(item)
            session.commit()

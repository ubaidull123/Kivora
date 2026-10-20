from __future__ import annotations

from sqlalchemy import func, or_, select, update

from kivora.core.context import AppContext
from kivora.models import Assignment, Course, Note, utcnow
from kivora.schemas import CourseCreate, CourseOut, CourseUpdate


class CourseNotFoundError(LookupError):
    pass


class DuplicateCourseError(ValueError):
    pass


class CourseValidationError(ValueError):
    pass


class CourseService:
    def __init__(self, context: AppContext) -> None:
        self.context = context

    def _counts(self, session) -> tuple[dict[str, int], dict[str, int]]:  # noqa: ANN001
        total = dict(
            session.execute(
                select(Assignment.course_id, func.count(Assignment.id))
                .where(Assignment.deleted_at.is_(None))
                .group_by(Assignment.course_id)
            ).all()
        )
        open_count = dict(
            session.execute(
                select(Assignment.course_id, func.count(Assignment.id))
                .where(
                    Assignment.deleted_at.is_(None),
                    Assignment.status != "done",
                )
                .group_by(Assignment.course_id)
            ).all()
        )
        return total, open_count

    def _to_out(self, course: Course, total: int, open_count: int) -> CourseOut:
        return CourseOut(
            id=course.id,
            name=course.name,
            code=course.code,
            term=course.term,
            color=course.color,
            description=course.description,
            position=course.position,
            assignment_count=total,
            open_assignment_count=open_count,
            created_at=course.created_at,
            updated_at=course.updated_at,
        )

    def _find_model(self, session, course_id: str) -> Course:  # noqa: ANN001
        course = session.scalar(
            select(Course).where(
                Course.id == course_id, Course.deleted_at.is_(None)
            )
        )
        if course is None:
            raise CourseNotFoundError("Course not found")
        return course

    def _ensure_unique_name(
        self, session, name: str, exclude_id: str | None = None
    ) -> None:  # noqa: ANN001
        query = select(Course.id).where(
            func.lower(Course.name) == name.lower(),
            Course.deleted_at.is_(None),
        )
        if exclude_id:
            query = query.where(Course.id != exclude_id)
        if session.scalar(query) is not None:
            raise DuplicateCourseError("A course with that name already exists")

    def list(self) -> list[CourseOut]:
        with self.context.db.session() as session:
            courses = list(
                session.scalars(
                    select(Course)
                    .where(Course.deleted_at.is_(None))
                    .order_by(Course.position, func.lower(Course.name))
                ).all()
            )
            total, open_count = self._counts(session)
            return [
                self._to_out(course, total.get(course.id, 0), open_count.get(course.id, 0))
                for course in courses
            ]

    def get(self, course_id: str) -> CourseOut:
        with self.context.db.session() as session:
            course = self._find_model(session, course_id)
            total, open_count = self._counts(session)
            return self._to_out(
                course, total.get(course.id, 0), open_count.get(course.id, 0)
            )

    def create(self, data: CourseCreate) -> CourseOut:
        name = data.name.strip()
        if not name:
            raise CourseValidationError("Course name is required")

        with self.context.db.session() as session:
            self._ensure_unique_name(session, name)
            max_position = session.scalar(select(func.max(Course.position))) or 0
            course = Course(
                name=name,
                code=(data.code or "").strip() or None,
                term=(data.term or "").strip() or None,
                color=data.color.upper(),
                description=(data.description or "").strip() or None,
                position=data.position if data.position is not None else max_position + 1,
            )
            session.add(course)
            session.commit()
            session.refresh(course)
            return self._to_out(course, 0, 0)

    def update(self, course_id: str, data: CourseUpdate) -> CourseOut:
        with self.context.db.session() as session:
            course = self._find_model(session, course_id)
            if data.name is not None:
                name = data.name.strip()
                if not name:
                    raise CourseValidationError("Course name is required")
                self._ensure_unique_name(session, name, exclude_id=course_id)
                course.name = name
            if data.code is not None:
                course.code = data.code.strip() or None
            if data.term is not None:
                course.term = data.term.strip() or None
            if data.color is not None:
                course.color = data.color.upper()
            if data.description is not None:
                course.description = data.description.strip() or None
            if data.position is not None:
                course.position = data.position
            session.commit()
            session.refresh(course)
            total, open_count = self._counts(session)
            return self._to_out(
                course, total.get(course.id, 0), open_count.get(course.id, 0)
            )

    def delete(self, course_id: str) -> None:
        with self.context.db.session() as session:
            course = self._find_model(session, course_id)
            now = utcnow()
            course.deleted_at = now
            assignment_ids = select(Assignment.id).where(
                Assignment.course_id == course_id,
                Assignment.deleted_at.is_(None),
            )
            session.execute(
                update(Assignment)
                .where(
                    Assignment.course_id == course_id,
                    Assignment.deleted_at.is_(None),
                )
                .values(deleted_at=now)
            )
            session.execute(
                update(Note)
                .where(
                    Note.deleted_at.is_(None),
                    or_(Note.course_id == course_id, Note.assignment_id.in_(assignment_ids)),
                )
                .values(deleted_at=now)
            )
            session.commit()

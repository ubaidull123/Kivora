from __future__ import annotations

import calendar as calendar_module
from datetime import date, datetime, timedelta

from sqlalchemy import and_, func, select
from sqlalchemy.orm import selectinload

from kivora.core.context import AppContext
from kivora.models import Assignment, Course, Note
from kivora.schemas import (
    CalendarDay,
    CalendarOut,
    CalendarRangeOut,
    DashboardCounts,
    DashboardOut,
    DayGroup,
    RecentNote,
    UpcomingOut,
)
from kivora.services.assignments import AssignmentService
from kivora.services.time import (
    day_start_utc,
    local_date,
    local_today,
    timezone_or_utc,
)


class DashboardValidationError(ValueError):
    pass


class DashboardService:
    def __init__(self, context: AppContext) -> None:
        self.context = context

    def _timezone(self) -> str:
        return timezone_or_utc(self.context.config.timezone)

    @staticmethod
    def _query_range(session, start: datetime, end: datetime):  # noqa: ANN001, ANN201
        return session.scalars(
            select(Assignment)
            .join(Course, Assignment.course_id == Course.id)
            .where(
                Assignment.deleted_at.is_(None),
                Course.deleted_at.is_(None),
                Assignment.due_at >= start,
                Assignment.due_at < end,
            )
            .options(
                selectinload(Assignment.course),
                selectinload(Assignment.checklist),
            )
            .order_by(Assignment.due_at, Assignment.position)
        ).all()

    def _group_days(
        self,
        assignments,  # noqa: ANN001
        start_day: date,
        days: int,
        timezone: str,
    ) -> list[DayGroup]:
        buckets: dict[date, list] = {
            start_day + timedelta(days=offset): [] for offset in range(days)
        }
        for assignment in assignments:
            day = local_date(assignment.due_at, timezone)
            if day in buckets:
                buckets[day].append(AssignmentService._summary(assignment))
        return [
            DayGroup(date=day, items=buckets[day])
            for day in sorted(buckets)
        ]

    def upcoming(self, days: int = 7) -> UpcomingOut:
        if days < 1 or days > 60:
            raise DashboardValidationError("days must be between 1 and 60")
        timezone = self._timezone()
        start_day = local_today(timezone)
        start = day_start_utc(start_day, timezone)
        end = day_start_utc(start_day + timedelta(days=days), timezone)
        with self.context.db.session() as session:
            assignments = self._query_range(session, start, end)
        return UpcomingOut(
            timezone=timezone,
            days=self._group_days(assignments, start_day, days, timezone),
        )

    def calendar_range(self, start: date, days: int) -> CalendarRangeOut:
        if days < 1 or days > 62:
            raise DashboardValidationError("days must be between 1 and 62")
        timezone = self._timezone()
        start_utc = day_start_utc(start, timezone)
        end_utc = day_start_utc(start + timedelta(days=days), timezone)
        with self.context.db.session() as session:
            assignments = self._query_range(session, start_utc, end_utc)
        return CalendarRangeOut(
            timezone=timezone,
            days=self._group_days(assignments, start, days, timezone),
        )

    def dashboard(self) -> DashboardOut:
        timezone = self._timezone()
        today = local_today(timezone)
        start = day_start_utc(today, timezone)
        end = day_start_utc(today + timedelta(days=8), timezone)

        with self.context.db.session() as session:
            assignments = self._query_range(session, start, end)
            course_count = session.scalar(
                select(func.count(Course.id)).where(Course.deleted_at.is_(None))
            ) or 0
            assignment_count = session.scalar(
                select(func.count(Assignment.id))
                .join(Course, Assignment.course_id == Course.id)
                .where(
                    Assignment.deleted_at.is_(None),
                    Course.deleted_at.is_(None),
                )
            ) or 0
            note_rows = session.execute(
                select(Note, Course)
                .outerjoin(
                    Course,
                    and_(
                        Note.course_id == Course.id,
                        Course.deleted_at.is_(None),
                    ),
                )
                .where(Note.deleted_at.is_(None))
                .order_by(Note.updated_at.desc())
                .limit(5)
            ).all()

        grouped = self._group_days(assignments, today, 8, timezone)
        recent_notes = [
            RecentNote(
                id=note.id,
                title=note.title,
                updated_at=note.updated_at,
                course_id=note.course_id,
                course_name=course.name if course is not None else None,
                course_color=course.color if course is not None else None,
            )
            for note, course in note_rows
        ]
        return DashboardOut(
            timezone=timezone,
            today=grouped[0].items,
            next_days=grouped[1:],
            recent_notes=recent_notes,
            counts=DashboardCounts(
                courses=course_count,
                assignments=assignment_count,
                due_this_week=sum(len(group.items) for group in grouped),
            ),
        )

    def calendar(self, month: str) -> CalendarOut:
        try:
            parsed = datetime.strptime(month, "%Y-%m")
        except ValueError as exc:
            raise DashboardValidationError("month must be formatted as YYYY-MM") from exc

        timezone = self._timezone()
        first = date(parsed.year, parsed.month, 1)
        last_day = calendar_module.monthrange(parsed.year, parsed.month)[1]
        next_month = first + timedelta(days=last_day)
        start = day_start_utc(first, timezone)
        end = day_start_utc(next_month, timezone)

        with self.context.db.session() as session:
            assignments = self._query_range(session, start, end)

        buckets: dict[date, list] = {
            first + timedelta(days=offset): [] for offset in range(last_day)
        }
        for assignment in assignments:
            day = local_date(assignment.due_at, timezone)
            if day in buckets:
                buckets[day].append(AssignmentService._summary(assignment))

        return CalendarOut(
            month=month,
            timezone=timezone,
            days=[
                CalendarDay(date=day, count=len(buckets[day]), items=buckets[day])
                for day in sorted(buckets)
            ],
        )

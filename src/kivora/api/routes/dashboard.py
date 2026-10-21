from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status

from kivora.api.deps import get_context
from kivora.core.context import AppContext
from kivora.schemas import (
    CalendarOut,
    CalendarRangeOut,
    DashboardOut,
    UpcomingOut,
)
from kivora.services.dashboard import DashboardService, DashboardValidationError

router = APIRouter()


def _service(context: AppContext = Depends(get_context)) -> DashboardService:
    return DashboardService(context)


def _invalid(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail={"code": "invalid_request", "message": message},
    )


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(service: DashboardService = Depends(_service)) -> DashboardOut:
    return service.dashboard()


@router.get("/upcoming", response_model=UpcomingOut)
def upcoming(
    days: int = Query(default=7, ge=1, le=60),
    service: DashboardService = Depends(_service),
) -> UpcomingOut:
    try:
        return service.upcoming(days=days)
    except DashboardValidationError as exc:
        raise _invalid(str(exc)) from exc


@router.get("/calendar/range", response_model=CalendarRangeOut)
def calendar_range(
    start: date = Query(description="First day in YYYY-MM-DD format"),
    days: int = Query(default=7, ge=1, le=62),
    service: DashboardService = Depends(_service),
) -> CalendarRangeOut:
    try:
        return service.calendar_range(start, days)
    except DashboardValidationError as exc:
        raise _invalid(str(exc)) from exc


@router.get("/calendar", response_model=CalendarOut)
def calendar(
    month: str = Query(description="Month in YYYY-MM format"),
    service: DashboardService = Depends(_service),
) -> CalendarOut:
    try:
        return service.calendar(month)
    except DashboardValidationError as exc:
        raise _invalid(str(exc)) from exc

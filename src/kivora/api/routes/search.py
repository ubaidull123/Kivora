from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from kivora.api.deps import get_context
from kivora.core.context import AppContext
from kivora.schemas import SearchResponse
from kivora.services.search import SearchService, SearchValidationError

router = APIRouter()


def _service(context: AppContext = Depends(get_context)) -> SearchService:
    return SearchService(context)


@router.get("/search", response_model=SearchResponse)
def search(
    q: str = Query(min_length=2, max_length=200),
    result_type: list[Literal["note", "assignment", "course"]] | None = Query(
        default=None, alias="type"
    ),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0, le=5000),
    service: SearchService = Depends(_service),
) -> SearchResponse:
    try:
        return service.search(q, types=result_type, limit=limit, offset=offset)
    except SearchValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "invalid_search", "message": str(exc)},
        ) from exc

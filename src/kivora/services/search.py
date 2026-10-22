from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import text

from kivora.core.context import AppContext
from kivora.schemas import SearchResponse, SearchResult

TOKEN_RE = re.compile(r"[\w@.\-]+", re.UNICODE)
FTS_OPERATORS = {"and", "or", "not", "near"}

NOTES_SQL = """
-- @safe-raw: FTS5 MATCH and snippet() cannot be expressed through the ORM.
SELECT n.id,
       n.title,
       snippet(notes_fts, 1, '[[', ']]', '…', 24) AS title_snippet,
       snippet(notes_fts, 2, '[[', ']]', '…', 24) AS body_snippet,
       bm25(notes_fts) AS rank,
       n.updated_at AS updated_at,
       c.name AS course_name,
       c.color AS course_color
FROM notes_fts
JOIN notes n ON n.id = notes_fts.id
LEFT JOIN courses c ON c.id = n.course_id
WHERE notes_fts MATCH :match
  AND n.deleted_at IS NULL
ORDER BY rank
LIMIT :limit
"""

ASSIGNMENTS_SQL = """
-- @safe-raw: FTS5 MATCH and snippet() cannot be expressed through the ORM.
SELECT a.id,
       a.title,
       snippet(assignments_fts, 1, '[[', ']]', '…', 24) AS title_snippet,
       snippet(assignments_fts, 2, '[[', ']]', '…', 24) AS body_snippet,
       bm25(assignments_fts) AS rank,
       a.due_at AS due_at,
       c.name AS course_name,
       c.color AS course_color
FROM assignments_fts
JOIN assignments a ON a.id = assignments_fts.id
JOIN courses c ON c.id = a.course_id
WHERE assignments_fts MATCH :match
  AND a.deleted_at IS NULL
  AND c.deleted_at IS NULL
ORDER BY rank
LIMIT :limit
"""

COURSES_SQL = """
-- @safe-raw: FTS5 MATCH and snippet() cannot be expressed through the ORM.
SELECT c.id,
       c.name AS title,
       snippet(courses_fts, 1, '[[', ']]', '…', 24) AS title_snippet,
       snippet(courses_fts, 4, '[[', ']]', '…', 24) AS body_snippet,
       bm25(courses_fts) AS rank,
       c.updated_at AS updated_at,
       c.name AS course_name,
       c.color AS course_color
FROM courses_fts
JOIN courses c ON c.id = courses_fts.id
WHERE courses_fts MATCH :match
  AND c.deleted_at IS NULL
ORDER BY rank
LIMIT :limit
"""


LIKE_NOTES_SQL = """
-- @safe-raw: substring fallback for FTS misses
SELECT n.id,
       n.title,
       n.title AS title_snippet,
       n.body AS body_snippet,
       1.0 AS rank,
       n.updated_at AS updated_at,
       c.name AS course_name,
       c.color AS course_color,
       NULL AS due_at
FROM notes n
LEFT JOIN courses c ON c.id = n.course_id
WHERE n.deleted_at IS NULL
  AND (lower(n.title) LIKE :pattern ESCAPE '!'
       OR lower(n.body) LIKE :pattern ESCAPE '!')
ORDER BY n.updated_at DESC
LIMIT :limit
"""

LIKE_ASSIGNMENTS_SQL = """
-- @safe-raw: substring fallback for FTS misses
SELECT a.id,
       a.title,
       a.title AS title_snippet,
       a.description AS body_snippet,
       1.0 AS rank,
       a.updated_at AS updated_at,
       c.name AS course_name,
       c.color AS course_color,
       a.due_at AS due_at
FROM assignments a
JOIN courses c ON c.id = a.course_id
WHERE a.deleted_at IS NULL
  AND c.deleted_at IS NULL
  AND (lower(a.title) LIKE :pattern ESCAPE '!'
       OR lower(coalesce(a.description, '')) LIKE :pattern ESCAPE '!')
ORDER BY a.updated_at DESC
LIMIT :limit
"""

LIKE_COURSES_SQL = """
-- @safe-raw: substring fallback for FTS misses
SELECT c.id,
       c.name AS title,
       c.name AS title_snippet,
       c.description AS body_snippet,
       1.0 AS rank,
       c.updated_at AS updated_at,
       c.name AS course_name,
       c.color AS course_color,
       NULL AS due_at
FROM courses c
WHERE c.deleted_at IS NULL
  AND (lower(c.name) LIKE :pattern ESCAPE '!'
       OR lower(coalesce(c.code, '')) LIKE :pattern ESCAPE '!'
       OR lower(coalesce(c.term, '')) LIKE :pattern ESCAPE '!'
       OR lower(coalesce(c.description, '')) LIKE :pattern ESCAPE '!')
ORDER BY c.updated_at DESC
LIMIT :limit
"""


class SearchValidationError(ValueError):
    pass


class SearchService:
    def __init__(self, context: AppContext) -> None:
        self.context = context

    @staticmethod
    def _match(query: str) -> str:
        tokens = [
            token
            for token in TOKEN_RE.findall(query.lower())
            if token and token not in FTS_OPERATORS
        ]
        if not tokens:
            return ""
        return " OR ".join(f'"{token}"*' for token in tokens)

    @staticmethod
    def _parse_datetime(value: object) -> datetime | None:
        if value is None:
            return None
        if isinstance(value, datetime):
            parsed = value
        else:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        return parsed.astimezone(UTC)

    def _run(self, sql: str, match: str, limit: int, kind: str) -> list[SearchResult]:
        with self.context.db.session() as session:
            rows = session.execute(
                text(sql), {"match": match, "limit": limit}
            ).mappings()
            results: list[SearchResult] = []
            for row in rows:
                title_snippet = row.get("title_snippet") or ""
                body_snippet = row.get("body_snippet") or ""
                if "[[" in title_snippet:
                    snippet = title_snippet
                elif "[[" in body_snippet:
                    snippet = body_snippet
                else:
                    snippet = row["title"]
                results.append(
                    SearchResult(
                        kind=kind,  # type: ignore[arg-type]
                        id=row["id"],
                        title=row["title"],
                        snippet=snippet,
                        rank=float(row["rank"]),
                        updated_at=self._parse_datetime(row.get("updated_at")),
                        due_at=self._parse_datetime(row.get("due_at")),
                        course_name=row.get("course_name"),
                        course_color=row.get("course_color"),
                    )
                )
            return results

    @staticmethod
    def _excerpt(text: str, query: str) -> str:
        cleaned = " ".join((text or "").split())
        if not cleaned:
            return ""
        lowered = cleaned.casefold()
        needle = query.casefold()
        index = lowered.find(needle)
        if index < 0:
            return cleaned[:140]
        start = max(0, index - 45)
        end = min(len(cleaned), index + len(query) + 75)
        prefix = "…" if start else ""
        suffix = "…" if end < len(cleaned) else ""
        return (
            f"{prefix}{cleaned[start:index]}[[{cleaned[index:index + len(query)]}]]"
            f"{cleaned[index + len(query):end]}{suffix}"
        )

    def _run_like(
        self, sql: str, pattern: str, query: str, limit: int, kind: str
    ) -> list[SearchResult]:
        with self.context.db.session() as session:
            rows = session.execute(
                text(sql), {"pattern": pattern, "limit": limit}
            ).mappings()
            results: list[SearchResult] = []
            for row in rows:
                results.append(
                    SearchResult(
                        kind=kind,  # type: ignore[arg-type]
                        id=row["id"],
                        title=row["title"],
                        snippet=self._excerpt(
                            row.get("body_snippet") or row["title"], query
                        )
                        or row["title"],
                        rank=float(row["rank"]),
                        updated_at=self._parse_datetime(row.get("updated_at")),
                        due_at=self._parse_datetime(row.get("due_at")),
                        course_name=row.get("course_name"),
                        course_color=row.get("course_color"),
                    )
                )
            return results

    def _fallback(
        self, query: str, selected: set[str], limit: int
    ) -> list[SearchResult]:
        pattern = (
            "%"
            + query.lower()
            .replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_")
            + "%"
        )
        results: list[SearchResult] = []
        if "note" in selected:
            results.extend(
                self._run_like(LIKE_NOTES_SQL, pattern, query, limit, "note")
            )
        if "assignment" in selected:
            results.extend(
                self._run_like(
                    LIKE_ASSIGNMENTS_SQL, pattern, query, limit, "assignment"
                )
            )
        if "course" in selected:
            results.extend(
                self._run_like(LIKE_COURSES_SQL, pattern, query, limit, "course")
            )
        return results

    def search(
        self,
        query: str,
        types: Sequence[str] | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> SearchResponse:
        cleaned = query.strip()
        if len(cleaned) < 2:
            raise SearchValidationError("Search for at least two characters")
        if limit < 1 or limit > 200:
            raise SearchValidationError("limit must be between 1 and 200")
        if offset < 0 or offset > 5_000:
            raise SearchValidationError("offset must be between 0 and 5000")

        match = self._match(cleaned)
        selected = set(types or ["note", "assignment", "course"])
        if not match:
            return SearchResponse(results=[], offset=offset, limit=limit)

        # Each type is capped so the local workspace stays responsive. The
        # combined total is accurate up to 600 matches (B-065 tracks a cursor).
        per_type_limit = 200
        results: list[SearchResult] = []
        if "note" in selected:
            results.extend(self._run(NOTES_SQL, match, per_type_limit, "note"))
        if "assignment" in selected:
            results.extend(
                self._run(ASSIGNMENTS_SQL, match, per_type_limit, "assignment")
            )
        if "course" in selected:
            results.extend(self._run(COURSES_SQL, match, per_type_limit, "course"))

        fallback = False
        if not results:
            results = self._fallback(cleaned, selected, per_type_limit)
            fallback = bool(results)

        results.sort(key=lambda item: (item.rank, item.title.lower()))
        total = len(results)
        return SearchResponse(
            results=results[offset : offset + limit],
            total=total,
            offset=offset,
            limit=limit,
            fallback=fallback,
        )

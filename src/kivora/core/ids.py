from __future__ import annotations

from ulid import ULID


def new_id() -> str:
    """A sortable, non-sequential application identifier."""
    return str(ULID())

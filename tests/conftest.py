from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from kivora.api.app import create_app
from kivora.core.context import AppContext


@pytest.fixture()
def app_context(tmp_path) -> Iterator[AppContext]:
    ctx = AppContext.create(data_dir=tmp_path, debug=False)
    try:
        yield ctx
    finally:
        ctx.close()


@pytest.fixture()
def client(app_context: AppContext) -> Iterator[TestClient]:
    app = create_app(app_context)
    with TestClient(app) as test_client:
        yield test_client

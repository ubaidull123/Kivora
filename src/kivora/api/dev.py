from __future__ import annotations

from kivora.api.app import create_app
from kivora.core.context import AppContext

context = AppContext.create()
app = create_app(context)

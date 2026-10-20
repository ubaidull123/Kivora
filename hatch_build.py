"""Hatch build hook: include the built UI and migrations when available.

A fresh clone may not have `web/dist` yet (the web build is separate), so a
static force-include would make `uv sync` fail. The hook keeps `uv sync` and
editable installs working, while wheel builds include the assets when the UI
has been built.
"""

from __future__ import annotations

from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class CustomBuildHook(BuildHookInterface):
    PLUGIN_NAME = "custom"

    def initialize(self, version: str, build_data: dict) -> None:
        root = Path(self.root)
        force_include = build_data.setdefault("force_include", {})

        web = root / "web" / "dist"
        if web.is_dir():
            force_include[str(web)] = "kivora/web"

        migrations = root / "alembic"
        if migrations.is_dir():
            force_include[str(migrations)] = "kivora/alembic"

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select

from kivora.core.config import AppConfig, ConfigStore
from kivora.core.db import Database
from kivora.core.logging import configure_logging
from kivora.core.paths import AppPaths, resolve_root
from kivora.core.settings import UserSettings, load_settings
from kivora.models import Profile

logger = logging.getLogger(__name__)


@dataclass
class AppContext:
    paths: AppPaths
    config_store: ConfigStore
    settings: UserSettings
    db: Database

    @classmethod
    def create(
        cls,
        data_dir: str | Path | None = None,
        debug: bool = False,
    ) -> AppContext:
        paths = AppPaths(root=resolve_root(data_dir)).ensure()
        configure_logging(paths.log_file, debug=debug)
        config_store = ConfigStore(paths.config)
        config_store.load()
        settings = load_settings(paths.settings)
        db = Database(paths.database)
        db.migrate()
        context = cls(paths=paths, config_store=config_store, settings=settings, db=db)
        context.ensure_profile()
        logger.info("Kivora data root: %s", paths.root)
        return context

    @property
    def config(self) -> AppConfig:
        return self.config_store.config

    def ensure_profile(self) -> None:
        with self.db.session() as session:
            profile = session.scalar(select(Profile).limit(1))
            if profile is None:
                session.add(
                    Profile(
                        name=self.config.profile_name or "Student",
                        timezone=self.config.timezone,
                    )
                )
                session.commit()

    def close(self) -> None:
        self.db.close()

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select

from kivora.core.config import AppConfig, ConfigStore, ConfigValidationError
from kivora.core.db import Database
from kivora.core.logging import configure_logging
from kivora.core.paths import CONFIG_FILE, AppPaths, copy_missing_tree, resolve_root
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

    def switch_root(self, new_root: Path) -> bool:
        """Carry the live app over to another data folder.

        The running session must never keep writing to the folder the user
        just moved away from, so the database and config are reopened here
        rather than only on the next launch. Returns True when data was
        carried across.
        """
        target = AppPaths(root=new_root)
        if target.root.resolve() == self.paths.root.resolve():
            return False

        source = self.paths
        target.ensure()
        # Fold the write-ahead log into the database so the copy is complete.
        try:
            with self.db.engine.connect() as connection:
                connection.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)")
        except Exception:  # noqa: BLE001 - the copy still works without it
            logger.debug("WAL checkpoint before workspace move failed", exc_info=True)
        self.db.close()
        # Logs are held open by this process, and the database has been folded
        # and closed, so neither needs carrying across.
        copied = copy_missing_tree(
            source.root,
            target.root,
            skip={"logs", "kivora.db-wal", "kivora.db-shm"},
        )
        missing = [
            name
            for name in (CONFIG_FILE, "kivora.db")
            if (source.root / name).exists() and not (target.root / name).exists()
        ]
        if missing:
            # Never leave the user looking at an empty workspace: reopen where
            # the data still is and report the failure.
            self.db = Database(source.database)
            self.db.migrate()
            raise ConfigValidationError(
                [
                    {
                        "field": "workspace_dir",
                        "message": (
                            "Kivora could not copy your existing data to that "
                            "folder. Close other programs using it and try again."
                        ),
                    }
                ]
            )

        self.paths = target
        self.config_store = ConfigStore(target.config)
        self.config_store.load()
        self.settings = load_settings(target.settings)
        self.db = Database(target.database)
        self.db.migrate()
        self.ensure_profile()
        logger.info("Kivora data root moved from %s to %s", source.root, target.root)
        return copied

    def close(self) -> None:
        self.db.close()

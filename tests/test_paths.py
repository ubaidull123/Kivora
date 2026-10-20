from __future__ import annotations

from kivora.core.paths import AppPaths, resolve_root


def test_paths_ensure_creates_the_data_folder(tmp_path) -> None:
    paths = AppPaths(root=tmp_path / "Kivora").ensure()
    assert paths.root.is_dir()
    assert paths.artifacts.is_dir()
    assert paths.attachments.is_dir()
    assert paths.backups.is_dir()
    assert paths.logs.is_dir()
    assert paths.config.parent == paths.root
    assert paths.database.parent == paths.root


def test_is_inside_rejects_escape_paths(tmp_path) -> None:
    paths = AppPaths(root=tmp_path / "Kivora")
    assert paths.is_inside(paths.artifacts / "file.md")
    assert not paths.is_inside(tmp_path / "elsewhere" / "file.md")
    assert not paths.is_inside(paths.root / ".." / "outside.md")


def test_resolve_root_accepts_an_explicit_folder(tmp_path) -> None:
    resolved = resolve_root(tmp_path / "custom")
    assert resolved == (tmp_path / "custom").resolve()

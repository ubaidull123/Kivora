from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

import pytest

from kivora.core import paths
from kivora.services import auth as auth_service
from kivora.services import folders


def test_default_root_uses_no_person_as_author(monkeypatch, tmp_path) -> None:
    """Windows joins appauthor into the path; it must never be a person."""
    captured: dict = {}

    def fake_user_data_dir(name: str, **kwargs) -> str:
        captured["name"] = name
        captured.update(kwargs)
        return str(tmp_path / name)

    monkeypatch.setattr(paths, "user_data_dir", fake_user_data_dir)
    root = paths.default_root()

    assert root == tmp_path / "Kivora"
    assert captured["name"] == "Kivora"
    assert captured["appauthor"] is False


def test_migrate_legacy_root_moves_old_author_folder(monkeypatch, tmp_path) -> None:
    current = tmp_path / "Kivora"
    legacy = tmp_path / "Ubaidullah Saeed" / "Kivora"
    (legacy / "artifacts").mkdir(parents=True)
    (legacy / "config.json").write_text('{"profile_name": "A"}', encoding="utf-8")
    (legacy / "artifacts" / "readme.md").write_text("hi", encoding="utf-8")

    monkeypatch.setattr(paths, "default_root", lambda: current)
    monkeypatch.setattr(paths, "legacy_root", lambda: legacy)

    assert paths.migrate_legacy_root() == current
    assert (current / "config.json").is_file()
    assert (current / "artifacts" / "readme.md").is_file()
    # Running it again must not duplicate or lose anything.
    assert paths.migrate_legacy_root() == current


def test_migrate_legacy_root_keeps_the_old_folder_when_the_copy_fails(
    monkeypatch, tmp_path
) -> None:
    current = tmp_path / "Kivora"
    legacy = tmp_path / "Old Author" / "Kivora"
    legacy.mkdir(parents=True)
    (legacy / "config.json").write_text("{}", encoding="utf-8")

    monkeypatch.setattr(paths, "default_root", lambda: current)
    monkeypatch.setattr(paths, "legacy_root", lambda: legacy)
    # Simulate a locked copy (another instance or antivirus): nothing reaches
    # the new folder, so the app must stay on the data the user can see.
    monkeypatch.setattr(paths, "copy_missing_tree", lambda *_a, **_k: False)

    assert paths.migrate_legacy_root() == legacy


def test_copy_missing_tree_never_overwrites(tmp_path) -> None:
    source = tmp_path / "source"
    target = tmp_path / "target"
    (source / "nested").mkdir(parents=True)
    (target / "nested").mkdir(parents=True)
    (source / "config.json").write_text("new", encoding="utf-8")
    (source / "nested" / "a.txt").write_text("a", encoding="utf-8")
    (target / "config.json").write_text("keep", encoding="utf-8")

    assert paths.copy_missing_tree(source, target) is True
    assert (target / "config.json").read_text(encoding="utf-8") == "keep"
    assert (target / "nested" / "a.txt").read_text(encoding="utf-8") == "a"


def test_resolve_root_reads_pointer_with_bom(monkeypatch, tmp_path) -> None:
    base = tmp_path / "base"
    workspace = tmp_path / "workspace"
    base.mkdir()
    workspace.mkdir()
    # Inno Setup's SaveStringToFile can write a BOM.
    (base / paths.WORKSPACE_POINTER_FILE).write_bytes(
        b"\xef\xbb\xbf" + str(workspace).encode("utf-8")
    )
    monkeypatch.delenv(paths.DATA_DIR_ENV, raising=False)
    monkeypatch.setattr(paths, "default_root", lambda: base)
    monkeypatch.setattr(paths, "legacy_root", lambda: None)

    assert paths.resolve_root() == workspace.resolve()


def _install(client, workspace: Path, mode: str = "custom"):
    return client.post(
        "/api/setup/install",
        json={
            "install_mode": "auto",
            "workspace_mode": mode,
            "workspace_dir": str(workspace) if mode == "custom" else None,
        },
    )


def test_setup_install_rejects_a_folder_inside_the_workspace(client, tmp_path) -> None:
    resp = _install(client, tmp_path / "nested")
    assert resp.status_code == 422
    assert "not inside the current workspace" in resp.text


def test_setup_install_rejects_a_folder_with_other_files(client, tmp_path) -> None:
    other = tmp_path.parent / f"{tmp_path.name}-documents"
    other.mkdir()
    (other / "essay.docx").write_text("x", encoding="utf-8")
    resp = _install(client, other)
    assert resp.status_code == 422
    assert "already contains other files" in resp.text


def test_setup_install_auto_mode_keeps_the_current_workspace(client, tmp_path) -> None:
    before = client.get("/api/config").json()["data_dir"]
    resp = _install(client, tmp_path, mode="auto")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["workspace_dir"] == before
    assert body["data_migrated"] is False
    assert client.get("/api/config").json()["data_dir"] == before


def test_setup_install_accepts_an_existing_kivora_workspace(client, tmp_path) -> None:
    existing = tmp_path.parent / f"{tmp_path.name}-existing"
    existing.mkdir()
    (existing / "config.json").write_text(
        json.dumps({"profile_name": "Existing"}), encoding="utf-8"
    )
    resp = _install(client, existing)
    assert resp.status_code == 200, resp.text
    assert resp.json()["workspace_dir"] == str(existing.resolve())
    # The other workspace's own config wins; nothing is merged into it.
    assert client.get("/api/config").json()["profile_name"] == "Existing"


def test_pick_folder_endpoint_returns_supported_false(client, monkeypatch) -> None:
    def unavailable(_initial: str | None = None) -> str | None:
        raise folders.FolderPickerUnavailable("no dialog here")

    monkeypatch.setattr(folders, "pick_folder", unavailable)
    resp = client.post("/api/setup/pick-folder", json={"initial_dir": None})
    assert resp.status_code == 200
    body = resp.json()
    assert body["supported"] is False
    assert body["message"] == "no dialog here"


def test_pick_folder_endpoint_returns_the_path(client, monkeypatch) -> None:
    monkeypatch.setattr(folders, "pick_folder", lambda _initial=None: "/tmp/picked")
    resp = client.post("/api/setup/pick-folder", json={"initial_dir": "/tmp"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["path"] == "/tmp/picked"
    assert body["supported"] is True


@pytest.mark.parametrize("value", ["relative/folder", ""])
def test_setup_install_requires_a_full_path(client, value: str) -> None:
    resp = client.post(
        "/api/setup/install",
        json={
            "install_mode": "auto",
            "workspace_mode": "custom",
            "workspace_dir": value,
        },
    )
    assert resp.status_code == 422


def test_auth_url_keeps_both_return_paths(monkeypatch) -> None:
    monkeypatch.setenv(auth_service.AUTH_URL_ENV, "https://example.test/auth/")
    url = auth_service.build_auth_url("http://127.0.0.1:4317/setup?step=1")
    assert url.startswith("https://example.test/auth?callback=")
    assert "&redirect_url=" in url
    assert quote("http://127.0.0.1:4317/setup?step=1", safe="") in url


def test_auth_url_opens_the_sign_up_form(monkeypatch) -> None:
    """A first install needs to create an account, not sign in to one."""
    monkeypatch.setenv(auth_service.AUTH_URL_ENV, "https://example.test/auth")
    url = auth_service.build_auth_url("http://127.0.0.1:4317/setup?step=1")
    assert "mode=signup" in url


def test_auth_url_keeps_the_callback_in_the_redirect_url(monkeypatch) -> None:
    """Clerk rewrites the URL; redirect_url must still find the app again."""
    monkeypatch.setenv(auth_service.AUTH_URL_ENV, "https://example.test/auth")
    url = auth_service.build_auth_url("http://127.0.0.1:4317/setup?step=1")
    redirect = parse_qs(urlparse(url).query)["redirect_url"][0]
    # The page it returns to carries the same callback and mode.
    assert parse_qs(urlparse(redirect).query)["callback"] == [
        "http://127.0.0.1:4317/setup?step=1"
    ]
    assert parse_qs(urlparse(redirect).query)["mode"] == ["signup"]


def test_sign_in_navigates_the_tab_outside_desktop_mode(client, monkeypatch) -> None:
    monkeypatch.setenv(auth_service.AUTH_URL_ENV, "https://example.test/auth")
    resp = client.post("/api/setup/sign-in")
    assert resp.status_code == 200
    body = resp.json()
    assert body["mode"] == "in_app"
    assert quote("http://testserver/setup?step=1", safe="") in body["url"]


def test_sign_in_opens_the_system_browser_in_desktop_mode(client, monkeypatch) -> None:
    opened: list[str] = []
    monkeypatch.setattr(
        auth_service, "open_in_browser", lambda url: opened.append(url) or True
    )
    client.app.state.desktop = True
    body = client.post("/api/setup/sign-in").json()
    assert body["mode"] == "external"
    assert body["browser_opened"] is True
    assert opened == [body["url"]]
    # The browser is marked so the callback shows "return to Kivora".
    assert quote("http://testserver/setup?step=1&desktop=1", safe="") in body["url"]


def test_desktop_sign_in_never_navigates_the_window_without_a_browser(
    client, monkeypatch
) -> None:
    monkeypatch.setattr(auth_service, "open_in_browser", lambda _url: False)
    client.app.state.desktop = True
    body = client.post("/api/setup/sign-in").json()
    # Still external: the wizard shows the link instead of leaving the app.
    assert body["mode"] == "external"
    assert body["browser_opened"] is False

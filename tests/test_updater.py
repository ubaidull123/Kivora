from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from kivora.services import updater

RELEASE = {
    "tag_name": "v9.9.9",
    "html_url": "https://github.com/ubaidull123/Kivora/releases/tag/v9.9.9",
    "assets": [
        {
            "name": "Kivora-Setup-9.9.9.exe",
            "browser_download_url": (
                "https://github.com/ubaidull123/Kivora/releases/download/"
                "v9.9.9/Kivora-Setup-9.9.9.exe"
            ),
        },
        {
            "name": "SHA256SUMS.txt",
            "browser_download_url": (
                "https://github.com/ubaidull123/Kivora/releases/download/"
                "v9.9.9/SHA256SUMS.txt"
            ),
        },
        {
            "name": "kivora-9.9.9-py3-none-any.whl",
            "browser_download_url": (
                "https://github.com/ubaidull123/Kivora/releases/download/"
                "v9.9.9/kivora-9.9.9-py3-none-any.whl"
            ),
        },
    ],
}


LANDING_RELEASE = {
    "tag_name": "v9.9.9",
    "name": "v9.9.9",
    "published_at": "2026-10-28T18:53:49Z",
    "assets": [
        {"name": "kivora-9.9.9-py3-none-any.whl", "size": 1, "download_url": "/download/windows"},
        {"name": "Kivora-Setup-9.9.9.exe", "size": 1, "download_url": "/download/windows"},
        {"name": "SHA256SUMS.txt", "size": 1, "download_url": "/download/windows"},
    ],
}


def test_selects_the_windows_installer_and_its_checksum() -> None:
    release = updater.select_assets(RELEASE)
    assert release.version == "9.9.9"
    assert release.installer.name == "Kivora-Setup-9.9.9.exe"
    assert release.checksums is not None
    assert release.checksums.name == "SHA256SUMS.txt"


def test_private_repo_uses_the_landing_proxy() -> None:
    """The repo is private, so downloads must go through the public proxy."""
    release = updater.select_assets(LANDING_RELEASE)
    assert release.installer.url == (
        "https://kivora.ubaidullahsaeed.me/api/download?asset=Kivora-Setup-9.9.9.exe"
    )
    assert release.checksums is not None
    assert release.checksums.url == (
        "https://kivora.ubaidullahsaeed.me/api/download?asset=SHA256SUMS.txt"
    )


def test_github_shaped_release_uses_direct_urls() -> None:
    release = updater.select_assets(RELEASE)
    assert release.installer.url.startswith("https://github.com/")


def test_rejects_downloads_outside_github() -> None:
    payload = {
        "tag_name": "v9.9.9",
        "assets": [
            {
                "name": "Kivora-Setup-9.9.9.exe",
                "browser_download_url": "https://evil.example/Kivora-Setup-9.9.9.exe",
            }
        ],
    }
    with pytest.raises(updater.UpdateError):
        updater.select_assets(payload)


def test_requires_an_installer_asset() -> None:
    with pytest.raises(updater.UpdateError):
        updater.select_assets({"tag_name": "v1.0.0", "assets": []})


def test_checksum_must_match(tmp_path: Path) -> None:
    installer = tmp_path / "Kivora-Setup-9.9.9.exe"
    installer.write_bytes(b"fake installer")
    digest = hashlib.sha256(installer.read_bytes()).hexdigest()

    updater.verify_checksum(installer, f"{digest}  {installer.name}\n")
    with pytest.raises(updater.UpdateError):
        updater.verify_checksum(installer, f"{'0' * 64}  {installer.name}\n")
    with pytest.raises(updater.UpdateError):
        updater.verify_checksum(installer, None)
    with pytest.raises(updater.UpdateError):
        updater.verify_checksum(installer, f"{digest}  other-file.exe\n")


def test_helper_waits_for_the_app_then_relaunches(tmp_path: Path) -> None:
    script = updater.helper_script(
        app_pid=4242,
        installer=tmp_path / "Kivora-Setup-9.9.9.exe",
        install_dir=Path(r"C:\Users\bob\AppData\Local\Programs\Kivora"),
    )
    assert "$appPid = 4242" in script
    assert "while (Get-Process -Id $appPid" in script
    assert "/VERYSILENT" in script
    assert "/DIR=" in script
    assert "Start-Process -FilePath $exe" in script
    assert r'"C:\Users\bob\AppData\Local\Programs\Kivora\Kivora.exe"' not in script


def test_helper_escapes_powershell_quotes(tmp_path: Path) -> None:
    script = updater.helper_script(
        app_pid=1, installer=tmp_path / "Bob's setup.exe", install_dir=tmp_path
    )
    assert "Bob''s setup.exe" in script


def test_self_update_is_windows_packaged_only() -> None:
    assert updater.self_update_supported("win32", True) is True
    assert updater.self_update_supported("win32", False) is False
    assert updater.self_update_supported("darwin", True) is False
    assert updater.self_update_supported("linux", True) is False


def test_version_comparison_handles_multi_digit_parts() -> None:
    assert updater.version_tuple("v0.1.10") > updater.version_tuple("0.1.9")
    assert updater.version_tuple("0.1.4") == updater.version_tuple("v0.1.4")


def test_install_refuses_other_platforms() -> None:
    with pytest.raises(updater.UpdateUnsupported):
        updater.install_update(
            current_version="0.1.4", platform="darwin", frozen=True, exit_after=False
        )


def test_install_downloads_verifies_and_hands_off(tmp_path: Path, monkeypatch) -> None:
    payload = b"fake installer"
    digest = hashlib.sha256(payload).hexdigest()
    launched: list[Path] = []

    def fake_download(asset, destination: Path) -> Path:  # noqa: ANN001
        destination.parent.mkdir(parents=True, exist_ok=True)
        if asset.name == "SHA256SUMS.txt":
            destination.write_text(
                f"{digest}  Kivora-Setup-9.9.9.exe\n", encoding="utf-8"
            )
        else:
            destination.write_bytes(payload)
        return destination

    monkeypatch.setattr(updater, "fetch_release", lambda _override=None: RELEASE)
    monkeypatch.setattr(updater, "download_asset", fake_download)
    monkeypatch.setattr(updater, "launch_helper", launched.append)
    monkeypatch.setattr(updater.tempfile, "mkdtemp", lambda prefix=None: str(tmp_path))

    release = updater.install_update(
        current_version="0.1.4", platform="win32", frozen=True, exit_after=False
    )

    assert release.version == "9.9.9"
    assert launched, "the updater helper was not started"
    script = launched[0].read_text(encoding="utf-8-sig")
    assert "/VERYSILENT" in script
    assert "Kivora-Setup-9.9.9.exe" in script


def test_install_refuses_a_corrupted_download(tmp_path: Path, monkeypatch) -> None:
    def fake_download(asset, destination: Path) -> Path:  # noqa: ANN001
        destination.parent.mkdir(parents=True, exist_ok=True)
        if asset.name == "SHA256SUMS.txt":
            destination.write_text(
                f"{'0' * 64}  Kivora-Setup-9.9.9.exe\n", encoding="utf-8"
            )
        else:
            destination.write_bytes(b"tampered")
        return destination

    monkeypatch.setattr(updater, "fetch_release", lambda _override=None: RELEASE)
    monkeypatch.setattr(updater, "download_asset", fake_download)
    monkeypatch.setattr(updater, "launch_helper", lambda _script: None)
    monkeypatch.setattr(updater.tempfile, "mkdtemp", lambda prefix=None: str(tmp_path))

    with pytest.raises(updater.UpdateError):
        updater.install_update(
            current_version="0.1.4", platform="win32", frozen=True, exit_after=False
        )


def test_install_refuses_when_already_current(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(updater, "fetch_release", lambda _override=None: RELEASE)
    with pytest.raises(updater.UpdateError):
        updater.install_update(
            current_version="9.9.9", platform="win32", frozen=True, exit_after=False
        )


def test_install_endpoint_reports_unsupported(client) -> None:
    response = client.post("/api/updates/install")
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "update_unsupported"


def test_update_check_reports_self_update_support(client, monkeypatch) -> None:
    # Keep the check offline; only the capability flag matters here.
    monkeypatch.setenv(updater.RELEASE_URL_ENV, "")
    body = client.post("/api/updates/check").json()
    # A source checkout is never allowed to replace itself.
    assert body["self_update_supported"] is False

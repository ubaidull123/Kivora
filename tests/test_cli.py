from __future__ import annotations

import io

import pytest

from kivora.__main__ import build_parser, choose_mode, completion_script, main


def test_explicit_modes_do_not_prompt() -> None:
    parser = build_parser()
    assert choose_mode(parser.parse_args(["--headless"])) == "headless"
    assert choose_mode(parser.parse_args(["--web"])) == "web"
    assert choose_mode(parser.parse_args(["--desktop"])) == "desktop"


def test_non_interactive_defaults_to_desktop(monkeypatch) -> None:
    monkeypatch.setattr("kivora.__main__.sys.stdin", io.StringIO())
    assert choose_mode(build_parser().parse_args([])) == "desktop"


def test_windows_windowed_gui_defaults_to_desktop(monkeypatch) -> None:
    # Simulates PyInstaller with console=False where standard streams are None
    monkeypatch.setattr("kivora.__main__.sys.stdin", None)
    monkeypatch.setattr("kivora.__main__.sys.stdout", None)
    monkeypatch.setattr("kivora.__main__.sys.stderr", None)
    assert choose_mode(build_parser().parse_args([])) == "desktop"


def test_cli_banner_safe_when_stdout_none(monkeypatch) -> None:
    from kivora.__main__ import _print_cli_banner

    monkeypatch.setattr("kivora.__main__.sys.stdout", None)
    # Should not raise AttributeError
    _print_cli_banner("http://127.0.0.1:4317", "http://127.0.0.1:4317", "desktop")


def test_ensure_standard_streams_replaces_none(monkeypatch) -> None:
    import sys

    from kivora.__main__ import _ensure_standard_streams

    monkeypatch.setattr(sys, "stdin", None)
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    _ensure_standard_streams()
    assert sys.stdin is not None
    assert sys.stdout is not None
    assert sys.stderr is not None


def test_prompt_can_choose_browser(monkeypatch) -> None:
    class InteractiveStdin:
        def isatty(self) -> bool:
            return True

    monkeypatch.setattr("kivora.__main__.sys.stdin", InteractiveStdin())
    monkeypatch.setattr("builtins.input", lambda _prompt: "2")
    assert choose_mode(build_parser().parse_args([])) == "web"


def test_prompt_defaults_to_desktop(monkeypatch) -> None:
    class InteractiveStdin:
        def isatty(self) -> bool:
            return True

    monkeypatch.setattr("kivora.__main__.sys.stdin", InteractiveStdin())
    monkeypatch.setattr("builtins.input", lambda _prompt: "")
    assert choose_mode(build_parser().parse_args([])) == "desktop"


def test_modes_are_mutually_exclusive() -> None:
    parser = build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["--web", "--desktop"])


@pytest.mark.parametrize("shell", ["bash", "zsh", "fish", "powershell"])
def test_completion_scripts_cover_the_cli(shell: str) -> None:
    script = completion_script(shell)
    assert "kivora" in script
    assert "completions" in script
    assert "data-dir" in script


def test_completions_print_without_starting_the_app(capsys) -> None:
    assert main(["--completions", "bash"]) == 0
    output = capsys.readouterr().out
    assert "complete -F _kivora kivora" in output
    assert "Kivora data root" not in output


def test_setup_command_and_flag_default_to_desktop_without_prompt() -> None:
    parser = build_parser()
    assert choose_mode(parser.parse_args(["setup"])) == "desktop"
    assert choose_mode(parser.parse_args(["install"])) == "desktop"
    assert choose_mode(parser.parse_args(["--setup"])) == "desktop"


def test_setup_install_endpoint_and_icons(client, tmp_path, monkeypatch) -> None:
    from pathlib import Path

    install_dir = tmp_path / "custom-app"
    workspace_dir = tmp_path.parent / f"{tmp_path.name}-workspace"
    resp = client.post(
        "/api/setup/install",
        json={
            "install_mode": "custom",
            "install_dir": str(install_dir),
            "workspace_mode": "custom",
            "workspace_dir": str(workspace_dir),
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["install_dir"] == str(install_dir.resolve())
    assert body["workspace_dir"] == str(workspace_dir.resolve())
    assert body["path_configured"] is True
    assert body["restart_required"] is False
    assert body["data_migrated"] is True
    assert install_dir.is_dir()
    assert workspace_dir.is_dir()
    # The running session must already be on the new folder, and the data
    # (config, database) must have come along.
    assert (workspace_dir / "config.json").is_file()
    assert (workspace_dir / "kivora.db").is_file()
    assert client.get("/api/config").json()["data_dir"] == str(
        workspace_dir.resolve()
    )

    cfg = client.put(
        "/api/config",
        json={
            "profile_name": "Ubaidullah",
            "timezone": "Asia/Karachi",
            "onboarding_completed": True,
        },
    )
    assert cfg.status_code == 200, cfg.text
    cfg_json = cfg.json()
    assert cfg_json["profile_name"] == "Ubaidullah"
    assert cfg_json["onboarding_completed"] is True
    assert cfg_json["install_dir"] == str(install_dir.resolve())
    # The profile landed in the workspace the user chose, not the old one.
    assert (workspace_dir / "config.json").read_text(encoding="utf-8").count(
        "Ubaidullah"
    ) >= 1

    root = Path(__file__).resolve().parents[1]
    assert (root / "src" / "kivora" / "assets" / "icon.ico").is_file()
    assert (root / "src" / "kivora" / "assets" / "icon.png").is_file()
    assert (root / "src" / "kivora" / "assets" / "icon.svg").is_file()
    assert (root / "web" / "public" / "favicon.svg").is_file()
    assert (root / "web" / "public" / "favicon.ico").is_file()

    issue_resp = client.post(
        "/api/support/report",
        json={
            "kind": "suggestion",
            "title": "Add flashcard shortcuts",
            "description": "Allow pressing spacebar to flip cards quickly.",
            "page": "/help",
            "error_type": "Suggestion",
        },
    )
    assert issue_resp.status_code == 201, issue_resp.text
    issue_body = issue_resp.json()
    assert issue_body["report_id"] == 1
    assert issue_body["kind"] == "suggestion"

    monkeypatch.setenv("KIVORA_UPDATE_URL", "")
    update_resp = client.post("/api/updates/check")
    assert update_resp.status_code == 200, update_resp.text
    update_body = update_resp.json()
    assert update_body["current_version"]
    assert update_body["update_available"] is False

"""Windows-specific behaviour that must hold on a user's machine.

Most of these run on every platform because the Windows path rules are built
with ``ntpath``; the few that need real Windows path semantics are marked so
the Windows CI job executes them.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from kivora.core import paths
from kivora.services import folders, settings

REPO = Path(__file__).resolve().parents[1]
ISS = REPO / "installer" / "kivora.iss"


def test_windows_data_dir_uses_local_appdata() -> None:
    assert (
        paths.windows_data_dir(
            {"LOCALAPPDATA": r"C:\Users\bob\AppData\Local"}, r"C:\Users\bob"
        )
        == r"C:\Users\bob\AppData\Local\Kivora"
    )


def test_windows_data_dir_falls_back_to_the_profile() -> None:
    assert (
        paths.windows_data_dir({}, r"C:\Users\bob")
        == r"C:\Users\bob\AppData\Local\Kivora"
    )


def test_windows_paths_never_contain_a_person_name() -> None:
    environ = {"LOCALAPPDATA": r"C:\Users\bob\AppData\Local"}
    for value in (
        paths.windows_data_dir(environ, r"C:\Users\bob"),
        paths.windows_install_dir(environ, r"C:\Users\bob"),
    ):
        assert "Ubaidullah" not in value
        assert value.endswith("Kivora")


def test_platformdirs_drops_the_author_folder_on_windows() -> None:
    """The whole fix rests on `appauthor=False`; prove the composition."""
    import ntpath

    from platformdirs.windows import Windows

    base = r"C:\Users\bob\AppData\Local"
    current = Windows(appname="Kivora", appauthor=False, roaming=False)
    # os.path.join is POSIX on this machine; normalise to Windows separators.
    assert ntpath.normpath(current._append_parts(base)) == (
        r"C:\Users\bob\AppData\Local\Kivora"
    )
    legacy = Windows(appname="Kivora", appauthor="Ubaidullah Saeed", roaming=False)
    assert ntpath.normpath(legacy._append_parts(base)) == (
        r"C:\Users\bob\AppData\Local\Ubaidullah Saeed\Kivora"
    )


def test_windows_install_dir_is_under_programs() -> None:
    assert (
        paths.windows_install_dir(
            {"LOCALAPPDATA": r"C:\Users\bob\AppData\Local"}, r"C:\Users\bob"
        )
        == r"C:\Users\bob\AppData\Local\Programs\Kivora"
    )


def test_installer_uses_the_same_workspace_as_the_app() -> None:
    text = ISS.read_text(encoding="utf-8")
    # The installer's default must equal default_root() on Windows, or the
    # pointer file lands somewhere the app never reads.
    assert "{localappdata}\\Kivora" in text
    assert "Ubaidullah" not in text
    expected = paths.windows_data_dir({"LOCALAPPDATA": "{localappdata}"}, r"C:\Users\bob")
    assert expected == "{localappdata}\\Kivora"


def test_installer_preserves_existing_workspace_without_submitting_an_empty_path() -> None:
    text = ISS.read_text(encoding="utf-8")
    assert "KeepWorkspace := FileExists(PointerFile);" in text
    assert "WorkspaceDirPage.Values[0] := DefaultWorkspaceDir;" in text
    assert "Result := KeepWorkspace and (PageID = WorkspaceDirPage.ID);" in text
    assert text.index("if KeepWorkspace then", text.index("procedure CurStepChanged")) < text.index(
        "SaveStringToFile(PointerFile"
    )


def test_installer_cleans_up_the_user_path_on_uninstall() -> None:
    text = ISS.read_text(encoding="utf-8")
    assert "CurUninstallStepChanged" in text
    assert "RemoveFromUserPath" in text


def test_windows_launcher_targets_the_exe_in_a_packaged_build(monkeypatch) -> None:
    monkeypatch.setattr(settings, "is_frozen", lambda: True)
    name, body = settings._launcher_for(
        "win32", r"C:\Users\bob\AppData\Local\Programs\Kivora\Kivora.exe", Path(r"D:\Kivora")
    )
    assert name == "kivora.cmd"
    assert body.startswith("@echo off\r\n")
    # A frozen build has no `-m kivora`; passing it makes argparse exit 2.
    assert "-m kivora" not in body
    assert r'"C:\Users\bob\AppData\Local\Programs\Kivora\Kivora.exe"' in body
    assert r'--data-dir "D:\Kivora"' in body
    assert body.endswith("%*\r\n")


def test_windows_launcher_targets_the_module_from_source(monkeypatch) -> None:
    monkeypatch.setattr(settings, "is_frozen", lambda: False)
    name, body = settings._launcher_for("win32", r"C:\Python312\python.exe", Path(r"D:\Kivora"))
    assert name == "kivora.cmd"
    assert "-m kivora" in body


def test_powershell_picker_escapes_apostrophes() -> None:
    script = folders._windows_picker_script(r"C:\Bob's Files\Kivora")
    assert "Bob''s Files" in script
    assert "Bob's Files" not in script


def test_powershell_picker_omits_a_missing_initial_folder() -> None:
    script = folders._windows_picker_script("")
    assert "Test-Path" not in script
    assert folders.PICKER_TITLE in script
    assert "$dialog.ShowDialog()" in script


def test_picker_command_uses_windows_dialog_flags() -> None:
    calls: list[list[str]] = []

    def fake_run(command, **_kwargs):  # noqa: ANN001
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, stdout="D:\\Kivora\r\n", stderr="")

    original = folders._run
    try:
        folders._run = fake_run  # type: ignore[assignment]
        assert folders._pick_windows(r"D:\Kivora") == r"D:\Kivora"
    finally:
        folders._run = original  # type: ignore[assignment]

    assert calls[0][-2] == "-Command"
    assert "-STA" in calls[0]
    assert r"D:\Kivora" in calls[0][-1]


def test_picker_timeout_is_reported_as_unavailable(monkeypatch) -> None:
    def boom(*_args, **_kwargs):  # noqa: ANN001
        raise subprocess.TimeoutExpired(cmd="powershell", timeout=1)

    monkeypatch.setattr(folders.subprocess, "run", boom)
    with pytest.raises(folders.FolderPickerUnavailable):
        folders._run_on("win32", ["powershell"], 1)


def test_picker_is_not_supported_when_the_helper_is_missing(monkeypatch) -> None:
    monkeypatch.setattr(folders.shutil, "which", lambda _name: None)
    with pytest.raises(folders.FolderPickerUnavailable):
        folders._pick_linux("")


@pytest.mark.skipif(sys.platform != "win32", reason="needs Windows path semantics")
def test_default_root_on_windows_has_no_author_folder() -> None:
    root = paths.default_root()
    assert root.name == "Kivora"
    assert "Ubaidullah" not in str(root)
    # %LOCALAPPDATA%\<AppName>, not %LOCALAPPDATA%\<Author>\<AppName>
    assert root.parent.name.lower() == "local"


@pytest.mark.skipif(sys.platform != "win32", reason="needs Windows path semantics")
def test_pointer_with_a_windows_path_and_bom(tmp_path: Path) -> None:
    pointer = tmp_path / "workspace_path.txt"
    target = tmp_path / "My Workspace"
    pointer.write_bytes(b"\xef\xbb\xbf" + str(target).encode("utf-8"))
    assert paths._read_pointer(pointer) == str(target)


@pytest.mark.skipif(sys.platform != "win32", reason="needs Windows path semantics")
def test_relative_pointer_is_ignored(tmp_path: Path) -> None:
    pointer = tmp_path / "workspace_path.txt"
    pointer.write_text("relative\\folder", encoding="utf-8")
    assert paths._read_pointer(pointer) == ""

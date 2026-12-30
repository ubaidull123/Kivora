import json
import subprocess
import tomllib
from pathlib import Path

from kivora import __version__

ROOT = Path(__file__).resolve().parents[1]


def test_release_versions_match():
    assert tomllib.loads((ROOT / "pyproject.toml").read_text("utf8"))["project"]["version"] == __version__
    for filename in ("package.json", "web/package.json"):
        assert json.loads((ROOT / filename).read_text("utf8"))["version"] == __version__
    assert f'#define MyAppVersion "{__version__}"' in (ROOT / "installer/kivora.iss").read_text("utf8")


def test_installer_override_does_not_require_release_service(tmp_path, monkeypatch):
    script = ROOT / "scripts/install.sh"
    assert script.read_bytes() == (ROOT / "landing/public/install.sh").read_bytes()
    for tool, command in (("curl", "exit 1"), ("uv", 'echo "$@"')):
        path = tmp_path / tool
        path.write_text("#!/bin/sh\n" + command + "\n")
        path.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    monkeypatch.setenv("KIVORA_WHEEL_URL", "/path with spaces/kivora-2.0.2-py3-none-any.whl")
    output = subprocess.check_output(["bash", script], text=True)
    assert "--python 3.12 /path with spaces/" in output

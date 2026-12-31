"""Run only on a disposable Windows CI runner with no existing Kivora workspace."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import tomllib
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

BASELINE = "https://github.com/ubaidull123/Kivora/releases/download/v2.0.1/Kivora-Setup-2.0.1.exe"
SHA256 = "1a393f1a697d15115c09b82a7125eecdbb64cc49ad6dd3f27bd9303e074cf64c"
SILENT = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-"]
TASKS = ["Read survey notes", "Compare readings"]


def api(port, path, body=None, method=None):
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/{path}",
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json"},
        method=method,
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.load(response)


@contextmanager
def running(exe, port, version):
    # No --data-dir on either launch. The application must discover its own pointer.
    proc = subprocess.Popen([exe, "--headless", "--port", str(port)], cwd=exe.parent)
    try:
        for _ in range(90):
            if proc.poll() is not None:
                raise RuntimeError(f"Installed Kivora exited with {proc.returncode}")
            try:
                health = api(port, "health")
            except OSError:
                time.sleep(1)
                continue
            if health["status"] == "ok" and health["version"] == version:
                break
            raise RuntimeError(f"Unexpected installed app: {health}")
        else:
            raise TimeoutError(f"Kivora {version} did not start")
        yield
    finally:
        proc.terminate()
        proc.wait(timeout=30)
        print(f"Stopped Kivora {version} (PID {proc.pid}, exit {proc.returncode})", flush=True)


def setup(installer, install, stage):
    log = Path(os.environ["RUNNER_TEMP"]) / f"kivora-{stage}.log"
    print(f"Running {installer.name}, log at {log}", flush=True)
    try:
        subprocess.run(
            [installer.resolve(), *SILENT, f"/DIR={install}", f"/LOG={log}"],
            check=True,
            timeout=300,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        if log.exists():
            print("\n".join(log.read_text("utf-8-sig", errors="replace").splitlines()[-80:]))
        else:
            print("Setup exited before creating a log")
        raise


def seed(port, workspace):
    api(
        port,
        "setup/install",
        {"install_mode": "auto", "workspace_mode": "custom", "workspace_dir": str(workspace)},
    )
    assert Path(api(port, "config")["data_dir"]).samefile(workspace)
    course = api(port, "courses", {"name": "Field Ecology", "code": "ECO 201"})
    assignment = api(
        port,
        "assignments",
        {
            "course_id": course["id"],
            "title": "River survey",
            "due_at": "2032-06-12T12:00:00Z",
            "checklist": TASKS,
        },
    )
    ids = [item["id"] for item in assignment["checklist"]]
    api(port, f"assignments/{assignment['id']}/checklist/{ids[0]}", {"done": True}, "PATCH")
    return course["id"], assignment["id"], ids


def verify(port, workspace, course_id, assignment_id, ids):
    assert Path(api(port, "config")["data_dir"]).samefile(workspace)
    course = api(port, f"courses/{course_id}")
    assert course["id"] == course_id and course["name"] == "Field Ecology"
    saved = api(port, f"assignments/{assignment_id}")
    assert saved["course_id"] == course_id and saved["title"] == "River survey"
    assert [(i["id"], i["text"], i["done"]) for i in saved["checklist"]] == [
        (ids[0], TASKS[0], True),
        (ids[1], TASKS[1], False),
    ]


def main():
    sys.stdout.reconfigure(errors="backslashreplace")
    if sys.platform != "win32" or os.getenv("GITHUB_ACTIONS") != "true" or not __debug__:
        raise RuntimeError("Requires a disposable Windows Actions runner with assertions enabled")
    pointer = Path(os.environ["LOCALAPPDATA"]) / "Kivora" / "workspace_path.txt"
    if pointer.exists() or os.getenv("KIVORA_DATA_DIR"):
        raise RuntimeError("Expected a clean runner without workspace overrides")
    version = tomllib.loads(Path("pyproject.toml").read_text("utf-8"))["project"]["version"]
    candidate = Path("dist/installer") / f"Kivora-Setup-{version}.exe"
    with TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as temp:
        root = Path(temp)
        old = root / "Kivora-Setup-2.0.1.exe"
        with urllib.request.urlopen(BASELINE, timeout=120) as source, old.open("wb") as output:
            shutil.copyfileobj(source, output)
        with old.open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() != SHA256:
                raise RuntimeError("Unexpected 2.0.1 installer digest")
        install = root / "Kivora Installed"
        workspace = root / "Existing workspace"
        exe = install / "Kivora.exe"
        setup(old, install, "baseline")
        try:
            with running(exe, 4323, "2.0.1"):
                saved = seed(4323, workspace)
                verify(4323, workspace, *saved)
            assert Path(pointer.read_text("utf-8-sig").strip()).samefile(workspace)
            original = pointer.read_bytes()
            setup(candidate, install, "upgrade")
            assert pointer.read_bytes() == original, "Upgrade changed workspace selection"
            with running(exe, 4324, version):
                verify(4324, workspace, *saved)
            print(f"2.0.1 to {version} preserved the workspace, course and checklist")
        finally:
            subprocess.run([install / "unins000.exe", *SILENT], check=True, timeout=120)


if __name__ == "__main__":
    main()

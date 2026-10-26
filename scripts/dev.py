#!/usr/bin/env python3
"""One command for development: API + Vite + pywebview/browser.

Usage:
    pnpm dev
    pnpm dev:web
    pnpm dev:headless
"""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kivora.desktop import wait_for_url  # noqa: E402

API_PORT = int(os.environ.get("KIVORA_API_PORT", "4317"))
WEB_PORT = int(os.environ.get("KIVORA_WEB_PORT", "5173"))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Start Kivora in development mode.")
    parser.add_argument("--web", action="store_true", help="Open the browser instead of the window.")
    parser.add_argument("--headless", action="store_true", help="Start the services only.")
    parser.add_argument("--data-dir", help="Custom data folder (default: .kivora-data).")
    parser.add_argument("--port", type=int, default=API_PORT, help="API port.")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging.")
    return parser


def spawn(command: list[str], env: dict[str, str]) -> subprocess.Popen:
    creationflags = 0
    if sys.platform == "win32":
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
    return subprocess.Popen(
        command,
        cwd=str(ROOT),
        env=env,
        start_new_session=sys.platform != "win32",
        creationflags=creationflags,
    )


def stop(process: subprocess.Popen | None) -> None:
    if process is None or process.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(process.pid)],
            capture_output=True,
            check=False,
        )
        return
    try:
        os.killpg(os.getpgid(process.pid), signal.SIGTERM)
    except Exception:  # noqa: BLE001
        process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()


def main() -> int:
    args = build_parser().parse_args()
    data_dir = (
        Path(args.data_dir).expanduser().resolve()
        if args.data_dir
        else ROOT / ".kivora-data"
    )
    data_dir.mkdir(parents=True, exist_ok=True)

    pnpm = shutil.which("pnpm")
    if not pnpm:
        print("pnpm is required. Install it from https://pnpm.io/installation", file=sys.stderr)
        return 1

    env = os.environ.copy()
    env["KIVORA_DATA_DIR"] = str(data_dir)
    env["KIVORA_ENV"] = "dev"
    env["KIVORA_API_PORT"] = str(args.port)
    env["KIVORA_WEB_PORT"] = str(WEB_PORT)
    if args.debug:
        env["KIVORA_DEBUG"] = "1"

    backend: subprocess.Popen | None = None
    vite: subprocess.Popen | None = None

    try:
        print(f"Kivora dev data: {data_dir}")
        backend = spawn(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "kivora.api.dev:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(args.port),
                "--reload",
                "--reload-dir",
                str(ROOT / "src" / "kivora"),
            ],
            env,
        )
        vite = spawn([pnpm, "--dir", "web", "dev"], env)

        health_url = f"http://127.0.0.1:{args.port}/api/health"
        web_url = f"http://127.0.0.1:{WEB_PORT}"

        if backend.poll() is not None:
            print("The API process exited during startup. Check the output above.", file=sys.stderr)
            return 1
        if not wait_for_url(health_url, timeout=60):
            print("The API did not become ready in 60 seconds.", file=sys.stderr)
            return 1
        if vite.poll() is not None:
            print("Vite exited during startup. Is port 5173 already in use?", file=sys.stderr)
            return 1
        if not wait_for_url(web_url, timeout=60):
            print("The web UI did not become ready in 60 seconds.", file=sys.stderr)
            return 1

        print("")
        print("Kivora is ready.")
        print("  Desktop window: opening")
        print(f"  Browser:        {web_url}")
        print(f"  API:            {health_url}")
        print(f"  Data:           {data_dir}")
        print("")
        print("Press Ctrl+C to stop.")

        if args.headless:
            while backend.poll() is None and vite.poll() is None:
                time.sleep(0.5)
            return 0

        if args.web:
            import webbrowser

            webbrowser.open(web_url)
            while backend.poll() is None and vite.poll() is None:
                time.sleep(0.5)
            return 0

        from kivora.desktop import run_window

        run_window(web_url, debug=args.debug)
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        stop(vite)
        stop(backend)


if __name__ == "__main__":
    raise SystemExit(main())

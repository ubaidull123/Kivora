from __future__ import annotations

import argparse
import logging
import socket
import sys
import threading
import webbrowser

import uvicorn

from kivora import __version__
from kivora.api.app import create_app
from kivora.core.context import AppContext
from kivora.desktop import run_window, wait_for_url

logger = logging.getLogger("kivora")


def find_free_port(preferred: int) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as candidate:
        try:
            candidate.bind(("127.0.0.1", preferred))
            return preferred
        except OSError:
            pass
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as candidate:
        candidate.bind(("127.0.0.1", 0))
        return int(candidate.getsockname()[1])


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kivora",
        description="Kivora — a local-first student workspace.",
    )
    parser.add_argument("--data-dir", help="Use a custom data folder (portable mode).")
    parser.add_argument("--port", type=int, default=4317, help="Local API port.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (local only by default).")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--web",
        action="store_true",
        help="Open the browser instead of asking.",
    )
    mode.add_argument(
        "--desktop",
        action="store_true",
        help="Open the desktop window instead of asking.",
    )
    mode.add_argument(
        "--headless",
        action="store_true",
        help="Run the API only; no window and no browser.",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not open a browser in --web mode.",
    )
    parser.add_argument("--debug", action="store_true", help="Enable debug logging.")
    parser.add_argument(
        "--version",
        action="version",
        version=f"Kivora {__version__}",
    )
    return parser


def _open_browser_when_ready(url: str, health_url: str) -> None:
    if wait_for_url(health_url, timeout=30):
        webbrowser.open(url)
    else:
        logger.warning("API did not become ready; not opening the browser")


def choose_mode(args: argparse.Namespace) -> str:
    """Pick desktop/browser/headless, asking once when no flag was given."""
    if args.headless:
        return "headless"
    if args.web:
        return "web"
    if args.desktop:
        return "desktop"
    if not sys.stdin.isatty():
        return "desktop"

    print("Open Kivora in:")
    print("  1. Desktop window")
    print("  2. Browser")
    try:
        choice = input("Choose [1]: ").strip().lower()
    except EOFError:
        return "desktop"
    if choice in {"2", "b", "browser", "web"}:
        return "web"
    return "desktop"


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    mode = choose_mode(args)
    port = find_free_port(args.port)
    context = AppContext.create(data_dir=args.data_dir, debug=args.debug)
    app = create_app(context)
    base_url = f"http://{args.host}:{port}"
    health_url = f"{base_url}/api/health"

    logger.info("Kivora %s starting at %s", __version__, base_url)
    logger.info("Data folder: %s", context.paths.root)

    if mode == "headless":
        try:
            uvicorn.run(app, host=args.host, port=port, log_config=None)
        finally:
            context.close()
        return 0

    if mode == "web":
        if not args.no_browser:
            threading.Thread(
                target=_open_browser_when_ready,
                args=(base_url, health_url),
                daemon=True,
            ).start()
        try:
            uvicorn.run(app, host=args.host, port=port, log_config=None)
        finally:
            context.close()
        return 0

    server = uvicorn.Server(
        uvicorn.Config(app, host=args.host, port=port, log_config=None)
    )
    thread = threading.Thread(target=server.run, name="kivora-api", daemon=True)
    thread.start()

    if not wait_for_url(health_url, timeout=30):
        logger.error("Kivora API did not become ready")
        server.should_exit = True
        thread.join(timeout=5)
        context.close()
        return 1

    try:
        run_window(base_url, debug=args.debug)
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        context.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

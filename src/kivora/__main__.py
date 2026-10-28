from __future__ import annotations

import argparse
import contextlib
import logging
import os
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


def _ensure_standard_streams() -> None:
    """Windows GUI apps (PyInstaller console=False or pythonw) launch with
    sys.stdin, sys.stdout, and sys.stderr set to None. Replace missing streams
    with devnull so standard library calls and print() never raise AttributeError.
    """
    if sys.stdin is None:
        with contextlib.suppress(Exception):
            sys.stdin = open(os.devnull, encoding="utf-8")  # noqa: SIM115
    if sys.stdout is None:
        with contextlib.suppress(Exception):
            sys.stdout = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    if sys.stderr is None:
        with contextlib.suppress(Exception):
            sys.stderr = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115


_ensure_standard_streams()

COMPLETION_SHELLS = ("bash", "zsh", "fish", "powershell")
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def completion_script(shell: str) -> str:
    """Return a standalone completion script for the requested shell."""
    if shell == "bash":
        return """# Kivora bash completion
_kivora() {
  local cur="${COMP_WORDS[COMP_CWORD]}"
  COMPREPLY=( $(compgen -W "--data-dir --port --host --web --desktop --headless --no-browser --allow-remote --debug --version --completions" -- "$cur") )
}
complete -F _kivora kivora
"""
    if shell == "zsh":
        return """#compdef kivora
_kivora() {
  _arguments \\
    '--data-dir[Use a custom data folder]:folder:_files -/' \\
    '--port[Local API port]:port:' \\
    '--host[Bind address]:host:' \\
    '--web[Open the browser]' \\
    '--desktop[Open the desktop window]' \\
    '--headless[Run the API only]' \\
    '--no-browser[Do not open a browser]' \\
    '--debug[Enable debug logging]' \\
    '--version[Show the version]' \\
    '--completions[Print shell completions]:shell:(bash zsh fish powershell)'
}
compdef _kivora kivora
"""
    if shell == "fish":
        return """# Kivora fish completion
complete -c kivora -l data-dir -d "Use a custom data folder" -r
complete -c kivora -l port -d "Local API port" -r
complete -c kivora -l host -d "Bind address" -r
complete -c kivora -l web -d "Open the browser"
complete -c kivora -l desktop -d "Open the desktop window"
complete -c kivora -l headless -d "Run the API only"
complete -c kivora -l no-browser -d "Do not open a browser"
complete -c kivora -l debug -d "Enable debug logging"
complete -c kivora -l version -d "Show the version"
complete -c kivora -l completions -d "Print shell completions" -r -a "bash zsh fish powershell"
"""
    if shell == "powershell":
        return """# Kivora PowerShell completion
Register-ArgumentCompleter -Native -CommandName kivora -ScriptBlock {
  param($wordToComplete, $commandAst, $cursorPosition)
  $options = @(
    '--data-dir', '--port', '--host', '--web', '--desktop',
    '--headless', '--no-browser', '--debug', '--version',
    '--completions'
  )
  $options | Where-Object { $_ -like "$wordToComplete*" } | ForEach-Object {
    [System.Management.Automation.CompletionResult]::new($_, $_, 'ParameterName', $_)
  }
}
"""
    raise ValueError(f"Unsupported shell: {shell}")


def _port_answers(port: int) -> bool:
    """True when something is already serving on this port.

    A plain bind can succeed on macOS even while another socket is listening
    (REUSEADDR semantics), which would let two Kivora instances share a port
    and split traffic. A connect probe is the reliable check.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.25)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def find_free_port(preferred: int) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as candidate:
        try:
            candidate.bind(("127.0.0.1", preferred))
        except OSError:
            pass
        else:
            if not _port_answers(preferred):
                return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as candidate:
        candidate.bind(("127.0.0.1", 0))
        return int(candidate.getsockname()[1])


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kivora",
        description="Kivora — a local-first AI study workspace for Windows, macOS, and Linux.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "How to run Kivora:\n"
            "  kivora                  Launch Kivora (prompts for Desktop window or Browser)\n"
            "  kivora --desktop        Open Kivora in the native desktop window\n"
            "  kivora --web            Open Kivora in your default web browser\n"
            "  kivora setup            Open the post-installation setup & sign-in wizard\n"
            "  kivora --headless       Run the local API server only (http://127.0.0.1:4317)\n"
            "  kivora --port 8080      Run Kivora on a custom local port\n"
            "  kivora --data-dir PATH  Run in portable mode with a custom workspace folder"
        ),
    )
    parser.add_argument(
        "command",
        nargs="?",
        choices=("run", "setup", "install"),
        default="run",
        help="Run Kivora normally or open the setup & installation wizard.",
    )
    parser.add_argument(
        "--setup",
        action="store_true",
        help="Open the installation and user setup wizard.",
    )
    parser.add_argument("--data-dir", help="Use a custom data folder (portable mode).")
    parser.add_argument("--port", type=int, default=4317, help="Local API port.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (local only by default).")
    parser.add_argument(
        "--allow-remote",
        action="store_true",
        help=(
            "Allow a non-loopback --host. Kivora has no accounts: anyone who can "
            "reach the port can read and change your workspace."
        ),
    )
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
        "--completions",
        choices=COMPLETION_SHELLS,
        help="Print shell completion code and exit.",
    )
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
    if getattr(args, "setup", False) or getattr(args, "command", "run") in {"setup", "install"}:
        return "desktop"

    stdin = sys.stdin
    if stdin is None or not getattr(stdin, "isatty", lambda: False)():
        return "desktop"

    if sys.stdout is None:
        return "desktop"

    try:
        print(f"\nKivora v{__version__} — Local-First AI Study Workspace")
        print("CLI commands: kivora --desktop | kivora --web | kivora setup | kivora --help\n")
        print("Open Kivora in:")
        print("  1. Desktop window (default)")
        print("  2. Web browser")
        choice = input("Choose [1]: ").strip().lower()
    except (EOFError, OSError, RuntimeError, AttributeError):
        return "desktop"

    if choice in {"2", "b", "browser", "web"}:
        return "web"
    return "desktop"


def _print_cli_banner(base_url: str, launch_url: str, mode: str) -> None:
    stdout = sys.stdout
    if stdout is None or not getattr(stdout, "write", None):
        return
    try:
        print(f"\n╭─ Kivora v{__version__} ({mode} mode) ─────────────────────────────────")
        print(f"│  App URL:      {base_url}")
        print(f"│  Setup Wizard: {base_url}/setup")
        print(f"│  Launching:    {launch_url}")
        print("│  CLI Options:  kivora --web | kivora --desktop | kivora setup | kivora --help")
        print("╰─ Press Ctrl+C in this terminal to stop Kivora ──────────────────\n")
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    import time

    args = build_parser().parse_args(argv)
    if args.completions:
        if sys.stdout is not None and getattr(sys.stdout, "write", None):
            with contextlib.suppress(Exception):
                print(completion_script(args.completions), end="")
        return 0
    if args.host.lower() not in LOOPBACK_HOSTS and not args.allow_remote:
        msg = (
            f"Refusing to listen on {args.host}: Kivora has no sign-in, so anyone "
            "on the network could read your workspace. Use --allow-remote to "
            "override."
        )
        logger.error(msg)
        if sys.stderr is not None and getattr(sys.stderr, "write", None):
            with contextlib.suppress(Exception):
                print(msg, file=sys.stderr)
        return 2
    mode = choose_mode(args)
    port = find_free_port(args.port)
    context = AppContext.create(data_dir=args.data_dir, debug=args.debug)
    app = create_app(context, allowed_hosts={args.host}, desktop=(mode == "desktop"))
    base_url = f"http://{args.host}:{port}"
    health_url = f"{base_url}/api/health"
    needs_setup = (
        args.setup
        or args.command in {"setup", "install"}
        or (not context.config.onboarding_completed and not context.config.profile_name.strip())
    )
    launch_url = f"{base_url}/setup" if needs_setup else base_url

    logger.info("Kivora %s starting at %s", __version__, base_url)
    logger.info("Data folder: %s", context.paths.root)
    _print_cli_banner(base_url, launch_url, mode)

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
                args=(launch_url, health_url),
                daemon=True,
            ).start()
        try:
            uvicorn.run(app, host=args.host, port=port, log_config=None)
        finally:
            context.close()
        return 0

    server = uvicorn.Server(uvicorn.Config(app, host=args.host, port=port, log_config=None))
    thread = threading.Thread(target=server.run, name="kivora-api", daemon=True)
    thread.start()

    if not wait_for_url(health_url, timeout=30):
        logger.error("Kivora API did not become ready")
        server.should_exit = True
        thread.join(timeout=5)
        context.close()
        return 1

    try:
        try:
            run_window(launch_url, debug=args.debug)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Native desktop window unavailable (%s); opening Kivora in web browser at %s",
                exc,
                launch_url,
            )
            if sys.stdout is not None and getattr(sys.stdout, "write", None):
                with contextlib.suppress(Exception):
                    print(
                        f"Native desktop window unavailable ({exc}); "
                        f"opening Kivora in your web browser at {launch_url}"
                    )
            webbrowser.open(launch_url)
            while thread.is_alive():
                time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        context.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

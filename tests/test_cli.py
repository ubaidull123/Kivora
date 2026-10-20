from __future__ import annotations

import io

import pytest

from kivora.__main__ import build_parser, choose_mode


def test_explicit_modes_do_not_prompt() -> None:
    parser = build_parser()
    assert choose_mode(parser.parse_args(["--headless"])) == "headless"
    assert choose_mode(parser.parse_args(["--web"])) == "web"
    assert choose_mode(parser.parse_args(["--desktop"])) == "desktop"


def test_non_interactive_defaults_to_desktop(monkeypatch) -> None:
    monkeypatch.setattr("kivora.__main__.sys.stdin", io.StringIO())
    assert choose_mode(build_parser().parse_args([])) == "desktop"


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

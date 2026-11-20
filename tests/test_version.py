"""The version a user sees must match the version the project declares."""
from __future__ import annotations

import re
from pathlib import Path

from ledbetter import __version__


def test_version_matches_pyproject():
    text = Path("pyproject.toml").read_text(encoding="utf-8")
    declared = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M).group(1)
    assert __version__ == declared, (
        f"ledbetter.__version__ is {__version__} but pyproject declares {declared}")


def test_cli_reports_the_same_version(capsys):
    from ledbetter import cli
    try:
        cli.main(["--version"])
    except SystemExit:
        pass
    out = capsys.readouterr().out + capsys.readouterr().err
    assert __version__ in out

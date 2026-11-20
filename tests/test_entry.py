"""Frozen-build entry point: `lb.exe <script>.py` must behave like `python`."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("lb_entry", ROOT / "lb_entry.py")
lb_entry = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lb_entry)


def test_script_argument_is_executed(tmp_path, monkeypatch):
    marker = tmp_path / "ran.txt"
    script = tmp_path / "stub_wrapper.py"
    script.write_text(
        "import sys\n"
        f"open(r'{marker}', 'w', encoding='utf-8').write('|'.join(sys.argv[1:]))\n",
        encoding="utf-8")

    monkeypatch.setattr(sys, "argv", ["lb.exe", str(script), "--in-file", "a.txt"])
    assert lb_entry._script_passthrough() is True
    assert marker.read_text(encoding="utf-8") == "--in-file|a.txt"
    assert sys.argv == [str(script), "--in-file", "a.txt"]


def test_cli_arguments_still_reach_the_parser(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["lb.exe", "init", "--db", "x.db"])
    assert lb_entry._script_passthrough() is False
    assert sys.argv == ["lb.exe", "init", "--db", "x.db"]


def test_missing_script_falls_through(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["lb.exe", str(tmp_path / "nope.py")])
    assert lb_entry._script_passthrough() is False

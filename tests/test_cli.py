import pytest

from ledbetter import __version__
from ledbetter.cli import main


def test_version(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_help(capsys):
    assert main([]) == 0
    assert "usage: lb" in capsys.readouterr().out


def test_unimplemented_command(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["ingest"])
    assert exc.value.code == 2

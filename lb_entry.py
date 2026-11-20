"""PyInstaller entry point for the one-folder `lb` build."""
import runpy
import sys
from pathlib import Path


def _script_passthrough() -> bool:
    """Run a bundled .py script as if called by a Python interpreter.

    In a frozen build ``sys.executable`` is ``lb.exe``, so a caller that means
    ``python <script>.py ...`` arrives here as ``lb.exe <script>.py ...``.
    Without this the argument parser sees the script path as a subcommand.
    """
    if len(sys.argv) < 2:
        return False
    target = Path(sys.argv[1])
    if target.suffix.lower() != ".py" or not target.is_file():
        return False
    sys.argv = [str(target)] + sys.argv[2:]
    runpy.run_path(str(target), run_name="__main__")
    return True


if __name__ == "__main__":
    if not _script_passthrough():
        from ledbetter.cli import main

        raise SystemExit(main())

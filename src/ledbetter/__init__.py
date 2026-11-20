"""Ledbetter Workbench — local-first, file-based ontology workbench."""

from __future__ import annotations

try:                                  # installed package: pyproject is the source
    from importlib.metadata import PackageNotFoundError, version as _version

    try:
        __version__ = _version("ledbetter-workbench")
    except PackageNotFoundError:      # running from a source tree
        __version__ = "0.2.0"
except Exception:                     # noqa: BLE001 - never fail an import on this
    __version__ = "0.2.0"

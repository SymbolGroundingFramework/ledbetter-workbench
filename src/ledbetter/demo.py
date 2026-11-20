"""Seed the bundled demo corpus into a writable workspace."""
from __future__ import annotations

import shutil
import sys
from pathlib import Path


def source_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "ledbetter" / "demo"
    return Path(__file__).resolve().parent / "demo"


def seed(target: str | Path = "demo_corpus", force: bool = False) -> Path:
    target = Path(target).resolve()
    if target.exists():
        if not force:
            return target
        shutil.rmtree(target)
    shutil.copytree(source_dir(), target)
    return target

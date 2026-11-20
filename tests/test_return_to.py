"""A decision returns the reviewer to where they made it."""
from __future__ import annotations

from ledbetter.web import _safe_next


def test_safe_next_accepts_local_paths_only():
    assert _safe_next("/matches?color=red", "/x") == "/matches?color=red"
    assert _safe_next("https://evil.example", "/x") == "/x"
    assert _safe_next("//evil.example", "/x") == "/x"
    assert _safe_next("", "/x") == "/x"

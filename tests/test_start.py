"""One-command start prepares a populated demo workspace."""
from __future__ import annotations

from ledbetter.start import prepare_demo


def test_prepare_demo_is_populated(tmp_path):
    db, out, _dist, corpus = prepare_demo(tmp_path)
    assert db.is_file()
    assert (corpus / "schema" / "core.sql").is_file()
    assert (out / "register.yaml").is_file()

"""Portable bundle contains the register, reports, exports, and hashes."""
from __future__ import annotations

import hashlib
import zipfile

from ledbetter.bundle import build_bundle


def test_bundle_has_manifest_and_checksums(tmp_path):
    analysis = tmp_path / "out"
    exports = tmp_path / "dist"
    analysis.mkdir()
    exports.mkdir()
    (analysis / "register.yaml").write_text("candidates: []\n", encoding="utf-8")
    (exports / "skos.ttl").write_text("@prefix skos: <x> .\n", encoding="utf-8")
    target, count = build_bundle(analysis, exports, tmp_path / "bundle.zip")
    assert target.is_file() and count >= 5
    with zipfile.ZipFile(target) as zf:
        names = set(zf.namelist())
        assert {"analysis/register.yaml", "exports/skos.ttl",
                "manifest.json", "README.md", "SHA256SUMS.txt"} <= names
        sums = zf.read("SHA256SUMS.txt").decode("utf-8")
        assert "analysis/register.yaml" in sums
        expected = hashlib.sha256((analysis / "register.yaml").read_bytes()).hexdigest()
        assert expected in sums

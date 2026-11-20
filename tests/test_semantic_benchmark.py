"""The semantic fixtures, graded in CI without a model."""
from __future__ import annotations

from pathlib import Path

from ledbetter.benchmark import evaluate

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "benchmarks" / "semantic" / "corpus"
EXPECTED = ROOT / "benchmarks" / "semantic" / "expected.json"


def test_fixture_corpus_meets_every_expectation(tmp_path):
    report = evaluate(CORPUS, EXPECTED, tmp_path / "studio.db", tmp_path / "out")
    failed = [case for case in report["cases"] if not case["ok"]]
    assert report["ok"], failed
    assert report["counts"]["passed"] == report["counts"]["cases"]
    assert (tmp_path / "out" / "semantic-report.json").is_file()


def test_same_label_with_different_meanings_is_a_conflict(tmp_path):
    report = evaluate(CORPUS, EXPECTED, tmp_path / "studio.db", tmp_path / "out")
    conflicts = [case for case in report["cases"] if case["case"] == "conflict_pair"]
    assert conflicts and all(case["ok"] for case in conflicts)


def test_identifier_variants_become_one_candidate(tmp_path):
    report = evaluate(CORPUS, EXPECTED, tmp_path / "studio.db", tmp_path / "out")
    identifiers = [case for case in report["cases"] if case["case"] == "identifier_pair"]
    assert identifiers and all(case["ok"] for case in identifiers)

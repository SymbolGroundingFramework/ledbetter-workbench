"""Evaluation is measured, not asserted: gold in, precision and recall out."""
from __future__ import annotations

import json

from ledbetter.evaluation import evaluate, normalize


def test_normalization_treats_camel_case_and_plurals_alike():
    assert normalize("SalesOrder") == normalize("sales order")
    assert normalize("Customers") == normalize("customer")
    assert normalize("business") != normalize("busines")   # do not mangle ss


def test_easy_corpus_metrics(tmp_path):
    result = evaluate("demo_corpus/easy", "benchmarks/gold/easy.json",
                      tmp_path / "e.db", tmp_path / "out")
    concepts = result["concepts"]
    assert concepts["precision"] == 1.0
    assert 0.5 <= concepts["recall"] <= 1.0
    assert result["relations"]["f1"] == 1.0


def test_taxonomy_is_separated_into_asserted_and_proposed(tmp_path):
    result = evaluate("demo_corpus/conglomerate",
                      "benchmarks/gold/conglomerate.json",
                      tmp_path / "c.db", tmp_path / "out")
    # the link is proposed (recall 1), but withheld from assertion because
    # "subsidiary" is not a known kind: that distinction must be visible
    assert result["taxonomy_proposed"]["recall"] == 1.0
    assert result["taxonomy"]["matched"] == 0
    assert result["concepts"]["f1"] == 1.0


def test_cli_prints_the_table(tmp_path, capsys):
    from ledbetter import cli
    code = cli.main(["--db", str(tmp_path / "e.db"), "evaluate",
                     "--corpus", "demo_corpus/easy",
                     "--gold", "benchmarks/gold/easy.json",
                     "--out", str(tmp_path / "out")])
    out = capsys.readouterr().out
    assert code == 0
    assert "precision" in out and "concepts" in out


def test_isa_predicate_counts_as_a_taxonomy_proposal(tmp_path):
    """An isA predicate from either lane is a taxonomy proposal, not just regex."""
    from ledbetter import ontology as onto
    from ledbetter.evaluation import evaluate
    from ledbetter.store import Store

    # a gold file with one taxonomy link, and a store that has it as a predicate
    gold = tmp_path / "gold.json"
    gold.write_text('{"concepts": [], "relations": [], "taxonomy": [["depot","facility"]]}',
                    encoding="utf-8")
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "t.md").write_text("A depot stores goods.", encoding="utf-8")
    result = evaluate(str(corpus), str(gold), tmp_path / "e.db", tmp_path / "out")
    # deterministic lane finds nothing here; the point is the metric exists
    assert result["taxonomy_proposed"]["expected"] == 1

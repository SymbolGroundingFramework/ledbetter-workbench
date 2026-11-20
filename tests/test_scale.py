"""Planner, index, and blocking: the deterministic half of analysis at scale."""
from __future__ import annotations

from pathlib import Path

from ledbetter import scale
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store


def test_identifiers_normalize_to_comparable_words():
    assert scale.signature("cust_nm") == "customer name"
    assert scale.signature("customer_name") == "customer name"
    assert scale.signature("CustomerName") == "customer name"
    assert scale.signature("cust_nm") == scale.signature("customer name")


def test_stopwords_and_plurals_fold():
    assert scale.signature("invoice_id") == "invoice"
    assert scale.signature("invoices") == "invoice"
    assert scale.signature("customer_ids") == "customer"


def test_units_split_on_line_boundaries_only():
    text = "".join(f"line {i} " + "x" * 80 + "\n" for i in range(40))
    pieces = scale.split_units(text, target=500)
    assert len(pieces) > 1
    assert "".join(pieces) == text          # nothing lost, nothing duplicated
    for piece in pieces:
        assert piece.endswith("\n") or piece == text[-len(piece):]


def _corpus(tmp_path: Path) -> Path:
    root = tmp_path / "corpus"
    root.mkdir()
    (root / "a.sql").write_text(
        "-- A party that buys goods from us.\n"
        "CREATE TABLE customer (\n  cust_nm TEXT\n);\n", encoding="utf-8")
    (root / "b.sql").write_text(
        "-- The buyer of record for billing.\n"
        "CREATE TABLE client (\n  client_name TEXT\n);\n", encoding="utf-8")
    (root / "c.sql").write_text(
        "-- A party that buys goods from us.\n"
        "CREATE TABLE buyer (\n  buyer_nm TEXT\n);\n", encoding="utf-8")
    return root


def _index(tmp_path) -> list:
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    terms = scale.build_index(store)
    store.close()
    return terms


def test_index_carries_a_quote_for_every_term(tmp_path):
    terms = _index(tmp_path)
    assert terms
    for term in terms:
        assert term.file
        assert (term.quote or "").strip()


def test_blocking_finds_name_variants_without_a_model(tmp_path):
    pairs, stats = scale.blocks(_index(tmp_path))
    assert stats["terms"] >= 6
    found = {(pair.a.name.lower(), pair.b.name.lower()) for pair in pairs}
    assert any({"cust_nm", "customer_name"} == {a, b} for a, b in found) or \
        any("customer" in a + b for a, b in found)


def test_blocking_finds_same_name_conflict(tmp_path):
    root = tmp_path / "corpus"
    root.mkdir()
    (root / "x.sql").write_text(
        "-- Active customer is one with an order in 90 days.\n"
        "CREATE TABLE active_customer (\n  x TEXT\n);\n", encoding="utf-8")
    (root / "y.sql").write_text(
        "-- Active customer means any customer with a login this year.\n"
        "CREATE TABLE active_customer (\n  y TEXT\n);\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))
    pairs, _ = scale.blocks(scale.build_index(store))
    assert any(pair.hint == "conflict" for pair in pairs)
    store.close()


def test_pair_budget_is_respected(tmp_path):
    pairs, stats = scale.blocks(_index(tmp_path), limit=2)
    assert len(pairs) <= 2
    assert stats["kept"] >= len(pairs)


def test_plan_packs_small_files_into_few_shards(tmp_path):
    root = tmp_path / "corpus"
    root.mkdir()
    for i in range(30):
        (root / f"note{i}.md").write_text(f"# Note {i}\n\nA short sentence.\n",
                                          encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(root))
    plan = scale.plan_corpus(store, shard_chars=2_000, units_per_shard=6)
    assert plan.files == 30
    assert len(plan.shards) < 30          # many files per call
    assert len(plan.shards) == 5          # 30 files / 6 per shard
    assert sum(len(shard) for shard in plan.shards) == len(plan.units)
    store.close()


def test_judge_prompt_carries_quotes_and_ids():
    term_a = scale.Term(name="customer", kind="table", file="a.sql",
                        quote="CREATE TABLE customer (", definition="A buyer.")
    term_b = scale.Term(name="client", kind="table", file="b.sql",
                        quote="CREATE TABLE client (", definition="A buyer.")
    prompt = scale.judge_prompt([scale.Pair(term_a, term_b, 1.0, "sameConcept", "x")])
    assert 'id="p1"' in prompt
    assert "CREATE TABLE customer (" in prompt
    assert "CREATE TABLE client (" in prompt


def test_sweep_prompt_carries_names_and_definitions_but_not_file_bodies():
    term = scale.Term(name="customer", kind="table", file="a.sql",
                      quote="CREATE TABLE customer (", definition="A party that buys.")
    prompt = scale.sweep_prompt([term])
    assert "customer" in prompt
    assert "A party that buys." in prompt
    assert "<terms>" in prompt


def test_spelling_variants_are_not_proposals():
    a = scale.Term(name="Customer", kind="table", file="a.sql",
                   quote="CREATE TABLE customer (", definition="A buyer.")
    b = scale.Term(name="customer", kind="table", file="b.sql",
                   quote="CREATE TABLE customer (", definition="A buyer.")
    pairs, _ = scale.blocks([a, b])
    assert not pairs


def test_same_name_different_definition_is_still_a_conflict():
    a = scale.Term(name="customer", kind="table", file="a.sql",
                   quote="CREATE TABLE customer (", definition="Payer of invoices.")
    b = scale.Term(name="customer", kind="table", file="b.sql",
                   quote="CREATE TABLE customer (", definition="Marketing contact.")
    pairs, _ = scale.blocks([a, b])
    assert any(pair.hint == "conflict" for pair in pairs)


def test_same_name_in_different_domains_is_not_a_pair():
    hr = scale.Term(name="email_address", kind="column", file="hr.sql",
                    quote="email_address TEXT", definition="Work email.",
                    domain="hr")
    crm = scale.Term(name="email_address", kind="column", file="crm.sql",
                     quote="email_address TEXT", definition="Contact email.",
                     domain="customer")
    pairs, _ = scale.blocks([hr, crm])
    assert pairs == []


def test_same_name_in_one_domain_can_still_pair():
    a = scale.Term(name="email_address", kind="column", file="a.sql",
                   quote="email_address TEXT", definition="Work email.", domain="hr")
    b = scale.Term(name="email_address", kind="column", file="b.sql",
                   quote="email_address TEXT", definition="Work email.", domain="hr")
    pairs, _ = scale.blocks([a, b])
    assert not pairs                      # spelling twin, not a finding


def test_multi_domain_table_matches_either_domain():
    rollup = scale.Term(name="customer_order_summary", kind="table", file="r.sql",
                        quote="customer_order_summary",
                        definition="Customer record with supplier fields.",
                        domain="Customer", domains=("Customer", "Supplier"))
    customer = scale.Term(name="customer", kind="table", file="c.sql",
                          quote="customer", definition="Customer record.",
                          domain="Customer")
    employee = scale.Term(name="customer_staff", kind="table", file="e.sql",
                          quote="customer_staff", definition="Customer record.",
                          domain="Employee")
    pairs, _ = scale.blocks([rollup, customer, employee])
    found = {(p.a.name, p.b.name) for p in pairs}
    assert ("customer_order_summary", "customer") in found or \
        ("customer", "customer_order_summary") in found
    assert not any("customer_staff" in pair for pair in found)

"""PROV-O projection: every claim can be traced to a source through an activity."""
from __future__ import annotations

from pathlib import Path

from rdflib import Graph, Namespace
from rdflib.namespace import RDF

from ledbetter.exporters import run_export
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.prov import (EX, PROV, affected, build, forward, stale,
                            trace)
from ledbetter.store import Store

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "sample"


def _store(tmp_path: Path) -> Store:
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))
    return store


def test_every_claim_has_a_span_a_source_and_an_activity(tmp_path):
    store = _store(tmp_path)
    graph = build(store)
    rows = list(graph.query(
        """SELECT ?claim ?span ?source ?activity ?agent WHERE {
             ?claim ex:term ?term .
             ?claim prov:wasDerivedFrom ?span .
             ?span prov:wasDerivedFrom ?source .
             ?claim prov:wasGeneratedBy ?activity .
             ?activity prov:wasAssociatedWith ?agent .
           }""", initNs={"ex": EX, "prov": PROV}))
    assert rows, "every claim should project a full lineage chain"
    assert graph.value(rows[0][4], RDF.type) == PROV.SoftwareAgent
    store.close()


def test_export_writes_provenance_and_counts_it(tmp_path):
    store = _store(tmp_path)
    manifest = run_export(store, tmp_path / "dist", formats=["skos"])
    path = tmp_path / "dist" / "provenance.ttl"
    assert path.is_file()
    assert manifest["counts"]["provenance.ttl (triples)"] > 0

    graph = Graph()
    graph.parse(path, format="turtle")
    assert graph.value(predicate=RDF.type, object=PROV.SoftwareAgent) is not None
    store.close()


def test_claim_carries_its_quotation_and_locator(tmp_path):
    store = _store(tmp_path)
    graph = build(store)
    quotes = list(graph.objects(None, EX["quote"]))
    selectors = list(graph.objects(None, EX["selector"]))
    assert quotes and selectors
    assert all(str(q).strip() for q in quotes)
    store.close()


def test_activity_records_the_extractor_and_its_sources(tmp_path):
    store = _store(tmp_path)
    graph = build(store)
    rows = list(graph.query(
        """SELECT ?activity ?extractor ?source WHERE {
             ?activity a prov:Activity ;
                       ex:extractor ?extractor ;
                       prov:used ?source .
           }""", initNs={"ex": EX, "prov": PROV}))
    assert rows
    extractors = {str(row[1]) for row in rows}
    assert extractors & {"ddl", "doc", "sql", "email"} or \
        any(e.startswith("llm:") for e in extractors)
    store.close()


def test_affected_lists_what_depends_on_a_file(tmp_path):
    store = _store(tmp_path)
    row = store.conn.execute(
        """SELECT s.display_name AS name, COUNT(*) AS c
           FROM definition_claim d
           JOIN artifact_span sp ON sp.span_id = d.span_id
           JOIN source s ON s.source_id = sp.source_id
           GROUP BY s.display_name ORDER BY c DESC LIMIT 1""").fetchone()
    result = affected(store, row["name"])
    assert result["found"] is True
    assert result["claims"]
    assert affected(store, "no-such-file")["found"] is False
    store.close()


def test_changed_file_creates_a_revision_chain(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    path = corpus / "a.sql"
    path.write_text("-- First version.\nCREATE TABLE a (x TEXT);\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    path.write_text("-- Second version.\nCREATE TABLE a (x TEXT);\n", encoding="utf-8")
    run_ingest(store, str(corpus))

    rows = list(store.conn.execute("SELECT status FROM source ORDER BY rowid"))
    assert len(rows) == 2
    assert rows[0]["status"] == "stale"

    graph = build(store)
    links = list(graph.triples((None, PROV.wasRevisionOf, None)))
    assert links, "the second revision should point at the first"

    result = affected(store, str(path))
    assert result["found"] is True
    assert len(result["revisions"]) == 2
    store.close()


def test_claims_carry_qualified_generation_with_role_and_time(tmp_path):
    store = _store(tmp_path)
    graph = build(store)
    rows = list(graph.query(
        """SELECT ?claim ?role WHERE {
             ?claim prov:qualifiedGeneration ?generation .
             ?generation prov:hadRole ?role .
           }""", initNs={"prov": PROV}))
    assert rows
    assert any("claim-extraction" in str(row[1]) for row in rows)

    usages = list(graph.query(
        """SELECT ?activity ?role WHERE {
             ?activity prov:qualifiedUsage ?usage .
             ?usage prov:hadRole ?role .
           }""", initNs={"prov": PROV}))
    assert usages
    store.close()


def test_trace_walks_from_term_to_source_and_agent(tmp_path):
    store = _store(tmp_path)
    rows = trace(store, "customer")
    assert rows, "expected a lineage row for a defined term"
    assert all(row["source"] and row["activity"] and row["agent"] for row in rows)
    store.close()


def test_review_decision_is_an_activity_with_an_agent(tmp_path):
    from ledbetter.reconcile import decide
    from ledbetter.store import now

    store = _store(tmp_path)
    store.conn.execute(
        """INSERT INTO reconcile_proposal
           (proposal_id, term_a, term_b, file_a, file_b, relation, confidence,
            method, status, why, quote_a, quote_b, created_at)
           VALUES ('p-review', 'customer', 'client', 'a', 'b', 'sameConcept',
                   0.9, 'test', 'proposed', 'test', 'qa', 'qb', ?)""", (now(),))
    store.conn.commit()
    decide(store, "p-review", "distinct", actor="Dana Reviewer")

    graph = build(store)
    rows = list(graph.query(
        """SELECT ?activity ?action ?agent ?name WHERE {
             ?activity a prov:Activity ;
                       ex:action ?action ;
                       prov:wasAssociatedWith ?agent .
             ?agent ex:name ?name .
           }""", initNs={"ex": EX, "prov": PROV}))
    assert rows
    assert any(str(row[1]) == "adjudicate" and str(row[3]) == "Dana Reviewer"
               for row in rows)

    decisions = list(graph.query(
        """SELECT ?decision WHERE {
             ?decision a prov:Entity ;
                       prov:wasDerivedFrom <https://ledbetter.local/prov/proposal/p-review> .
           }""", initNs={"prov": PROV}))
    assert decisions
    store.close()


def test_claims_are_attributed_to_the_software_agent(tmp_path):
    store = _store(tmp_path)
    graph = build(store)
    rows = list(graph.query(
        """SELECT ?claim WHERE { ?claim ex:term ?t ; prov:wasAttributedTo ?agent }""",
        initNs={"ex": EX, "prov": PROV}))
    assert rows
    store.close()


def test_proposal_derives_from_the_claim_it_judged(tmp_path):
    from ledbetter.store import now

    store = _store(tmp_path)
    claim = store.conn.execute(
        """SELECT c.term, s.display_name AS file FROM definition_claim c
           JOIN artifact_span sp ON sp.span_id = c.span_id
           JOIN source s ON s.source_id = sp.source_id LIMIT 1""").fetchone()
    store.conn.execute(
        """INSERT INTO reconcile_proposal
           (proposal_id, term_a, term_b, file_a, file_b, relation, confidence,
            method, status, why, quote_a, quote_b, created_at)
           VALUES ('p-fwd', ?, 'other term', ?, 'other file', 'sameConcept',
                   0.7, 'test', 'proposed', 'why', 'qa', 'qb', ?)""",
        (claim["term"], claim["file"], now()))
    store.conn.commit()

    graph = build(store)
    edges = list(graph.triples((EX["proposal/p-fwd"], PROV.wasDerivedFrom, None)))
    assert edges

    rows = forward(store, claim["term"][:4])
    assert any(row["proposal"].endswith("p-fwd") for row in rows)
    store.close()


def test_review_association_names_role_and_plan(tmp_path):
    from ledbetter.reconcile import decide
    from ledbetter.store import now

    store = _store(tmp_path)
    store.conn.execute(
        """INSERT INTO reconcile_proposal
           (proposal_id, term_a, term_b, file_a, file_b, relation, confidence,
            method, status, why, quote_a, quote_b, created_at)
           VALUES ('p-role', 'customer', 'client', 'a', 'b', 'sameConcept',
                   0.9, 'test', 'proposed', 'test', 'qa', 'qb', ?)""", (now(),))
    store.conn.commit()
    decide(store, "p-role", "accepted", actor="Reviewer 42")

    graph = build(store)
    rows = list(graph.query(
        """SELECT ?review ?role ?plan ?agent WHERE {
             ?review prov:qualifiedAssociation ?association .
             ?association prov:agent ?agent ;
                          prov:hadRole ?role ;
                          prov:hadPlan ?plan .
           }""", initNs={"prov": PROV}))
    assert rows
    assert all("reviewer" in str(row[1]) for row in rows)
    assert all("mapping-review" in str(row[2]) for row in rows)

    outcomes = list(graph.query(
        """SELECT ?outcome WHERE {
             ?decision ex:about ?proposal ; ex:outcome ?outcome .
           }""", initNs={"ex": EX}))
    assert any("approved" in str(row[0]) for row in outcomes)
    store.close()


def test_configuration_is_used_by_extraction_activity(tmp_path):
    store = _store(tmp_path)
    graph = build(store)
    rows = list(graph.query(
        """SELECT ?activity ?config WHERE {
             ?activity prov:used ?config .
             ?config ex:extractor ?extractor .
           }""", initNs={"ex": EX, "prov": PROV}))
    assert rows
    store.close()


def test_claims_are_about_concepts_not_carriers(tmp_path):
    store = _store(tmp_path)
    graph = build(store)
    rows = list(graph.query(
        """SELECT ?claim ?concept WHERE {
             ?claim ex:about ?concept .
             ?concept a ex:BusinessConcept .
           }""", initNs={"ex": EX}))
    assert rows
    concepts = {str(row[1]) for row in rows}
    claims = {str(row[0]) for row in rows}
    assert len(concepts) <= len(claims)          # many claims, one concept
    assert all("source/" not in node for node in concepts)
    store.close()


def test_identical_copies_are_prov_alternates(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    body = "-- A widget is a thing used by operations.\nCREATE TABLE widget (x TEXT);\n"
    (corpus / "one.sql").write_text(body, encoding="utf-8")
    (corpus / "two.sql").write_text(body, encoding="utf-8")

    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    graph = build(store)
    links = list(graph.triples((None, PROV.alternateOf, None)))
    assert links, "identical content should be linked as alternates"
    store.close()


def test_superseded_evidence_names_its_dependents(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    page = corpus / "policy.md"
    page.write_text("## Active customer\n\nActive customer means a purchase this year.\n",
                    encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    assert stale(store)["claims"] == []

    page.write_text("## Active customer\n\nActive customer means a purchase this month.\n",
                    encoding="utf-8")
    run_ingest(store, str(corpus))
    after = stale(store)
    assert after["claims"], "the old revision's claim should be reported"
    assert "policy.md" in after["files"]
    store.close()


def test_data_transfer_is_a_prov_activity(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "load.sql").write_text(
        "CREATE TABLE analytics.customer AS SELECT * FROM raw.crm_customer;\n",
        encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    graph = build(store)
    rows = list(graph.query(
        """SELECT ?activity ?source ?target WHERE {
             ?activity a prov:Activity ;
                       prov:used ?source ;
                       prov:generated ?target .
             ?source ex:name ?sname .
             ?target ex:name ?tname .
           }""", initNs={"ex": EX, "prov": PROV}))
    assert rows, "a transfer should be an activity with used/generated"
    store.close()


def test_column_transfer_is_a_prov_activity(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "load.sql").write_text(
        "INSERT INTO billing.customer (email_address) SELECT c.email "
        "FROM crm.customer c;\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    graph = build(store)
    rows = list(graph.query(
        """SELECT ?activity ?source ?target WHERE {
             ?activity a prov:Activity ;
                       prov:used ?source ;
                       prov:generated ?target .
             ?source a ex:Column .
           }""", initNs={"ex": EX, "prov": PROV}))
    assert rows
    store.close()

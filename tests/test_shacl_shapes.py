"""SHACL export: well-formed shapes, enforced vs candidate, readable messages."""
from __future__ import annotations

import pyshacl
import rdflib
from rdflib.namespace import RDF, SH

from ledbetter import ontology as onto
from ledbetter.exporters import run_export
from ledbetter.store import Store


def _store(tmp_path) -> Store:
    store = Store(tmp_path / "studio.db")
    # a shape only compiles for a class the ontology declares
    for label in ("Status", "Customer", "Order"):
        onto.decide(store, "concept", onto.add_concept(store, label, f"a {label.lower()}"),
                    "accepted")
    # ... and only when it resolves to a declared property
    from ledbetter.model import Candidate
    store.conn.execute(
        """INSERT OR IGNORE INTO source (source_id, kind, uri, display_name, sha256,
           byte_size, captured_at, status) VALUES ('s','other','u','x','h',1,'t','parsed')""")
    store.conn.commit()
    store.add_candidate(Candidate(kind="property", label="Status.value",
                                  anchor="Status.value", line=1, extractor="ddl"), "s")
    return store


def _shapes(store: Store, tmp_path) -> rdflib.Graph:
    run_export(store, tmp_path / "out", formats=["shacl"])
    graph = rdflib.Graph()
    graph.parse(str(tmp_path / "out" / "shapes.ttl"), format="turtle")
    return graph


def test_shapes_are_meta_valid(tmp_path):
    store = _store(tmp_path)
    rid = onto.add_rule(store, "A status must be one of: new, paid.",
                        kind="allowed values", subject="Status")
    onto.decide(store, "rule", rid, "accepted")
    graph = _shapes(store, tmp_path)
    ok, report, _ = pyshacl.validate(graph, shacl_graph=None, meta_shacl=True)
    assert ok, str(report)[:600]
    store.close()


def test_sh_in_is_an_rdf_list(tmp_path):
    store = _store(tmp_path)
    rid = onto.add_rule(store, "A status must be one of: new, paid.",
                        kind="allowed values", subject="Status")
    onto.decide(store, "rule", rid, "accepted")
    graph = _shapes(store, tmp_path)
    heads = list(graph.objects(None, SH["in"]))
    assert heads, "sh:in must be emitted"
    head = heads[0]
    assert isinstance(head, rdflib.BNode), "sh:in must point at a list node"
    assert list(graph.objects(head, RDF.first)), "the list must have a first value"
    store.close()


def test_every_shape_carries_a_message(tmp_path):
    store = _store(tmp_path)
    rid = onto.add_rule(store, "A status must be one of: new, paid.",
                        kind="allowed values", subject="Status")
    onto.decide(store, "rule", rid, "accepted")
    graph = _shapes(store, tmp_path)
    shapes = list(graph.subjects(RDF.type, SH.NodeShape))
    assert shapes
    assert all(list(graph.objects(shape, SH.message)) for shape in shapes)
    store.close()


def test_candidate_shapes_are_warnings(tmp_path):
    store = _store(tmp_path)
    source = tmp_path / "corpus"
    source.mkdir()
    (source / "schema.sql").write_text(
        "CREATE TABLE invoice (\n"
        "  invoice_id INTEGER PRIMARY KEY,\n"
        "  status_cd TEXT CHECK (status_cd IN ('new', 'paid'))\n"
        ");\n", encoding="utf-8")
    from ledbetter.pipeline import run_discover, run_ingest
    run_ingest(store, str(source))
    run_discover(store, str(tmp_path / "out"))
    graph = _shapes(store, tmp_path)
    warnings = list(graph.subjects(SH.severity, SH.Warning))
    assert warnings, "schema-derived constraints must export as warnings"
    store.close()


def test_each_column_gets_its_own_property_path(tmp_path):
    """Two columns of one table must not share a shape path, or their datatype
    constraints contradict each other on one path."""
    corpus = tmp_path / "schema"
    corpus.mkdir()
    (corpus / "s.sql").write_text(
        "CREATE TABLE invoice (\n"
        "  invoice_id INTEGER PRIMARY KEY,\n"
        "  amount NUMERIC CHECK (amount > 0),\n"
        "  status_cd TEXT CHECK (status_cd IN ('new','paid'))\n"
        ");\n", encoding="utf-8")
    store = _store(tmp_path)
    from ledbetter.pipeline import run_discover, run_ingest
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    graph = _shapes(store, tmp_path)
    paths = {str(graph.value(prop, SH.path))
             for prop in graph.objects(None, SH.property)}
    column_paths = {p for p in paths if "prop_" in p}
    assert len(column_paths) >= 3, column_paths
    assert any("amount" in p for p in column_paths)
    assert any("status_cd" in p for p in column_paths)
    store.close()


def test_enum_shape_rejects_a_value_outside_the_set(tmp_path):
    import pyshacl
    corpus = tmp_path / "schema"
    corpus.mkdir()
    (corpus / "s.sql").write_text(
        "CREATE TABLE invoice (\n"
        "  invoice_id INTEGER PRIMARY KEY,\n"
        "  status_cd TEXT CHECK (status_cd IN ('new','paid'))\n"
        ");\n", encoding="utf-8")
    store = _store(tmp_path)
    from ledbetter.pipeline import run_discover, run_ingest
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    shapes = _shapes(store, tmp_path)

    shape = path = target = None
    for candidate in shapes.subjects(rdflib.RDF.type, SH.NodeShape):
        for prop in shapes.objects(candidate, SH.property):
            if shapes.value(prop, SH["in"]) is not None:
                shape, path = candidate, shapes.value(prop, SH.path)
                target = shapes.value(candidate, SH.targetClass)
                break
        if shape is not None:
            break
    assert shape is not None, "the CHECK enum must become a shape"

    instance = rdflib.URIRef("https://ledbetter.local/ontology#instance-1")
    def conforms(value: str) -> bool:
        data = rdflib.Graph()
        data.add((instance, rdflib.RDF.type, target))
        data.add((instance, rdflib.RDFS.label, rdflib.Literal("instance-1")))
        data.add((instance, path, rdflib.Literal(value)))
        ok, _, _ = pyshacl.validate(data, shacl_graph=shapes,
                                    allow_warnings=False)
        return ok

    assert conforms("paid") is True
    assert conforms("bogus") is False
    store.close()


def test_snake_case_table_labels_still_get_paths(tmp_path):
    """The candidate label is EstimateLines while the table is estimate_lines;
    every shape must still resolve its column property and carry a path, or the
    shapes graph fails meta-validation."""
    import pyshacl
    corpus = tmp_path / "schema"
    corpus.mkdir()
    (corpus / "s.sql").write_text(
        "CREATE TABLE estimate_lines (\n"
        "  estimate_line_id INTEGER PRIMARY KEY,\n"
        "  quantity NUMERIC CHECK (quantity > 0),\n"
        "  status_cd TEXT CHECK (status_cd IN ('open','closed'))\n"
        ");\n", encoding="utf-8")
    store = _store(tmp_path)
    from ledbetter.pipeline import run_discover, run_ingest
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    graph = _shapes(store, tmp_path)

    property_shapes = [o for o in graph.objects(None, SH.property)]
    assert property_shapes
    assert all(graph.value(p, SH.path) is not None for p in property_shapes), \
        "every property shape needs an sh:path"
    ok, report, _ = pyshacl.validate(graph, shacl_graph=None, meta_shacl=True)
    assert ok, str(report)[:600]
    store.close()

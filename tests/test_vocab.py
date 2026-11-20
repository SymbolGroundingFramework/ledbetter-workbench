"""Vocabulary import: schema.org reference + crosswalk proposals."""
from __future__ import annotations

from ledbetter import ontology as onto, vocab
from ledbetter.store import Store


def test_import_loads_reference_concepts(tmp_path):
    store = Store(tmp_path / "studio.db")
    result = vocab.import_reference(store)
    assert result["concepts"] >= 8
    reference = [c for c in onto.concepts(store, "accepted")
                 if c["source"] == "schema.org"]
    labels = {c["label"] for c in reference}
    assert {"Person", "Order", "Invoice", "PostalAddress"} <= labels
    store.close()


def test_crosswalk_maps_local_to_standard(tmp_path):
    store = Store(tmp_path / "studio.db")
    store.conn.execute(
        """INSERT INTO type_candidate
           (candidate_id, kind, label, normalized_label, system, department,
            standing, extractor, confidence, created_at, updated_at)
           VALUES ('c1','class','Customer','customer','alpha','crm',
                   'candidate','test',0.9,'t','t'),
                  ('c2','class','Supplier','supplier','alpha','erp',
                   'candidate','test',0.9,'t','t')""")
    store.conn.commit()
    proposals = {p["local"]: p for p in vocab.crosswalk_proposals(store)}
    assert proposals["Customer"]["relation"] == "exactMatch"
    assert proposals["Customer"]["target"] == "schema:Customer"
    assert proposals["Supplier"]["relation"] == "closeMatch"
    assert proposals["Supplier"]["target"] == "schema:Organization"
    store.close()

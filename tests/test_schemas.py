"""OpenAPI and Avro contracts become classes and properties."""
from __future__ import annotations

from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.schemas import parse_schema
from ledbetter.store import Store

OPENAPI = (
    '{"openapi":"3.0.0","components":{"schemas":{"Customer":'
    '{"description":"A buyer of goods.","properties":{"email":'
    '{"type":"string","description":"Primary contact email"}}}}}}'
)
AVRO = (
    '{"type":"record","name":"Order","doc":"A completed sale.",'
    '"fields":[{"name":"order_id","type":"string"}]}'
)


def test_openapi_schema_yields_class_and_property():
    records = parse_schema(OPENAPI, "api.json")
    labels = {(record.kind, record.label) for record in records}
    assert ("class", "Customer") in labels
    assert ("property", "Customer.email") in labels
    definition = next(r.definition for r in records if r.label == "Customer")
    assert definition == "A buyer of goods."


def test_avro_record_yields_class_and_property():
    records = parse_schema(AVRO, "event.avsc")
    labels = {(record.kind, record.label) for record in records}
    assert ("class", "Order") in labels
    assert ("property", "Order.order_id") in labels


def test_unrelated_json_is_not_a_schema():
    assert parse_schema('{"rows": [1, 2, 3]}', "data.json") == []


def test_pipeline_stores_both_formats(tmp_path):
    corpus = tmp_path / "corpus"
    crm = corpus / "systems" / "alpha" / "departments" / "sales"
    crm.mkdir(parents=True)
    (crm / "api.json").write_text(OPENAPI, encoding="utf-8")
    (crm / "event.avsc").write_text(AVRO, encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    rows = {row[0]: row[1] for row in store.conn.execute(
        "SELECT label, extractor FROM type_candidate")}
    assert rows.get("Customer") == "schema:openapi"
    assert rows.get("Order") == "schema:avro"
    store.close()

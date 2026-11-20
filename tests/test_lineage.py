"""Lineage from SQL and dbt conventions, independent of the ETL product."""
from __future__ import annotations

from ledbetter.lineage import extract


def test_ctas_records_target_and_source():
    edges = extract("CREATE TABLE analytics.customer AS SELECT * FROM raw.crm_customer;")
    assert edges
    assert edges[0]["target"].endswith("analytics.customer")
    assert edges[0]["source"].endswith("raw.crm_customer")
    assert edges[0]["kind"] == "ctas"


def test_insert_select_records_lineage():
    edges = extract("INSERT INTO billing.customer (id) SELECT id FROM crm.account;")
    assert {(e["target"], e["source"], e["kind"]) for e in edges} == {
        ("billing.customer", "crm.account", "insert")}


def test_merge_uses_its_source():
    edges = extract(
        "MERGE INTO dim.customer t USING staging.customer s ON t.id = s.id "
        "WHEN MATCHED THEN UPDATE SET t.name = s.name;")
    assert any(e["kind"] == "merge" and e["source"].endswith("staging.customer")
               for e in edges)


def test_dbt_refs_become_sources_and_the_model_is_the_target():
    sql = "select * from {{ ref('stg_customer') }} join {{ source('crm', 'account') }} a on 1=1"
    edges = extract(sql, model_name="analytics/customer")
    assert {e["source"] for e in edges} == {"stg_customer", "crm.account"}
    assert all(e["target"] == "analytics/customer" for e in edges)
    assert all(e["kind"] == "model" for e in edges)


def test_unparseable_sql_makes_no_claims():
    assert extract("this is not sql at all") == []
    assert extract("") == []

"""Vocabulary import ("pick"): a curated schema.org reference layer.

Imported types are read-only reference. Local harvested concepts stay primary;
the import exists to propose crosswalks (exactMatch/closeMatch) a reviewer can
ratify — the standard-vocabulary bootstrap, not a merge.
"""
from __future__ import annotations

from .ontology import add_concept, add_predicate
from .store import Store

# A deliberately small, defensible schema.org subset for business ontologies.
SCHEMA_ORG = [
    {"label": "Person", "definition": "A human being.", "iri": "schema:Person"},
    {"label": "Organization", "definition": "A company, institution, or group.",
     "iri": "schema:Organization"},
    {"label": "Customer", "definition": "A person or organization that buys.",
     "iri": "schema:Customer"},
    {"label": "Order", "definition": "An order for goods or services.",
     "iri": "schema:Order"},
    {"label": "Invoice", "definition": "A request for payment.",
     "iri": "schema:Invoice"},
    {"label": "Payment", "definition": "A payment that settles an obligation.",
     "iri": "schema:Payment"},
    {"label": "Product", "definition": "A thing offered for sale.",
     "iri": "schema:Product"},
    {"label": "Employee", "definition": "A person employed by an organization.",
     "iri": "schema:Employee"},
    {"label": "PostalAddress", "definition": "A physical mailing address.",
     "iri": "schema:PostalAddress"},
]

# Reference predicates schema.org already names.
SCHEMA_PREDICATES = [
    ("customer", "places", "Order"),
    ("Order", "orderedItem", "Product"),
    ("Invoice", "isSettledBy", "Payment"),
    ("Person", "worksFor", "Organization"),
]

# Heuristic map from a harvested label to a schema.org type (lowercased).
_CROSSWALK = {
    "customer": "Customer", "client": "Customer", "employee": "Employee",
    "worker": "Employee", "order": "Order", "sales_order": "Order",
    "invoice": "Invoice", "payment": "Payment", "product": "Product",
    "item": "Product", "address": "PostalAddress", "organization": "Organization",
    "company": "Organization", "person": "Person", "supplier": "Organization",
    "vendor": "Organization",
}


def import_reference(store: Store) -> dict:
    """Load the schema.org reference slice as accepted reference concepts."""
    created = 0
    for entry in SCHEMA_ORG:
        before = store.conn.total_changes
        cid = add_concept(store, entry["label"], entry["definition"],
                          domain="reference", source="schema.org")
        if store.conn.total_changes > before:
            store.conn.execute(
                "UPDATE concept SET status='accepted' WHERE concept_id=?", (cid,))
            created += 1
    for subj, pred, obj in SCHEMA_PREDICATES:
        add_predicate(store, pred, subj, obj, evidence="schema.org",
                      source="schema.org")
    store.conn.commit()
    return {"concepts": created, "predicates": len(SCHEMA_PREDICATES)}


def crosswalk_proposals(store: Store) -> list[dict]:
    """Propose exactMatch/closeMatch links from local concepts to schema.org."""
    proposals = []
    local = store.conn.execute(
        """SELECT DISTINCT label FROM type_candidate
           WHERE kind='class' AND (department IS NULL OR department <> 'reference')
           ORDER BY label""").fetchall()
    for row in local:
        label = row["label"]
        target = _CROSSWALK.get(label.strip().lower())
        if target:
            exact = label.strip().lower() == target.lower()
            proposals.append({
                "local": label, "target": f"schema:{target}",
                "relation": "exactMatch" if exact else "closeMatch",
            })
    return proposals

# Knowledge graph layer

## Short answer

An ontology by itself is **not** a knowledge graph. It is the schema.

A knowledge graph is:

```text
ontology (types, relations, constraints)
  + instances (every customer, order, product, shipment)
  + instance relations (this customer placed this order)
  + identity (which records are the same real thing)
  + provenance (where each assertion came from)
```

The Workbench currently produces the **type layer** and exports it. It does not
yet produce or load the instance layer.

## TBox and ABox

| Layer | Contents | Example |
|---|---|---|
| **TBox** | classes, properties, relations, constraints, definitions | `Customer`, `Order`, `Product`, `PLACED`, `CONTAINS` |
| **ABox** | instances and assertions | `customer 42 is a Customer`, `order 1001 placed by customer 42` |

A graph containing only `Customer --subClassOf--> Party` is a **schema graph**.
It is useful, but it is not what most buyers mean by “our knowledge graph.”

## What buyers usually mean

“We need a knowledge graph” usually means one of these:

1. **A 360 view** — one customer/product/supplier entity across systems.
2. **A networked view** — orders, shipments, suppliers, assets, dependencies.
3. **AI grounding** — typed entities and relations for retrieval/agents.
4. **Search and analytics** — traverse relations, not just rows.
5. **Lineage** — data, models, and reports connected to sources.
6. **Fraud or risk** — paths and communities across entities.
7. **A semantic layer** — shared definitions over many databases.

Only the last one is close to an ontology-only deliverable. The rest need
instances and identity.

## What a loaded graph looks like

Neo4j property graph:

```cypher
(:Customer {id: "atlas:customer:42", name: "Acme"})
  -[:PLACED]->
(:Order {id: "atlas:sales_order:1001", amount: 12500.00})
  -[:CONTAINS]->
(:Product {id: "atlas:product:7", sku: "AGG-40"})
```

Stardog / RDF:

```turtle
<https://example/atlas/customer/42> a :Customer ;
    :name "Acme" .

<https://example/atlas/order/1001> a :Order ;
    :placedBy <https://example/atlas/customer/42> ;
    :contains <https://example/atlas/product/7> .
```

The ontology defines `Customer`, `Order`, `Product`, `placedBy`, and `contains`.
The graph adds the rows and the edges between them.

## Neo4j versus Stardog

| Question | Neo4j (property graph) | Stardog (RDF) |
|---|---|---|
| Native model | nodes, labels, relationships, properties | triples, IRIs, named graphs |
| Best for | application traversals, 360 views, path queries | standards, OWL/SHACL, SPARQL, data integration |
| Schema | labels + relationship types + constraints | TBox + SHACL + SPARQL |
| Reasoning | not native | native OWL reasoning |
| Load shape | CSV + `LOAD CSV` or admin import | Turtle/N-Triples + `stardog data add` |
| Identity | application-managed IDs | IRIs |
| Trade-off | simpler for apps; weaker formal semantics | stronger semantics; more modeling discipline |

Choose by the consumer, not by fashion. If the application team lives in Cypher,
Neo4j. If the governance team needs OWL/SHACL/SPARQL, Stardog.

## What Ledbetter should generate

The right output is a **projection**, not a second ontology:

```yaml
source: atlas.db
target: neo4j
id_pattern: "{system}:{table}:{pk}"

nodes:
  customer:
    class: Customer
    id: cust_id
    properties: [cust_nm, cust_type, email]
  sales_order:
    class: Order
    id: order_id
    properties: [order_date, amount]

edges:
  placed:
    from: sales_order.customer_id
    to: customer.cust_id
    type: PLACED
  contains:
    from: sales_order_line.order_id
    to: sales_order.order_id
    type: CONTAINS
```

Generated artifacts:

```text
graph/nodes.csv
graph/edges.csv
graph/schema.cypher          # labels, constraints, indexes
graph/load.cypher            # LOAD CSV
graph/data.ttl               # RDF ABox
graph/schema.ttl             # TBox
graph/shapes.ttl             # SHACL
graph/load-stardog.sh
graph/validation.md          # counts, orphans, duplicates, null IDs
```

The Workbench does not have to become a graph database. It has to generate a
defensible graph and a loader.

## The hard parts

1. **Identity.** `customer 42` in the ERP and `C-0042` in CRM may be the same
   company. Deterministic keys first; alias/crosswalk tables second; fuzzy
   matching last, with review.
2. **Composite keys.** Hash or concatenate deterministically; document the
   pattern.
3. **Cardinality and nulls.** A missing FK is not a missing node; record it.
4. **Multi-valued attributes.** Normalize or serialize; do not hide the choice.
5. **PII.** Email, phone, address, and free text need policy before loading.
6. **Volume.** 191k rows is easy; billions need partitioning and incremental
   loads.
7. **Freshness.** A one-time load is a snapshot. Production needs incremental
   updates, deletes, and reconciliation.
8. **Lineage.** Every node and edge should carry source, row key, and run ID.
9. **Validation.** Orphan edges, duplicate IDs, type mismatches, and count
   reconciliation.
10. **Access.** A department graph is not the enterprise graph.

## How big a lift

For **one deterministic source and one domain** (Atlas customer/order/product):

- projection spec: 2–4 days;
- row-to-node/edge generator: 1–2 weeks;
- Neo4j CSV/Cypher and RDF ABox: 1–2 weeks;
- validation and demo: 3–5 days;
- **credible prototype: 3–5 weeks.**

For **multi-source identity and production**:

- crosswalk and entity resolution: 4–8 weeks;
- incremental/CDC and deletes: 4–8 weeks;
- security, PII, access, and audit: 4–8 weeks;
- scale and operations: months;
- **production: 3–6 months with a small team**, not a weekend.

The first version should be one source, one domain, deterministic keys, batch
load, explicit validation. Do not start with fuzzy matching across six systems.

## Why this matters commercially

A customer who says “we need a knowledge graph” usually needs:

- the ontology, so the graph has meaning;
- the instances, so the graph has their business;
- identity, so the graph is not six disconnected copies;
- a loader, so it stands up;
- freshness, so it stays true;
- access, so it is safe.

Ledbetter can own the first, generate the second and fourth, and expose where
the third and fifth are unresolved. That is a credible downstream layer without
becoming a graph database company.

## Current boundary

Built today:

- ontology extraction and governance;
- standards exports: SKOS, RDFS, OWL, RDF/XML, N-Triples, SHACL, Cypher, SQLite,
  JSON-LD;
- domain/system/department scopes;
- provenance and loss reports.

Not built today:

- row-to-instance projection;
- entity resolution;
- Neo4j/Stardog loaders;
- incremental synchronization;
- instance validation at scale.

The next increment is a `projection.yaml` plus a **single-source** `lb graph`
command (not implemented yet) that writes nodes/edges and RDF, with a validation report. That is the
smallest honest step from ontology to knowledge graph.

## What you get today

Two artifacts, both generated from the register, both carrying only observed
facts:

| Artifact | Contents | Load with |
|---|---|---|
| `ontology-candidate.ttl` (and `rdfs.ttl`, `skos.ttl`) | TBox: classes, subclass, properties, keys, cardinality; ABox: `owl:NamedIndividual` per row and an object-property triple per instance edge | `riot`, Jena, Stardog, GraphDB, rdflib — anything that reads Turtle |
| `graph.cypher` | `MERGE` statements for `OntologyClass`/`OntologyRelation` and for every individual (`:Individual:<Concept>`) with a `lb_id` constraint, plus one `MERGE (a)-[:<PRED>]->(b)` per instance edge | `cypher-shell -f graph.cypher` (Neo4j), or any Cypher-compatible store |
| `graph.nt`, `jsonld.json`, `ontology-*.rdf` | the same RDF in other serializations | any RDF loader |

Build the graph from the terminal:

```powershell
lb --db studio.db instances        # populate individuals, then link them
lb --db studio.db export --out dist
```

Instance edges come from the sample CSVs: a row that carries a foreign-key value
gets an edge to the row it names, and **only when both rows exist**. Edges are
rebuilt on every link run, never appended, so a graph never accumulates stale
links.

```powershell
# Neo4j
Get-Content dist\graph.cypher | cypher-shell -u neo4j -p <password>

# any RDF store
riot --output=TTL dist\ontology-candidate.ttl
```

Verify before loading: `lb validate --shapes dist/shapes.ttl --data
dist/ontology-candidate.ttl`. The shapes cover the class contract; candidate
column constraints are warnings, not assertions.

## What it is not

- Not a reasoning graph. The export is facts plus a schema; no entailment is
  materialized beyond what OWL-RL produces at load time.
- Not entity-resolved. Two rows with different keys stay two nodes; deciding they
  are the same person is record linkage, out of scope.
- Not a live sync. It is a projection of a register at a point in time.


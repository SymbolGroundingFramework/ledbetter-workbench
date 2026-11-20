# Ontology concepts

This page explains the ideas behind the Workbench, why a business should care,
and what the product actually produces for each.

## What is an ontology?

An ontology is the **type layer** of a domain: the classes, properties,
relations, constraints, and definitions that say what kinds of things exist and
how they may be connected.

It is not the data. It is the vocabulary and rules the data uses.

```text
Ontology:  Customer, Order, Product, placedBy, contains
Data:      customer 42, order 1001, product 7
```

An ontology can be informal (a glossary and a schema), formal (OWL axioms), or
somewhere between.

## Taxonomy, ontology, knowledge graph, catalog

| Thing | What it is | What it is not |
|---|---|---|
| **Glossary** | terms and definitions | relations, constraints, instances |
| **Taxonomy** | a hierarchy of concepts | rich relations, axioms, data |
| **Ontology** | classes, properties, relations, constraints, definitions | the instances |
| **Knowledge graph** | ontology plus instances and their relations | only the schema |
| **Data catalog** | metadata about datasets and owners | the type layer itself |
| **Semantic layer** | shared meaning over systems | necessarily a graph database |

These are often sold as one thing. They are not.

## TBox and ABox

| Layer | Name | Contents |
|---|---|---|
| **TBox** | terminological | classes, properties, relations, constraints |
| **ABox** | assertional | instances, facts, links between instances |

The Workbench currently produces the **TBox**. A graph with only `Customer` and
`Order` classes is an ontology graph, not a knowledge graph. A knowledge graph
also contains `customer 42` and `order 1001`.

## Core terms

**Class** — a kind of thing: `Customer`, `Order`, `Tunnel`, `Bridge`.
**Instance** — a specific thing: customer 42, order 1001.
**Property** — an attribute: `customer_name`, `order_date`.
**Relation** — a link between things: `placedBy`, `contains`, `reportsTo`.
**Constraint** — a rule: a key, a cardinality, an allowed value set.
**Value set** — the permitted values: `status ∈ {prospect, active, churned}`.
**Definition** — the business meaning, with a holder and a date.
**Namespace / IRI** — the global identifier for a class or property.
**Provenance** — where a claim came from: source, locator, exact quote.

## Standards

| Standard | What it is for | What it cannot do |
|---|---|---|
| **RDF** | subject–predicate–object triples | enforce business rules by itself |
| **RDFS** | classes, properties, labels, domain/range | expressive axioms |
| **OWL** | richer axioms and inference | validate instance data by itself |
| **SKOS** | concepts, labels, broader/narrower, mapping | formal class axioms |
| **SHACL** | validate a data graph against shapes | infer new knowledge |
| **SPARQL** | query RDF | model the domain |
| **Cypher** | query a property graph | express OWL semantics |
| **JSON-LD** | JSON representation of RDF | add semantics by itself |

The Workbench exports these formats. It does not run an OWL reasoner or a
SPARQL endpoint.

## What “ontology recovery” means

Ontology recovery is the work of **finding the ontology a company already has**
and turning it into an explicit, evidenced candidate register.

The ontology is implicit in:

- DDL: tables, columns, keys, constraints, comments;
- dbt: model and column descriptions, tests;
- documents: definitions, scope, policy, exceptions;
- email: dated decisions and disagreements;
- tickets: issues, resolutions, naming conflicts;
- code: classes, enums, docstrings, comments, stored procedures;
- glossaries and catalogs: approved terms and aliases.

Recovery is:

1. **Discovery** — what files exist, what kind they are, what is missing.
2. **Extraction** — classes, properties, relations, constraints, definitions.
3. **Reconciliation** — the same term in different places; conflicts.
4. **Review** — a named person accepts, rejects, splits, or defers.
5. **Projection** — export to standards with a declared loss report.

It is not “the AI reads everything and produces a perfect ontology.” It is a
deterministic pipeline with evidence, plus optional LLM proposals that must
quote the source.

## Why a business should care

| Pain | What recovery changes |
|---|---|
| “Every team defines customer differently.” | Conflicts become visible, scoped, and reviewable. |
| “The catalog is stale.” | The register is tied to actual schemas and documents. |
| “We cannot start the platform until we know our ontology.” | A evidence pack shortens the discovery phase. |
| “The AI answers are ungrounded.” | Typed terms and relations give retrieval context. |
| “We do not know what we do not know.” | Coverage and gap reports make missing sources explicit. |
| “An auditor asks why this term is authoritative.” | Source, locator, quote, standing, and review events. |

## What the Workbench produces

### Analysis outputs

| File | Contents |
|---|---|
| `register.yaml` / `register.json` | candidates, evidence, definitions, standings, conflicts |
| `coverage.md` | what was parsed, what was skipped, what is missing |
| `gap-report.md` | declared holes and unparsed formats |
| `profile.md` / `profile.json` | row counts, keys, nulls, distinct values |
| `lexicon.md` / `lexicon.json` | dictionary links, private entries, ghosts |
| `systems.md` / `systems.json` | system/department scopes and cross-scope proposals |
| `run.json` | run metadata and counts |
| `provenance.json` | source and span audit |

### Standard exports

| File | Format | What it contains |
|---|---|---|
| `skos.ttl` | SKOS Turtle | concepts, labels, broader/narrower, mappings |
| `rdfs.ttl` | RDFS Turtle | classes, properties, labels, domain/range |
| `ontology-candidate.ttl` | OWL Turtle | candidate classes and relations |
| `ontology-accepted.ttl` | OWL Turtle | accepted classes and relations |
| `ontology-candidate.rdf` | RDF/XML | candidate ontology |
| `ontology-accepted.rdf` | RDF/XML | accepted ontology |
| `graph.nt` | N-Triples | line-oriented RDF |
| `shapes.ttl` | SHACL Turtle | metadata shapes for classes and labels |
| `graph.cypher` | Cypher | **type graph only**: class and relation nodes, not instances |
| `ontology.db` | SQLite | typed store projection |
| `jsonld.json` | JSON-LD | RDF in JSON |
| `review.csv` / `review.xlsx` | CSV/XLSX | review pack |
| `loss-report.md` | Markdown | what the projection drops |
| `conformance-report.md` / `.json` | Markdown/JSON | validation results |
| `export-manifest.json` | JSON | formats, counts, timestamp |

`graph.cypher` is not an instance loader. It creates `OntologyClass` and
`OntologyRelation` nodes. Loading customers and orders is a separate projection
layer, not yet built.

### Where to find them in the UI

- **Settings** → Export output folder (admin).
- **Export & Conformance** → run the projection.
- **Files** → click any artifact.

The API path is `/export/file/<name>`.

## Which output should I use?

| Need | Use |
|---|---|
| Business glossary / taxonomy | SKOS |
| Simple class/property model | RDFS |
| Formal axioms for a reasoner | OWL |
| Validate metadata conformance | SHACL |
| Neo4j type graph | Cypher |
| RDF ingestion | Turtle / N-Triples / RDF-XML |
| Spreadsheet review | XLSX / CSV |
| Audit of what was dropped | loss report |

## Common misconceptions

- **“OWL is a database.”** No. It is a language; a reasoner or triplestore uses it.
- **“SHACL proves the data is true.”** No. It proves conformance to shapes.
- **“Cypher is RDF.”** No. It is a property-graph query language.
- **“The ontology is the knowledge graph.”** No. The graph needs instances.
- **“Recovery is generation.”** No. It finds and reconciles what exists; it does
  not invent a domain from nothing.
- **“Accepted means true.”** It means a named reviewer accepted it under the
  recorded scope and evidence.

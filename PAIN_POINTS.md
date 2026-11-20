# Pain points and fit

## The honest answer

Customers of an operational ontology platform — or buyers about to become one —
will **not** automatically see this product as solving their problem.

They will recognize it when three things are true:

1. the pain is named in their language, not ontology language;
2. the output is a deliverable their program can use;
3. the tool is positioned upstream of the platform, not as a replacement.

A local, file-in workbench looks unremarkable until it produces a conflict
register, a coverage report, and an export pack from the artifacts the platform
team is still asking them to explain.

## Who feels this pain

| Buyer | Moment | What they feel |
|---|---|---|
| Pre-platform evaluation | “What ontology do we already have?” | The discovery phase is unbudgeted, slow, and externally led |
| Platform program, stalled | Modeling backlog | SMEs are re-explaining terms that already exist in DDL, docs, email, and tickets |
| Regulated / air-gapped | No connectors allowed | The platform cannot see the sources; the team still needs the model |
| M&A / sister companies | Two ontologies | Every unit calls customer, project, and cost code something different |
| AI / GraphRAG team | “The model has no context” | Retrieval returns text but not typed entities, relations, or authority |
| Data governance | Catalog drift | The glossary says one thing; the schemas and code say another |

## Pain → what the Workbench does

| Pain | What it does | What the customer gets |
|---|---|---|
| “We don’t know what our terms mean.” | Extracts definitions from DDL comments, Markdown, email, code, and tickets with source, locator, and quote | A candidate register where every claim can be traced |
| “Every department defines customer differently.” | Keeps conflicting definitions side by side; six rulings; scope partitions | An open conflict list, not a false consensus |
| “Each business unit has its own ontology.” | Namespaces systems and departments; proposes cross-scope links | A map of what is local, what is shared, and what is only a proposal |
| “The model is a slide.” | Records evidence and review events per candidate | A defensible artifact, not a deck |
| “Our catalog is stale.” | Reads schemas, dbt, documents, email, code, and glossaries | Gaps where the catalog and the artifacts disagree |
| “We can’t connect the sources.” | File-in only; no credentials; local processing | A corpus that never leaves the machine |
| “We need to feed a graph or platform.” | Exports SKOS, RDFS, OWL, RDF/XML, N-Triples, SHACL, Cypher, SQLite, JSON-LD | An import-ready bundle with a declared-loss report |
| “Our AI has no typed context.” | Produces a type layer with definitions, relations, and provenance | Context a GraphRAG or agent pipeline can consume |
| “We don’t know what we don’t know.” | Coverage and gap reports by source and domain | An explicit list of missing files and unparsed formats |

## What it does not solve

- Live connectors, CDC, or ETL scheduling.
- A graph runtime, query service, or application builder.
- Instance data movement by default.
- Entity resolution across source systems: deciding that two **records** are one
  entity. Matching two **names** for one concept is built, as a reviewed
  proposal; matching two rows is not, because no rows are read.
- OWL reasoning or SHACL instance validation.
- Enterprise SSO, multi-tenant hosting, or platform-scale operations.

If the buyer’s only question is “can it replace the platform?”, the answer is no.
If the question is “can it shorten the discovery and modeling phase, and give us
evidence we can defend?”, the answer is yes.

## Why the value is not intuitively obvious

- Platform buyers expect a platform; a laptop tool can look like a prototype.
- Procurement adds a vendor even when the tool is upstream.
- “Ontology” is an overloaded word; the buyer may mean taxonomy, catalog, graph
  schema, or AI context.
- The output is a register, not a running application; it needs a champion who
  will use it.
- The pain is often owned by a modeling team, while the budget sits with a
  platform program.

## How to make it obvious

Lead with a **deliverable**, not a capability:

> “In 30 days, from your existing exports, we will produce the ontology
> candidate register, the definition-conflict list, the coverage/gap report, and
> an import-ready standards bundle for your platform team.”

A pilot should answer one business question, on one corpus, with one review
group. Suggested measures:

- terms with a verbatim source quote;
- open conflicts found before modeling;
- SME hours avoided re-explaining existing definitions;
- formats the downstream team can actually import;
- unresolved gaps made explicit.

## Fit checklist

**Good fit**

- A platform or graph program is starting, stalled, or being re-scoped.
- The sources are files: DDL, dbt, docs, email, tickets, code, glossaries.
- Multiple units or departments disagree about terms.
- The customer cannot connect sources or send them to a vendor.
- A modeling team needs evidence before it builds.

**Poor fit**

- The customer wants connectors, a runtime, or apps.
- The ontology is already modeled and governed.
- There is no internal owner for the register.
- The buyer will only accept a platform vendor.
- The corpus is unreadable scans with no text layer.

## Discovery questions

1. What ontology does the platform team think you have?
2. Where is it written down: schemas, docs, email, code, tickets?
3. Which terms already conflict, and who owns the definition?
4. Which units or departments are separate ontologies?
5. What must the downstream team import: RDF, SHACL, Cypher, or a spreadsheet?
6. What can leave the environment, and what cannot?
7. Who will review candidates, and how many hours per week?
8. What would make the pilot a failure?

## Positioning rule

Do not sell it as a platform replacement. Sell it as the **pre-platform
evidence and governance layer**:

> “Your platform team starts where our output ends.”

That sentence is intuitive to a program lead. A feature list is not.

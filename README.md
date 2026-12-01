# Ledbetter Workbench

**A local-first ontology workbench. Files in, model out.**

Part of the [Symbol Grounding Framework](https://github.com/SymbolGroundingFramework). The workbench supplies the **ontology** — the authority a knowledge graph consults when it reasons — recovered from the files a company already has rather than modelled from scratch.

Your business already has an ontology. It is scattered across database schemas,
application code, tickets, emails, and documents. Ledbetter reads those files,
reconstructs the ontology as **evidence-backed candidates**, and gives you a
place to review, govern, validate, and export it.

No database connection. No telemetry. Nothing leaves the machine.

![Match review](docs/images/match-review.png)

---

## Status

**Working tool, not a design document.** Version 0.2.0. Over 500 tests, a runnable
CLI and local web UI, and a demo corpus covering three company shapes.

| Capability | State |
|---|---|
| Harvest: DDL, code (22 languages), stored procedures, docs, tickets, emails, ETL, SQL | Built |
| Claim register with verified quotations and captured revisions | Built |
| Domain inference; domain as a hard boundary for matching | Built |
| Match review with green / yellow / red triage and written reasons | Built |
| Ontology registry: concepts, predicates, rules — review, version, curate | Built |
| Taxonomy: is-a hierarchy, transitive closure, cycle detection | Built |
| Ontology lint: tautology, univocity, class-vs-instance, orphan, cycles, unsatisfiable classes | Built |
| Guardrails: accepted rules compiled to SHACL and validated | Built |
| Instances: typed individuals, and the graph between them (OWL assertions, Cypher `MERGE`s) | Built |
| Ontology lint, including logical contradiction checking | Built |
| Semantic benchmark (`lb benchmark`) with six checked cases | Built |
| Model setup with a status panel and a bounded connection test | Built |
| Workspaces: which corpus is loaded, with a scoped Sources page | Built |
| Exports: SKOS, OWL, RDFS, SHACL, JSON-LD, RDF/XML, N-Triples, Cypher, SQLite, CSV, XLSX, PROV-O | Built |
| Competency questions with coverage checking | Built |
| UMS descriptor handshake (SGF tabular lane) | Built |
| Conglomerate: org tree, cross-unit comparison, rollups, synonym matching | Built |
| Entity resolution on records | **Out of scope** (a different problem) |
| Performance at 100k+ files | **Untested** |

## The idea that makes it different

Two layers, never conflated:

```
Layer 3  Business relationships & rules   (Customer places Order; an order ships only if settled)
            ↑ inferred from, evidenced by
Layer 2  Structural constraints           (foreign keys, CHECKs, NOT NULL, enums)
            ↑ extracted from
Layer 1  Raw artifacts                    (DDL, code, docs, tickets, emails)
```

A foreign key is **not** an ontology relationship. It is evidence for one. A
CHECK constraint is not a business rule; it is a fragment. The workbench keeps
these apart, and every candidate cites the file, line, and quote it came from.

## Quick start

**Prerequisites:** Python 3.12, pip, and **a model connection**. The ontology work
— concepts, named relationships, taxonomy, mereology, prose rules — is done by a
language model. Two ways to connect one:

- **OpenRouter** (cloud): needs an API key, and gives the most capable models.
- **Ollama** (local): **no key**, but slower and less capable than the best hosted
  models.

A model *key* is optional; a model is not. Without any model the workbench still
runs and extracts structure — tables, keys, checks, code shapes — but it produces
**no ontology**, and it says so plainly.

Full walkthrough: [QUICKSTART.md](QUICKSTART.md).

```bash
# Windows (PowerShell): py -3.12 -m venv .venv; .\.venv\Scripts\Activate.ps1
python3.12 -m venv .venv && source .venv/bin/activate
python -m pip install -e .          # add ".[dev]" to run the tests

lb --version                        # lb 0.2.0
```

The runtime dependencies (FastAPI, uvicorn, Jinja2, PyYAML, sqlglot, rdflib,
pyshacl, openpyxl, markdown, python-multipart, pydantic) are resolved by pip;
[QUICKSTART.md](QUICKSTART.md) lists what each one is for.

```bash
# structure only: no model calls, no cost. This is not the ontology;
# section "Connect a model" is required for concepts and relationships.
lb --db demo/studio.db init
lb --db demo/studio.db ingest demo_corpus/complex
lb --db demo/studio.db discover --out demo/out --no-llm
lb --db demo/studio.db report --out demo/out
lb --db demo/studio.db promote       # candidates -> the ontology you review
lb --db demo/studio.db instances     # observed individuals and their links
lb --db demo/studio.db export --out demo/dist

# second pass, with the semantic layer (needs a key; see QUICKSTART.md):
#   setx OPENROUTER_KEY "sk-or-v1-..."   then open a new shell
lb --db demo/studio.db discover --out demo/out
```


Open **http://127.0.0.1:8765/welcome** for the orientation, or `/demo` for a
five-minute walkthrough. The demo corpora are in `demo_corpus/`:

| Corpus | What it demonstrates |
|---|---|
| `easy` | smoke test, three tables |
| `complex` | the realistic single company (Atlas) |
| `conglomerate` | a nested group (Helvica): parent, children, grandchild |
| `multi_unit` | six sibling business units |
| `oltp` | 24.8k rows across ordering, inventory, estimating |
| `prose_lane` | documents written to exercise meaning extraction |

All names are fictitious.

## Measured, not asserted

`lb evaluate` compares a run with a hand-curated gold ontology and reports
precision and recall per category. Two lanes are measured, because they are
different tools:

| Corpus | Lane | Concepts P / R | Relations P / R | Taxonomy P / R |
|---|---|---|---|---|
| `easy` | deterministic | **1.00 / 1.00** | **1.00 / 1.00** | n/a |
| `conglomerate` | deterministic | **1.00 / 1.00** | **1.00 / 1.00** | proposed **1.00**, asserted 0.00 |
| `benchmarks/hostile` | deterministic | **0.00 / 0.00** | **0.00 / 0.00** | **0.00 / 0.00** |
| `benchmarks/hostile` | model | **1.00 / 1.00** | 0.40 / **1.00** | **1.00 / 1.00** |

The hostile corpus is paraphrase-heavy prose with no DDL: "vendors are also
called suppliers", "depots are a kind of facility", "a refund reverses a payment".
**The deterministic lane finds nothing there; the model lane finds all eight
concepts and the taxonomy without mistakes.** Relations are all found, with noise
from definitional phrasing — which is why that precision is 0.40.

Honest notes: taxonomy is *proposed* 1.00 but *asserted* 0.00 on `conglomerate`,
because `subsidiary` is not a known kind and the extractor will not assert a
hierarchy against an unknown term. Model numbers were measured once, against the
configured model, and are a measurement rather than a guarantee.

## Honest limits

- **The analysis is LLM-driven.** The deterministic layer parses, blocks,
  verifies quotations, and enforces provenance; the model supplies meaning
  (definitions, named relationships, prose rules, taxonomy, domains). Without a
  key, the workbench still runs — it just produces the structural layer and says
  so, rather than pretending.
  Named relationships, prose rules, and definitions come from a model. They are
  proposals with quotations until a reviewer accepts them.
- **Quotations are verified; interpretations are not.** We check that a quote
  exists in the source. We do not check that the model's reading is correct —
  that is what the review flow is for.
- **Corroboration needs both sides.** A rule is only corroborated when it is
  stated in prose *and* enforced in schema or code. Thin prose yields thin
  corroboration.
- **Taxonomy depth depends on the data.** The layer is correct; a flat corpus
  yields a flat hierarchy.
- **Entity resolution is out of scope.** Deciding two records are the same person
  is record linkage, not ontology.
- **Performance** is verified to roughly 25k rows, not to enterprise scale.

## Documentation

Start with [QUICKSTART.md](QUICKSTART.md) (install and first run), then
[CAPABILITIES.md](CAPABILITIES.md) (what it does today, page by page),
then [METHOD.md](METHOD.md) (how it reasons),
[CLI_REFERENCE.md](CLI_REFERENCE.md) (every command),
[TROUBLESHOOTING.md](TROUBLESHOOTING.md) (when a run misbehaves),
[ARCHITECTURE.md](ARCHITECTURE.md),
and the in-app docs at `/docs` (including the
[charter](CHARTER.md), [roadmap](ROADMAP.md), and white papers).

## Tests

```bash
python -m pip install -e ".[dev]"
python -m pytest tests -q
```

The suite covers extraction, matching, the ontology registry, taxonomy, lint,
guardrails, instances and knowledge-graph exports, methodology, workspaces, the
CLI, and the HTTP layer — plus an end-to-end reviewer journey and a
returning-reviewer restart.

## License

Apache-2.0. See [LICENSE](LICENSE).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Issues and pull requests are welcome;
please keep the evidence discipline — every claim should cite its source.

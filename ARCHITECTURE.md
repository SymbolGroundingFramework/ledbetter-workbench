# Architecture: one engine, two entry points

## Decision

The Workbench is **CLI-first**. The web UI is a front end over the same engine.

There are not two implementations. There is one set of Python modules, one
SQLite store, and one set of outputs.

```text
lb ingest ─┐
lb discover├─→ pipeline / parsers / extractors / store ─→ SQLite
lb profile ┤                                             ├→ out/
lb lexicon ┤                                             └→ dist/
lb export ─┘
             ▲
             │ same functions
       FastAPI web UI
       Start analysis → analysis_job → pipeline
```

## The ontology layers

The engine does not stop at candidates. Once extraction produces a register, the
ontology is a set of layers, each owned by one module, each with its own page:

```text
TBox  concepts (ontology.py)          typed entity / event / role / value
      predicates (ontology.py)        subject → named verb → object
      taxonomy (taxonomy.py)          is-a only: closure, cycles, negated is-a
      rules (ontology.py, procs.py)   cardinality / conditional / derivation / …
      lint (lint.py)                  anti-patterns: tautology, univocity, orphan
      codesystems.py                  external vocabularies anchored to columns

ABox  instances (instances.py)        typed individuals plus edges
      guardrails.py                   SHACL compile + validation over the ABox

Meta  methodology.py                  Ontology 101 stages + competency questions
      calibration.py                  model confidence vs. reviewer agreement
      corroboration (ontology.py)     rules stated in prose and enforced in code
      workspaces.py                   which corpus is loaded
```

Two rules hold across all of them:

1. **A lower layer never asserts an upper-layer claim.** A foreign key is
   structural evidence, not a relationship; a CHECK is a fragment, not a rule.
2. **Every layer can be read on its own.** The exports in `exporters.py` carry
   each layer separately (`skos:broader`, `rdfs:subClassOf`, `owl:NamedIndividual`,
   `sh:in`), so a consumer can take the hierarchy without the instances.

## What belongs where

| Layer | Owns |
|---|---|
| **CLI / library** | ingestion, parsing, extraction, conflicts, domains, profiling, lexicon, exports, validation |
| **Web UI** | folder selection, start/pause visibility, progress, review, rulings, evidence browsing, downloads |
| **SQLite store** | candidates, evidence, review events, jobs, exports metadata |
| **Files** | corpus in, register/reports/exports out |

The UI never reimplements extraction. It calls `run_ingest`, `run_discover`,
`write_reports`, and the exporters.

## Why CLI-first

- **Testable** without a browser.
- **Scriptable** for CI, scheduled runs, and batch corpora.
- **Air-gapped** — no server required.
- **Composable** — `lb ingest | lb discover | lb report` can be wrapped by a job
  scheduler.
- **Debuggable** — a failed parse produces a command and a stack trace, not a
  spinner.
- **Portable** — the same exe exposes `lb` subcommands and `lb serve`.

## Why a web front end

- Folder browsing on the server machine.
- Visible start/progress/cancel for long runs.
- Evidence panes, conflict rulings, bulk review.
- Export and bundle downloads.
- A reviewer who will not use a terminal.

## Boundary rules

1. The UI may call the engine; it may not own a second parser.
2. A feature is not “in the product” if it only exists in a chat or a document.
3. Every UI action maps to a CLI operation or a store transaction.
4. Long jobs are records, not browser requests.
5. The CLI remains sufficient to produce every artifact the UI can produce.

## Current status

- CLI commands: `init`, `ingest`, `discover`, `profile`, `lexicon`, `similar`,
  `systems`, `report`, `export`, `validate`, `bundle`, `demo`, `serve`, `start`,
  `diff`, `ci`, `align`, `review`, `reconcile`, `user`, `privacy`, `domains`,
  `semantics`, `glossary`, `conflicts`, `model`.
- Web: Sources, Match review, Ontology, concept detail, Taxonomy, Rules,
  Guardrails, Instances, Vocabulary, Code systems, Query, Compare units,
  Compare tables, Business units, Rollups, Lineage, Provenance, Domains,
  Calibration, Questions, Conflicts, Workspaces, Docs, Export, Settings.
- Background job runner calls the same engine functions.
- The model is the default analysis path when a key resolves; `--no-llm` runs
  the deterministic layer alone and says so.

## Not decided

- A public HTTP API separate from the UI.
- A hosted multi-tenant service.
- A plugin process boundary.
- A message queue or distributed workers.

Those are future architecture, not current claims.

# Command reference

`lb` is the command line. The global `--db` flag comes **before** the subcommand,
and selects the workspace store (SQLite). If omitted it is `studio.db` in the
current directory.

```bash
lb [--db PATH] <command> [options]
```

## The core path

| Command | What it does | Example |
|---|---|---|
| `init` | Create an empty workspace store | `lb --db demo/studio.db init` |
| `ingest <folder>` | Register files (hash, kind, size) without parsing | `lb --db demo/studio.db ingest demo_corpus/complex` |
| `discover` | Parse, classify, extract candidates, detect conflicts, infer domains | `lb --db demo/studio.db discover --out demo/dist` |
| `promote` | Turn inferred candidates into concepts, predicates, and rules | `lb --db demo/studio.db promote` (`--json` for counts) |
| `report` | Write coverage and gap reports | `lb --db demo/studio.db report --out demo/dist` |

`discover` uses the model when `OPENROUTER_KEY` resolves; pass `--no-llm` for the
deterministic-only run, which is faster and produces the structural layer only.
Useful flags: `--llm-max-calls N`, `--llm-timeout S`, `--llm-model NAME`,
`--strict` (exit 2 on a provenance violation), `--json` (counts only).

## The model

| Command | What it does |
|---|---|
| `model status` | print the effective provider, model, and where the key came from; exit 1 when not configured |
| `model test` | make one small call and report the source, latency, and reply; exit 1 on failure |

## Checking the semantics

| Command | What it does |
|---|---|
| `benchmark` | run the semantic benchmark over `benchmarks/semantic/`: conflict pairs, identifier variants, abstention, instruction-as-data, and quote grounding. Exits 1 on any failed case. |

## Reading the result

| Command | What it does |
|---|---|
| `conflicts` | List definition conflicts |
| `domains` | List inferred domains |
| `similar` | Propose identifier-variant pairs without merging |
| `semantics` | Column-semantics proposals |
| `reconcile` | Reconciliation queue and bulk decisions |
| `lexicon` | Glossary alignment |
| `systems` | Systems and units in the register |
| `profile` | Profile a database file (CSV/SQLite) into data profiles |

## Review and governance

| Command | What it does |
|---|---|
| `review` | Adjudicate a definition conflict (A/B governs, split, supersede, scope-partition, defer) |
| `user` | Local users and roles (`viewer`, `reviewer`, `admin`) |
| `privacy` | Masked corpus scan; opt-in export redaction |
| `validate` | SHACL conformance over instance data (exit 3 on violation) |

## Output

| Command | What it does |
|---|---|
| `export` | SKOS, OWL, RDFS, SHACL, JSON-LD, RDF/XML, N-Triples, Cypher, SQLite, CSV, XLSX, PROV-O — with a declared-loss report |
| `align` | Alignment pack against an adopted profile |
| `diff` | Classify changes between runs (added, removed, renamed, retyped, definition, standing) |
| `ci` | Run `diff` and exit 2 on a configured breach |
| `bundle` | Package the register for handoff |

## Running it

| Command | What it does |
|---|---|
| `serve` | Serve the local web UI |
| `start` | Start the app (`--port`, `--no-open`); the packaged entry point |
| `demo` | Seed or inspect the demo workspace |

## Exit codes

| Code | Meaning |
|---|---|
| 0 | success |
| 2 | provenance violation (`--strict`) or CI breach (`lb ci`) |
| 3 | SHACL conformance violation (`lb validate`) |

## Environment

| Variable | Purpose |
|---|---|
| `OPENROUTER_KEY` | Model access for the semantic layer. Read from the environment only; never written to the store. |

## Where the files land

```
<db>                      the workspace store (SQLite)
<out>/register.yaml       the candidate register
<out>/coverage.md         what was read, what was skipped
<out>/gap-report.md       what the run could not do, and why
<out>/export/             every artifact, plus loss-report.md
```

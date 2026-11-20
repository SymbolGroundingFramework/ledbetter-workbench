# Testing

What is tested, how, and what is deliberately not. Numbers below are from the
0.2.0 suite; run `python -m pytest tests -q` for the current count.

## The layers

| Layer | What it proves | Example files |
|---|---|---|
| **Unit** | a parser, matcher, or rule compiler behaves | `test_parsers.py`, `test_relrules.py`, `test_prose.py` |
| **Registry** | versioning, decisions, kinds, provenance, promotion | `test_ontology.py`, `test_registry_lifecycle.py`, `test_logic.py` |
| **Export** | each projection parses and states what it claims | `test_export.py`, `test_skos.py`, `test_rdfs.py`, `test_owl_axioms.py`, `test_shacl_shapes.py`, `test_metadata.py` |
| **HTTP** | pages render and decisions persist | `test_web.py`, `test_concepts.py`, `test_bulk_review.py` |
| **Journey** | the happy path a reviewer walks, end to end | `test_journey.py` |
| **Edge cases** | odd names, duplicates, malformed files, re-runs | `test_edge_cases.py`, `test_edge_cases_more.py` |
| **Security** | traversal, escaping, archive handling, auth | `test_security_edges.py`, `test_privacy.py`, red-team notes |
| **CLI** | the primary interface, command by command | `test_cli_commands.py` |

## The happy path is a test

`test_journey.py` is the one that matters most for confidence in a release. It
drops four files in a folder, starts analysis through the same HTTP endpoint the
button uses, waits for the job, promotes candidates, checks every reviewer page
renders, accepts a relationship through the bulk action, exports, and downloads
an artifact. It is deterministic: the model is switched off in the store settings.

That test found two real defects the unit tests could not:

- **no concept promotion existed at all** — a fresh register produced predicates
  and rules but zero concepts, so the central page was empty;
- the job-status words differed from what a client would assume (`completed`, not
  `done`).

## Edge cases that are covered

- Empty file, binary file, malformed JSON, ragged CSV → gaps, never crashes.
- Duplicate table names across two files; quoted and unicode identifiers.
- Self-referencing foreign key; composite primary key → multi-property hasKey.
- Re-running `discover` twice → identical row counts; `promote` twice → no
  duplicates.
- A definition stated as "A customer is a party that buys…" reaches the promoted
  concept.
- Empty register: export, reports, lint, taxonomy, calibration, instances,
  synonyms, and corroboration all complete.
- An invalid workspace name, an unknown competency question, and an empty POST
  body are refused, never 500.

## Security checks

- Archive members with `../` are refused (zip-slip).
- A definition containing `<script>` is escaped on every page.
- File routes refuse traversal (`/export/file/../studio.db` → 404).
- Model credentials are never written to the settings file; the key comes from
  the environment.
- Auth: anonymous reads only; mutations require reviewer/admin; the batch
  decision endpoint verifies its target exists.

## The packaged binary

The one-folder build is exercised as a smoke path before a release:

```
lb --db T/studio.db init
lb --db T/studio.db ingest CORPUS
lb --db T/studio.db discover --out T/out --no-llm
lb --db T/studio.db promote
lb --db T/studio.db export --out T/dist
lb --db T/studio.db validate --shapes T/dist/shapes.ttl --data T/dist/ontology-candidate.ttl
```

Expect exit 0 through the sequence, 17 artifacts, and `conforms: yes`.

## Coverage

`python -m pytest tests -q --cov=ledbetter --cov-report=term` reports about
**87%** of statements. The engine is well covered (parsers, provenance, rules,
matching, storage all above 90%). The least covered modules are the ones that
talk to the outside world: `cli.py` (driven now by `test_cli_commands.py`),
`start.py` (server bootstrap), and the LLM path in `mine.py`/`llm_extract.py`.

## What is deliberately not tested

- **The model itself.** A test never calls a provider: results would be
  non-deterministic and would cost money. The prompt/response plumbing is tested
  with canned responses; the semantic quality of a model is not a unit test.
- **Real model endpoints.** The connection test is bounded and returns a
  structured failure, but no test asserts a provider's answer.
- **Concurrency under load.** The store sets a 30-second busy timeout so a
  background job and a reviewer decision do not collide; that behavior is
  asserted, but no stress test runs many writers.
- **Very large corpora.** Scale is verified to roughly 25k rows, not millions.
- **Interrupted jobs.** Cancellation exists and is exercised, but no test kills a
  process mid-write.

Those are the next testing investments, in that order.

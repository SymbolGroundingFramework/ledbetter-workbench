# Analysis runs

## The problem

`Ingest & discover` is synchronous today. That is fine for the demo and Atlas;
it is wrong for a corpus that takes an hour or a night.

A credible long run needs:

- visible stages and progress;
- cancellation;
- a restartable record;
- idempotent work;
- changed-file detection;
- an explicit "start over."

## What exists today

- The Sources page has a **Start analysis** button for reviewers/admins.
- The button creates a persisted `analysis_job` row and starts a background thread.
- There is a job page with stage, file count, progress bar, status, and message.
- **Cancel** sets a flag checked between stages.
- **Retry from start** creates a new job; it does not restart inside a parser.
- On process start, any `running` job becomes `interrupted`.
- The old synchronous `/sources/ingest` endpoint still exists for compatibility.
- The LLM is an optional advisor inside discovery. A wrapper fault — missing
  credential, unreachable provider, unexpected exception — is written as a gap
  and the deterministic register still completes. It is never a reason for a
  run to fail.
- A finished run shows **what it produced** on the job page: counts, evidence
  coverage, the LLM outcome, and what moved in the corpus.
- Every run screens the corpus against the previous one and writes
  `out/changes.json` and `out/change-report.md`: files added, changed (same
  path, different hash), and removed. A deleted file stops contributing
  candidates, and a superseded snapshot is marked stale rather than counted.

Not built yet:

- true stage-level restart;
- per-file checkpointing.

Anonymous users see a sign-in action, which is why the button can look absent.

## Stages

**Quick** runs three stages; **Deep** runs seven, so one click produces the whole
package instead of leaving four more buttons for later.

```text
Quick                          Deep
1. ingest    walk, hash        1. ingest
2. discover  candidates        2. discover   (per-file progress)
3. report    register, gaps    3. reconcile  (one whole-corpus LLM request)
                               4. report
                               5. export     SKOS/OWL/RDF/SHACL/Cypher/SQLite/JSON-LD
                               6. kg         schema, mapping, indexes, verify.rq
                               7. validate   SHACL conformance + report
```

**Reconciliation is the slow stage by design.** It sends a digest of the entire
register — every file, every department — in one request and asks the model to
find where different names mean one concept. Expect minutes, not seconds; the
per-file extraction stage is the fast one. Results land on `/reconciliation`
and in `out/reconciliation.md`.

The UI reports the stage it is on, and discovery names the file it is reading:
`discovering 7/38: schema\core.sql`. A conformance fault is reported in the job
message and does not fail the run.

## Restart model

The intended model is **stage-level restart**, not byte-level restart.

- `status`: queued, running, completed, failed, canceled, interrupted.
- `stage`: current stage.
- `job_id`: one row per run.
- On process start, any `running` row becomes `interrupted`.
- **Retry from start** re-runs all stages.
- **Restart from stage** is not implemented yet.
- A stage must be idempotent: ingest uses content hashes; discovery rebuilds
  derived rows; reports overwrite their files.

If a crash happens mid-stage, that stage reruns from its start. That is honest
and much simpler than checkpointing inside a parser.

## Idempotence

- Source identity is `(sha256, uri)`; a changed file becomes a new snapshot and
  the old one is marked stale.
- Rediscovery clears derived data and rebuilds it.
- Reports and exports overwrite their outputs.
- Reviewer decisions are preserved by the existing restore logic.
- Running the same corpus twice must not double rows.

## Changed files

On each scan, compare:

- added: present now, not registered;
- changed: same URI, different SHA-256;
- missing: registered, not present now.

Show the counts before starting. A changed file should not silently reuse its old
parse.

## Start over

"Start over" creates a **new run**, not a destructive database wipe.

- keep prior runs for comparison;
- do not delete accepted decisions;
- allow a clean rebuild only with an explicit "reset workspace" action and a
  typed confirmation.

## Modes

Two modes are enough:

| Mode | What it does | When |
|---|---|---|
| **Quick** | scan, register, parse, extract, report | first look; minutes |
| **Deep** | Quick + profile + lexicon + optional LLM + export + validation | real corpus; longer |

"Very deep" is not a third product. It is Deep with LLM extraction enabled and a
larger corpus. A third button would imply a different architecture when it is
only a configuration.

## UI

```text
Sources
  [folder] [Quick â–¼] [Start analysis]

Run #42 — running
  Stage 4/8: parse
  Files 1,240 / 3,801
  [Cancel]

Run #41 — interrupted
  Stage 6/8: report
  [Continue] [Start over]
```

Poll every 2 seconds; do not use a single long request.

## Effort

- run table + stage runner + progress page: 1–2 weeks;
- cancel and interrupted marking: 2–3 days;
- changed-file report: 2–3 days;
- Quick/Deep mode wiring: 3–5 days;
- true per-file restart inside a parser: 1–2 weeks (not recommended initially).

## Decision

Build the run record and stage runner before adding a third analysis tier. Without
it, the UI is a lie for long corpora. With it, Quick and Deep are just two
policies over the same stages.

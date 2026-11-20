# Troubleshooting

The failures a real run hits, what they mean, and what to do. If something here
is wrong, that is a documentation bug — please open an issue.

## The analysis ran, but the semantic layer is missing

**Symptom:** `discover` finishes in seconds; concepts are table-shaped; no
definitions, named relationships, or prose rules.

**Cause:** no model connection resolved, so only the structural layer ran. That is
a schema profile, not an ontology. It says so
on stdout: `mode deterministic only (no key; the semantic layer is skipped)`.

**Fix:** set the key and re-run. The key is read from the environment, never
stored. `Settings → Analysis model → Test connection` (or `lb model test`) makes
one small call, so you find out before a full analysis does. `lb model status`
prints what is configured and where the key came from.

```powershell
setx OPENROUTER_KEY "sk-or-v1-..."     # then open a new shell
lb --db demo/studio.db discover --out demo/dist
```

## The run hangs with no output

**Fixed in 0.2.0.** Earlier builds gated model work on "an options object exists"
rather than "the model is enabled", so a discover without `--llm` could wait on a
call that could never return.

If you see this on 0.2.0, it is a model call that is genuinely slow. Bound it:

```bash
lb --db demo/studio.db discover --out demo/dist --llm-timeout 60 --llm-max-calls 6
```

Confirm the version with `lb --version`.

## "port already in use"

```powershell
Get-NetTCPConnection -LocalPort 8765 -State Listen |
  ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
```

Or start on another port: `lb start --port 8766`.

## "database is locked"

Two processes are writing the same store. The UI and a CLI command cannot write
at the same time. Stop the server, run the CLI command, then restart the server.
Reads are never the cause.

## A SQL warning about unsupported syntax

**Symptom:** `'END IF' contains unsupported syntax. Falling back...`

**Cause:** `sqlglot` met a dialect form it does not parse (usually PL/SQL inside a
stored procedure). The workbench already falls back to its own parser, so the run
is unaffected. 0.2.0 routes these to the error level, so they no longer print.

## Provisioning fails with "provenance FAIL"

**Symptom:** `provenance FAIL` and, with `--strict`, exit code 2.

**Cause:** a candidate could not produce a source, a locator, and an exact quote.
This is the gate doing its job — an unsupported claim is a gap, not a fact.

**Fix:** nothing. Read the gaps: they name the file and reason. If the gate is
wrong about a specific file, that is a bug worth reporting.

## PDFs, Office files, and images become gaps

Text-PDF is read. Scanned PDF (image-only), `.docx`/`.xlsx` bodies outside the
supported paths, and images become **explicit gaps** rather than silent skips.
Convert to text (or to CSV for tables) and re-ingest. See
[EXTENDING.md](EXTENDING.md) to add a format.

## No concepts appear after ingest

`ingest` only registers files (hash, kind, size). Extraction happens in
`discover`. Run it, then look at `/sources` to confirm the files were classified
as you expect — a `.sql` file with no `CREATE` statements is a document, not a
schema.

## The ontology looks like a table dump

That is the honest signal that the semantic layer did not contribute. Check:

1. Did the run include the model? (see the first section)
2. Is the prose thin? Concepts need definitions and prose to rise above their
   table names.
3. Open a concept: the detail page shows **strong** or **thin** evidence and
   which sources back it.

## "accepted" concepts were never reviewed

The registry distinguishes provenance: open a concept and look for
`human-accepted`, `auto-accepted`, or `unreviewed`. Auto-promoted concepts are
marked so on purpose — "accepted into the register" is not "approved by a person".

## Exports are missing relationships or instances

- Named predicates export as `owl:ObjectProperty` with domain and range.
- Instances export as `owl:NamedIndividual` only when the instance layer is
  populated (`/instances`, or `lb profile`).
- SHACL `sh:in` shapes appear only when an **accepted** allowed-values rule
  exists. Proposed rules do not export as constraints.

## Tests fail after a fresh clone

The Atlas end-to-end test needs `corpus/atlas/atlas.db`, which is generated, not
committed. A session fixture builds it on first run (about a second). If it fails,
run the generator directly:

```bash
python corpus/atlas/tools/generate_atlas.py
```

## Where to look when something is wrong

| Question | Page |
|---|---|
| What files were read, and what was skipped? | `/sources` |
| What did the run admit it could not do? | `<out>/gap-report.md` |
| Why was this candidate proposed? | click the row — quote, file, line |
| Is the ontology sound? | `/lint` |
| Do the rules hold against data? | `/guardrails` |
| Is the model's confidence earned? | `/calibration` |

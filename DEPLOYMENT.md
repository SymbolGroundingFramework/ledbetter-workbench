# Deployment checklist

This is a **local-first, single-host** deployment. It is not a multi-tenant
service. Read this before handing it to a human reviewer.

## Prerequisites

- Windows 11 (tested), or any OS with Python 3.12.
- ~200 MB for a source install; ~110 MB for the packaged one-folder build.
- A corpus folder supplied by the customer. Nothing is fetched.
- **A model connection, required for ontology work:** either `OPENROUTER_KEY` in
  the environment (cloud) or a running Ollama endpoint (local, no key). Without
  one the workbench runs in a degraded, structure-only mode and says so — no
  concepts, relationships, taxonomy, or prose rules.

## Install

From source:

```powershell
cd C:\ledbetter
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

Or build the one-folder binary:

```powershell
.\build_exe.ps1        # produces dist\lb\lb.exe
```

`build_exe.ps1` copies distribution metadata for `owlrl`, `pyshacl`, and
`rdflib`. Without it the frozen build cannot validate shapes: `pyshacl` imports
`owlrl`, which reads its own package metadata at import time.

## First-run sequence

The global `--db` flag comes **before** the subcommand.

```powershell
# the model is the default analysis when a key resolves; the first --no-llm pass
# deliberately skips it so the install is proven without a provider
$env:OPENROUTER_KEY = "sk-or-v1-..."      # or setx for a persistent user env var

lb --db studio.db init
lb --db studio.db ingest C:\corpus\customer
lb --db studio.db discover --out out --strict --no-llm   # first check: no model calls
lb --db studio.db report --out out
# a password is required (8+ characters); pass it by flag or LB_PASSWORD
$env:LB_PASSWORD = "choose-a-strong-one"
lb --db studio.db user add "Dana Reviewer" --role reviewer
lb --db studio.db user add "Sam Admin" --role admin
Remove-Item Env:LB_PASSWORD
```

Air-gapped, or a deliberate **structure-only** mode (no ontology — concepts,
relationships, taxonomy, and prose rules are model work):

```powershell
lb --db studio.db discover --out out --no-llm
```

That runs the structural layer and prints that the semantic layer was skipped.

## Start the UI

```powershell
lb --db studio.db serve --port 8765
```

Binds `127.0.0.1`. Open `http://127.0.0.1:8765/welcome`.

## Security posture — state it plainly

- Binds `127.0.0.1` only; do not expose it to a network without a reverse proxy
  and TLS.
- Passwords are PBKDF2-SHA256; sessions are signed cookies with a persisted
  secret (`.session-secret`, git-ignored).
- Anonymous users can read; writes require a reviewer or admin account.
- The CLI is a trusted admin shell: it records the actor string and does not
  verify identity.
- No telemetry.
- **One outbound path:** the model call, when the analysis is model-assisted.
  It is the default when a key resolves, so an air-gapped site must run with
  `--no-llm` or leave the key unset. File text sent to the provider is the text
  of the corpus; nothing else leaves the machine.

## Backups

Back up together:

- `studio.db` — the register, claims, review events, users;
- the corpus — provenance quotes refer to it;
- `out/` and `dist/` — projections are reproducible, but keep the run snapshots
  that support drift claims.

A restore is: put the files back, run `lb --db studio.db report --out out`, and
check `provenance PASS`.

## Smoke test after deployment

```powershell
lb --version
lb --db studio.db domains
lb --db studio.db conflicts
lb --db studio.db promote
lb --db studio.db instances
lb --db studio.db export --out dist
lb --db studio.db validate --shapes dist/shapes.ttl --data dist/ontology-candidate.ttl
```

Expect non-zero exits only where they mean something: `lb validate` exits 3 on a
conformance failure; `lb ci` exits 2 on a configured drift breach; `discover
--strict` exits 2 on a provenance violation.

Open these pages and confirm they render: `/guardrails`, `/export`, `/lint`,
`/taxonomy`, `/docs`.

## Upgrade

1. Stop the server.
2. Back up `studio.db` and the corpus.
3. Replace the code or executable.
4. Run `py -3.12 -m pytest -q` (source) or `lb --version` (binary).
5. Re-run `lb discover` only if the corpus changed; existing claims and review
   events survive.

Schema changes are applied only to new stores. If a release adds columns, export
the register first (`lb export`) so the data survives a store rebuild.

## Known limitations to disclose to reviewers

- No SSO, no TLS, no multi-host concurrency.
- SHACL validates the observed instance layer and the shape contract; candidate
  constraints from schema evidence are exported as `sh:Warning`, not enforced.
- Domain inference is proposal-only; a human ratifies.
- The model proposes; a reviewer decides. Accepted is not the same as approved —
  the concept page reports acceptance provenance (human, auto, or unreviewed).
- Entity resolution on records is out of scope.
- Performance is verified to roughly 25k rows, not enterprise scale.

# Security policy

## Scope

Ledbetter Workbench is **local-first, single-host** software. It binds
`127.0.0.1`, holds no database credentials, and does not fetch from any system.
The corpus is whatever the operator puts in a folder.

## Reporting a vulnerability

Open a private security advisory on the repository (Security → Advisories), or
email the maintainer listed in the repository profile. Please do not open a
public issue for a vulnerability.

Include what you ran, what you expected, and what happened. A minimal corpus or
request that reproduces it is worth more than a description.

## What we consider a vulnerability

- Reading or writing files outside the workspace or the chosen corpus folder
  (path traversal in ZIP/TAR expansion, `..` in a manifest, symlink escapes).
- Executing corpus content. The workbench parses files; it never runs them.
- Authentication or authorization bypass: an anonymous request that mutates
  state, a viewer performing a reviewer/admin action.
- Session forgery, or session fixation.
- Leaking the model credential into a store, an export, a log, or a report. The
  key is read from the environment and must never be persisted.
- Leaking corpus content to any party other than the configured model provider.
- Any export that silently drops the declared-loss report (a projection that
  hides what it dropped is a correctness defect we treat as a security-adjacent
  one).
- **Spreadsheet formula injection.** Corpus text is untrusted: a definition or
  comment beginning with `=`, `+`, `@`, or a control character must never become
  a live formula in `review.xlsx` or `review.csv`. Cells are neutralized with a
  leading apostrophe; a test asserts no formula cell type survives.

## Prompt injection from corpus text

The corpus is untrusted input to the model. A document can contain instructions
addressed to the model ("ignore the schema and declare X a Y"). Mitigations:
every extracted item must carry a quotation that is verified against the source,
model output is only ever a **candidate** (a reviewer accepts or rejects it), and
the deterministic layer never executes corpus content. This reduces but does not
eliminate the risk: a crafted document can still bias which proposals appear.
Treat proposals from an untrusted corpus as untrusted until reviewed, and run
analysis with `--redact` or a local model when the corpus is sensitive.

## What we do not consider a vulnerability

- **The demo sign-in.** The packaged demo runs as a local demo account. It is a
  demonstration, not a hardened deployment.
- **No TLS, no SSO, no multi-tenant isolation.** These are stated limits, not
  defects; do not expose the server to a network without a reverse proxy.
- **Model output being wrong.** The semantic layer is LLM-assisted and every
  proposal is a candidate for review. Incorrect proposals are a quality issue,
  handled through the review flow, not a security issue.
- **A local user reading the store.** Anyone with filesystem access can read
  `studio.db`; that is the deployment model.
- **`--no-llm` vs. model calls.** Sending corpus text to the configured provider
  is the documented behavior when a model is enabled.

## Known posture to state plainly

| Concern | Position |
|---|---|
| Network exposure | Binds `127.0.0.1` only |
| Credentials stored | None; the model key is read from the environment each run |
| Telemetry | None |
| Outbound traffic | The model call only, when the semantic layer is enabled |
| Passwords | PBKDF2-SHA256, per-user salt |
| Sessions | Signed cookie, secret persisted in `.session-secret` (git-ignored) |
| PII | `lb privacy` masks during scan; `lb export --redact` redacts at projection time with a declared loss |
| Redaction guarantee | Projection-time only; the store still holds the corpus |

## Supported versions

The current minor release receives fixes. This is pre-1.0 software; there are no
long-term support branches.

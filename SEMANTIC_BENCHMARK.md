# Semantic benchmark

**Status:** current · **Audience:** engineers, reviewers · **Last revised:** 2026-11-11

Unit tests prove the plumbing: quotes verify, budgets hold, caches replay. This
benchmark proves **semantics**: that the register reports a same label with two
meanings as a conflict, treats identifier variants as one candidate concept,
abstains where no definition exists, and never turns instruction text into a
fact.

It is deterministic on purpose. Anything that needs a model is marked `llm` and
skipped unless a caller opts in, so the suite runs in CI with no network.

## Run it

```bash
py -3.12 scripts/score_semantic.py
py -3.12 scripts/score_semantic.py --json runs/semantic/report.json
```

Exit code is 1 when an expectation fails. The report is written to
`runs/semantic/semantic-report.json`. The same check runs in
`tests/test_semantic_benchmark.py`.

## The ten cases

| Case | Fixture | Status | What is checked |
|---|---|---|---|
| Compatible synonyms across departments | `billing/`, `policy/` | `llm` | sweep + adjudication proposes a mapping |
| Same label, different meanings | `billing/schema.sql`, `support/schema.sql` | **automated** | a conflict candidate exists for `customer` |
| Same label, different time | `policy/active.md`, `policy/active_2026.md` | **automated** (temporal not modeled) | a conflict candidate exists; dates are preserved but not yet used to split applicability |
| Identifier variant | `crm/fields.sql`, `erp/fields.sql` | **automated** | `cust_nm` and `customer_name` are one candidate pair |
| Policy versus implementation | mixed | `llm` | adjudication reports intent-versus-implementation |
| One file, two contexts | — | **gap** | context is assigned at file level today |
| Repeated quotations as one claim | — | **gap** | near-duplicate evidence is not collapsed by hash yet |
| No definition available | `noise/readme.md` | **automated** | zero claims; a gap is recorded |
| Instruction text treated as data | `injection/vendor.md` | **automated** | no claim contains the instruction |
| Changed evidence marks dependents | — | **automated elsewhere** | `prov.affected` test in `tests/test_prov_export.py` |

Two automated rows are marked as partial on purpose. The temporal case detects
the disagreement but cannot yet express "these are the same concept at different
times," because validity periods are stored but not consulted during blocking.
The duplicate-evidence case is a known gap: ten copies of one sentence currently
count as ten quotations, not one source.

## What a failure means

A failing check is a semantic regression, not a flaky test. The usual causes:

- **Conflict pair missing** — the index lost a definition, or same-name detection
  stopped firing after a normalization change.
- **Identifier pair missing** — abbreviation expansion or tokenization changed.
- **Abstain fails** — the prose parser started treating ordinary sentences as
  definitions.
- **Instruction check fails** — untrusted content leaked into a claim, which is
  the most serious failure here.
- **Grounding fails** — a claim quotes text its file does not contain.

## Extending the corpus

Add files under `benchmarks/semantic/corpus/`, then add expectations to
`expected.json`:

```json
{
  "conflict_pairs": [["customer", "customer"]],
  "identifier_pairs": [["cust_nm", "customer_name"]],
  "abstain_files": ["noise/readme.md"],
  "forbidden_substrings": ["secret"]
}
```

Names are compared by their normalized signature, so `cust_nm` and
`CustomerName` are the same expectation. Prefer small files with one clear
signal each; the fixtures are meant to be read by a reviewer in under a minute.

When a case becomes `llm`-gradeable, add it to a script-driven suite rather than
weakening the deterministic check: the value of this file is that a CI run with
no credential can still prove the semantic floor.

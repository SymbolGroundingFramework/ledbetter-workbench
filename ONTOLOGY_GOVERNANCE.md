# Ontology governance layer

## What it means

The governance layer is the part of the Workbench that decides **who may say
what, on what evidence, for which scope, and with what status**.

It is not a runtime policy engine. It does not block a database write or an
action in another system. It governs the **meaning layer**: candidates,
definitions, conflicts, scope, standing, and the record of review.

## Why it exists

Extraction alone produces a pile of claims. A claim is not an authority.

Governance answers:

- Where did this term come from?
- Who defined it?
- Which scope does it govern: group, system, department, domain?
- Do other sources disagree?
- Who resolved the disagreement, when, and under which ruling?
- Is the term a candidate, corroborated, accepted, disputed, rejected, or retired?
- What did the export drop?

Without those answers, the output is a model with no defensibility.

## The claim register

Every candidate carries:

| Field | Meaning |
|---|---|
| `label` | surface term |
| `kind` | class, property, relation, constraint, value set, definition |
| `anchor` | table, column, or document location |
| `source` | file or system |
| `quote` | exact source text |
| `extractor` | deterministic parser or model |
| `standing` | review state |
| `scope` | system/department/domain |
| `created_at` / `updated_at` | dates |

The quote is the non-negotiable part. A claim without a span is not a claim; it
is an assertion.

## The standing ladder

```text
candidate → corroborated → accepted
     ↓            ↓
  disputed      rejected
     ↓
  retired
```

- **candidate** — proposed, not reviewed.
- **corroborated** — more than one independent source agrees.
- **accepted** — a named reviewer accepted it.
- **disputed** — sources conflict or a reviewer challenged it.
- **rejected** — reviewed and not adopted.
- **retired** — once accepted, no longer current.

Standing is not truth. It is a governed decision with a date and an actor.

## Conflicts and rulings

A conflict exists when two sources define the same term differently. The
Workbench keeps both claims and records a ruling:

| Ruling | Meaning |
|---|---|
| **A governs** | the first claim is authoritative |
| **B governs** | the second claim is authoritative |
| **Split** | they are two concepts |
| **Supersede** | the later version wins |
| **Scope-partition** | both are valid in different scopes |
| **Defer** | unresolved; escalate |

The ruling is an event, not a deletion. The losing claim remains visible.

## Scope

A definition can be valid in one scope and wrong in another.

- **group** — enterprise-wide standard;
- **system / business unit** — a sister company or separately governed system;
- **department** — a local ontology inside a unit;
- **domain** — a functional area such as Finance or HR.

The same label in two scopes is not merged. Cross-scope links are proposals.

## Evidence and provenance

Governance depends on being able to audit a decision:

- source URI;
- file/line or table/column;
- exact quote;
- extractor and version;
- review actor and timestamp;
- export run and loss report.

Without this chain, “accepted” is just a green badge.

## Gaps and loss

Governance is also the honest record of what is missing:

- sources not parsed;
- formats with no extractor;
- terms with no definition (ghosts);
- cross-scope links not reviewed;
- projection loss.

A GapReport is a governance artifact, not a failure message.

## What the governance layer is not

- It is not database access control.
- It is not a workflow/approval product.
- It is not a runtime action gate.
- It is not a legal authority.
- It is not a substitute for a data owner.

Those are separate systems. The Workbench records decisions; it does not enforce
them outside its own exports.

## Business use cases

| Situation | Governance output |
|---|---|
| Two departments define “active customer” differently | conflict + scope-partition ruling |
| An auditor asks why a term is authoritative | source + quote + review event |
| A sister company has its own ontology | separate scope + cross-scope proposals |
| A platform team needs a starting model | accepted/candidate export + gaps |
| A term is retired | standing change with date and actor |
| A source cannot be parsed | gap report, not silent omission |

## Current limits

- No approval workflow beyond reviewer/admin roles.
- No object-level access control.
- No formal versioning of ontology releases.
- No runtime enforcement of rulings.
- No digital signature on review events.
- No automated authority assignment by org chart.

Those are honest gaps, not features to claim.

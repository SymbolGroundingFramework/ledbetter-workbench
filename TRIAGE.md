# Triage and auto-decision

## The problem

A real corpus can produce thousands of candidates and hundreds of conflicts.
Reviewing every row one by one does not scale, and pretending it does is how
governance projects die.

The Workbench needs three things:

1. **Triage** — separate obvious, ambiguous, and dangerous decisions.
2. **Bulk and policy** — let the obvious ones pass under rules.
3. **Audit** — keep a sample and a reversal path for everything automated.

## What exists today

- **Candidates** — paginated list; open a candidate to see every evidence span,
  quote, source, and locator.
- **Conflicts** — list of disagreements; open one to see both claims, holders,
  dates, and the ruling form.
- **Review queue** — filter by kind/standing, bulk accept or reject selected
  candidates, undo an event.
- **Gaps** — `/gaps` lists declared holes by kind, subject, and reason.
- **Export** — every artifact is linked.

Not built today:

- automatic policy decisions;
- confidence scoring per candidate;
- owner routing and SLA;
- decision clusters;
- sampling/audit queue;
- LLM triage.

## The green / yellow / red model

### Green — safe to automate

A decision is green only when **all** of these hold:

- no unresolved conflict;
- one deterministic source or a verbatim quote;
- the candidate kind is structural (table → class, column → property, FK →
  relation);
- the label maps cleanly to an existing accepted term or is a new low-impact
  term;
- no PII, financial, safety, or regulatory sensitivity;
- the policy version and thresholds are recorded.

Green actions:

- accept a structural candidate;
- corroborate a duplicate with identical quote and source;
- mark a ghost as unresolved (it already is);
- merge exact duplicates that differ only by case/whitespace.

Green does **not** mean “the LLM is confident.” It means the rule is satisfied.

### Yellow — human decides

- two sources agree but use different wording;
- one source defines the term, another mentions it without a definition;
- a domain or scope assignment is inferred, not declared;
- the candidate is a relation with an ambiguous direction;
- the LLM proposes a label or definition that matches a quote loosely;
- a term is new but plausible.

Yellow is where an LLM can **prepare** a decision: summarize the evidence,
propose a ruling, suggest a split, draft a definition. A human confirms.

### Red — human with authority

- a conflict between two named holders;
- a regulatory, safety, financial, or PII term;
- a term that changes an accepted definition;
- a cross-system identity claim;
- anything that would alter an export for a regulated consumer;
- a term with no evidence but high impact.

Red is never auto-accepted. The LLM may summarize; it may not decide.

## Can an LLM decide the obvious ones?

Yes — with three constraints.

1. **It proposes; the policy commits.** The model returns a structured
   recommendation with a quote and a reason. A deterministic policy checks the
   green rules and records the decision.
2. **It must cite.** No quote, no action. The existing `no_evidence` gate stays.
3. **It is reversible and sampled.** Every auto-decision stores model ID,
   prompt version, policy version, confidence, and the evidence. A random sample
   goes to a human audit queue; a rejection reopens the candidate.

The LLM should not decide conflicts, authority, scope ownership, PII, or
cross-system identity.

## A practical policy

```text
if conflict:                         red
elif sensitive_term:                 red
elif kind in {class, property}:      green if quote and structural rule
elif kind == relation:               yellow if direction ambiguous
elif kind == definition:             yellow
else:                                yellow
```

The exact rules belong in a versioned policy file, not in code comments.

## Scaling the review

### Group before reviewing

One term with 40 evidence rows is **one decision**, not 40. The register already
merges same label/scope; surface the evidence count and collapse it.

### Filter and bulk act

- by kind, standing, scope, domain, source, conflict status;
- select all filtered;
- bulk accept/reject with one actor and note;
- undo the last event.

### Route by owner

Each scope should have an owner. A conflict in Finance goes to Finance, not the
central queue.

### Prioritize

A simple score:

```text
priority = conflict × business_criticality × export_impact × age
```

Do not optimize for “rows closed.” Optimize for decisions that change an export
or a downstream consumer.

### Sample automated decisions

If 1,000 green candidates are auto-accepted, audit 5–10% randomly plus every
one that a downstream consumer disputes. Track the false-positive rate.

### Measure decision debt

- open by age;
- open by owner;
- open by scope;
- conflicts older than 30 days;
- auto-accept audit failures;
- decisions reversed.

## What not to automate

- “Is this the same customer?” across systems.
- “Which definition is authoritative?”
- “Is this term sensitive?”
- “Can we delete this term?”
- “Does this satisfy the regulation?”

Those are authority and identity questions, not extraction questions.

## Roadmap

1. Decision clusters and “review one, apply to N.”
2. Saved filters and owner routing.
3. Green-policy evaluation and a dry-run mode.
4. LLM triage that recommends green/yellow/red with a quote and a reason.
5. Auto-accept green with audit sampling and rollback.
6. Decision-debt dashboard.

The first version should be **dry-run**: the policy proposes, a human compares,
and the false-positive rate is measured before anything is committed.

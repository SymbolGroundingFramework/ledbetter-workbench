# Documentation

The docs are part of the product. They are versioned with the code and reviewed
when the behavior changes.

## Rule

Every feature or behavior change updates, in the same change:

1. `README.md` — status and capability table;
2. `USER_GUIDE.md` — how a reviewer uses it;
3. `ACCEPTANCE.md` — the test/evidence row;
4. `CHANGELOG.md` — what changed;
5. the relevant deep document (`INGEST_LAYOUT.md`, `ONTOLOGY_LOGIC.md`,
   `CASE_STUDY.md`, etc.);
6. `DOCS.md` — this index and review status.

A feature that exists only in code and chat is not documented.

## Index

| Document | Purpose | Audience | Status |
|---|---|---|---|
| [README](README.md) | Product summary, status, layout | everyone | current |
| [USER_GUIDE](USER_GUIDE.md) | Operator and reviewer workflow | users/reviewers | current |
| [INGEST_LAYOUT](INGEST_LAYOUT.md) | Drop-zone layout, `scope.yaml`, missing-manifest behavior | data stewards | current |
| [WORKSPACES](WORKSPACES.md) | Multi-project isolation versus multi-tenant SaaS | operators/leadership | current |
| [ONTOLOGY_LOGIC](ONTOLOGY_LOGIC.md) | How extraction, domains, variants, profiling, grounding work | architects | current |
| [CASE_STUDY](CASE_STUDY.md) | Atlas end-to-end run and metrics | everyone | current |
| [PAIN_POINTS](PAIN_POINTS.md) | Buyer pain points, fit checklist, and the honest value boundary | buyers/champions | current |
| [KNOWLEDGE_GRAPH](KNOWLEDGE_GRAPH.md) | Ontology versus instances, Neo4j/Stardog loads, and the effort to stand up a graph | architects/engineers | current |
| [ONTOLOGY_CONCEPTS](ONTOLOGY_CONCEPTS.md) | In-depth concepts, standards, recovery, outputs, and use cases | everyone | current |
| [ONTOLOGY_GOVERNANCE](ONTOLOGY_GOVERNANCE.md) | Claims, evidence, standing, conflicts, scope, and limits | reviewers/architects | current |
| [TRIAGE](TRIAGE.md) | Green/yellow/red policy, LLM guardrails, and scaling review | reviewers/operators | current |
| [BUNDLE](BUNDLE.md) | Portable register + reports + exports + hashes | platform teams/auditors | current |
| [ANALYSIS_RUNS](ANALYSIS_RUNS.md) | Stages, progress, cancel/restart, idempotence, and Quick vs Deep | operators/engineers | current |
| [ARCHITECTURE](ARCHITECTURE.md) | One CLI-first engine and a thin web front end | engineers/architects | current |
| [DEMO_WALKTHROUGH](DEMO_WALKTHROUGH.md) | Five-minute demo: start, analyze, progress, outputs, LLM | demo/operators | current |
| [MULTI_UNIT_CORPUS](MULTI_UNIT_CORPUS.md) | Vantora six-unit, twelve-department corpus | architects | current |
| [EXTENDING](EXTENDING.md) | How to add a format | engineers | current |
| [WRITING_GUIDE](WRITING_GUIDE.md) | American-English house style | writers | current |
| [CHANGELOG](CHANGELOG.md) | Release notes | everyone | current |
| [ACCEPTANCE](ACCEPTANCE.md) | Test evidence and known gaps | engineers/QA | current |
| [DEPLOYMENT](DEPLOYMENT.md) | Local deployment and security checklist | operators | needs review |
| [DISCOVER](DISCOVER.md) | File-based input contract | architects | needs review |
| [SPEC](SPEC.md) | Technical contract | engineers | needs review |
| [PRODUCT_DESCRIPTION](PRODUCT_DESCRIPTION.md) | Detailed product definition | product/sales | needs review |
| [WHITE_PAPER](WHITE_PAPER.md) | Customer-facing thesis | sales | needs review |
| [IDEAS](IDEAS.md) | Add/later/do-not-add register | product | current |
| [FAQ_50_QUESTIONS](FAQ_50_QUESTIONS.md) | Anticipated questions | sales/support | needs review |
| [TODO](TODO.md) | What was discussed, what is done with evidence, and what is deliberately later | everyone | current |
| [DECISIONS](DECISIONS.md) | Decision record; wins on conflict | architects | current |
| [WIREFRAMES](WIREFRAMES.md) | Layout contract | design | needs review |

## Viewing docs

The workbench serves the index at `/docs` and each document at
`/docs/<slug>` (for example `/docs/ingest-layout`). The files remain the source
of truth; the page is a read-only renderer.

## Review cadence

- **Every behavior change**: update the five core docs and the deep document.
- **Every release**: review `DOCS.md` status and the `needs review` rows.
- **Every corpus change**: update `CASE_STUDY.md` metrics if it claims numbers.
- **Every schema change**: update `ACCEPTANCE.md` and `EXTENDING.md` if relevant.

The `scripts/check_docs.py` check verifies that every indexed file exists and
that every in-app route has a file. It does not judge whether the prose is true;
that is a review job.

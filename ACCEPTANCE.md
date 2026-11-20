# Acceptance evidence

> **Status: evidence as of 2026-11-10.** Current evidence is the test suite (`python -m pytest tests -q`, 440 tests) and each page's live state. Treat the labels below as a dated record.


**Date:** 2026-11-10 · **Build:** editable source + one-folder Windows executable.

This is the evidence behind the status labels in `README.md` and
`BUILD_PLAN.md`. It is not a claim of completeness: the known gaps are listed
at the bottom.

## Automated tests

```text
py -3.12 -m pytest -q
207 passed
```

| Suite | What it proves |
|---|---|
| `tests/test_p0.py` | BUILD_PLAN §4 acceptance: ingest/hash, class/property/relation candidates, span on every row, category=reference, product_category=junction, status=value set, denormalized copy flagged, reports written, unknown file is a gap |
| `tests/test_p1.py` | markdown definitions, conflicts with two holders and dates, stewards mined, glossary reconciliation, email definitions |
| `tests/test_corpus_harborline.py` | 17-table, four-domain corpus: 26 definitions, 3 conflicts, inferred domains, glossary baseline, roles |
| `tests/test_corpus_ridgeline.py` | 54-table multi-unit contractor: roles, domains, exports/SHACL, legacy spellings proposed but not merged |
| `tests/test_red_team.py` | SQL Server `GO` batches, non-Python code gaps, stored-procedure gap, Markdown glossary-table gap |
| `tests/test_atlas.py` | 30-table, ~191k-row multi-system Atlas corpus: domains, 193-column profile, private/ghost lexicon links |
| `tests/test_profile.py` | SQLite profile derives a candidate key and value set; profile source is skipped by discover |
| `tests/test_demo.py` | bundled demo corpus exists and analyzes to three tables with a conflict; a first `lb start` also fills the export and KG pages |
| `tests/test_clean_run.py` | starting clean empties every corpus table but keeps users and job history, and the workspace stays usable afterwards |
| `tests/test_systems.py` | sister systems and departments namespace classes separately; `scope.yaml` overrides folder names; exact-label links proposed |
| `tests/test_lexicon.py` | private entry without a public dictionary, public canonical-ID snapshot, ghost with no definition, report output |
| `tests/test_domains.py` | one signal does not create a domain; path + declaration or table prefix does |
| `tests/test_regressions.py` | rediscover preserves alignment mappings; DDL and code class candidates merge into one with both spans |
| `tests/test_edge_cases.py` | empty corpus, malformed SQL/dbt, UTF-8 BOM, binary/unknown files, deleted files, bad CSV/JSON, atomic bulk review, login redirect safety, empty DB pages, duplicate table provenance |
| `tests/test_ontology_edges.py` | Unicode/invisible characters, placeholder definitions, duplicate glossary rows, same-holder revisions, FK cycles, scope collisions, plural terms, 3-way junctions, ambiguous supersede, split collisions |
| `tests/test_similarity.py` | cust_nm/cust_name/custname/customer_name/customer_nm/customername collapse; same-table context; CLI report; web page |
| `tests/test_keys.py` | composite PK, named composite FK, table UNIQUE, unique index, dbt unique/not_null, key annotations and constraint candidates |
| `tests/test_large_inputs.py` | ZIP/TAR member registration, traversal rejection, streamed 50-message mbox |
| `tests/test_formats.py` | unknown text sniffed as document, binary/PDF/DOCX gaps, HTML conversion, mixed folder without crash |
| `tests/test_semantics.py` | whole-table prompt contains every column; purposes stored; invented columns rejected; shared-purpose matches; wrapper failure |
| `tests/test_llm_extract.py` | LLM proposals require a verbatim quote; wrapper failure, and any unexpected wrapper exception, become gaps rather than a failed run; the real wrapper path builds the subprocess environment and response file |
| `tests/test_entry.py` | frozen-build entry point runs a leading `*.py` script argument as a script and leaves CLI arguments to the parser |
| `tests/test_code.py` | Python classes, docstrings, and enum values become candidates with `file:line` spans; syntax errors are gaps |
| `tests/test_provenance.py` | every candidate carries source + locator + quote; the quote must occur in the cited file, including after quoted-printable unfolding; two sources with the same table name each quote their own file; an invented quote is reported; deleting evidence fails the audit |
| `tests/test_review.py` | six rulings: A/B governs, split, supersede with valid-until, scope-partition, defer |
| `tests/test_export.py` | SKOS/OWL/SHACL/Cypher/SQLite/JSON-LD/CSV/XLSX load; loss report is non-empty |
| `tests/test_export_semantics.py` | SKOS scheme integrity and top concepts, OWL domain/range targets declared, XSD datatype ranges, annotation-property declarations, SPARQL queries, SHACL conformance, JSON-LD parse — offline, no triplestore |
| `tests/test_validate.py` | SHACL conformance passes on the export, fails on a missing label, exit 3 |
| `tests/test_web.py` | pages render, ruling form writes, bulk review + undo, alignment flow, role gates, onboarding empty state, web ingest, pagination, export download, missing-folder docs link, scope warning, bundle download, background job progress, demo mode, environment-key settings, one-click analysis, and KG architecture generation; the folder browser opens at the drive list and routes a picked folder back to Settings; the export button also runs SHACL; a finished job page summarises its run |
| `tests/test_jobs.py` | quick mode stops after the register; deep mode also writes exports, KG architecture, and a conformance result; discovery reports every file to the progress callback; a failing callback cannot break a run; cancel is honored between stages |
| `tests/test_reconcile.py` | the digest covers every file and carries DDL comments; a grounded cross-department proposal is kept and an invented quote is discarded; a wrapper error becomes a gap; approving a proposal never merges the two terms |
| `tests/test_changes.py` | first run has no baseline; a second run reports added, changed, and removed files; a deleted file stops contributing candidates; an unchanged re-run reports zero changes |
| `tests/test_settings.py` | the key resolves from the process environment, then the user environment, then the machine environment; a key stored by an earlier build is purged; jobs read the resolved key; the fingerprint exposes only the last four characters |
| `tests/test_vantora.py` | six units, twelve departments, 24 tables, internal and cross-unit Customer conflicts, cross-scope links |
| `tests/test_start.py` | one-command start prepares a populated demo workspace with a register |
| `tests/test_bundle.py` | bundle contains analysis, exports, manifest, README, and verifiable SHA-256 sums |
| `tests/test_diff.py` | added/removed/renamed/retyped/changed, CI exit codes, run retention, stale snapshots |
| `tests/test_glossary_import.py` | imported claims carry cell provenance; conflicts stay visible |
| `tests/test_privacy.py` | masked scan report; `--redact` removes email/phone and declares the loss |

## Manual end-to-end

Source checkout:

```text
lb ingest corpus/sample
discovered  7 tables · 51 candidates · 36 spans · 3 definitions · 3 conflicts
provenance  PASS (51/51 cited)
lb export → skos, owl, shacl, cypher, sqlite, jsonld, csv, xlsx
lb validate → conforms: yes
```

Frozen executable (`dist/lb/lb.exe`, one folder, ~106 MB):

```text
lb 0.1.0
registered  2 file(s)
discovered  7 tables · 51 candidates · 36 spans · 3 definitions · 3 conflicts · 1 gaps
provenance  PASS (51/51 cited)
exported    skos, owl, shacl, cypher, sqlite, jsonld, csv, xlsx
```

Build: `.\build_exe.ps1` (PyInstaller, template/schema/wrapper data bundled).
`store.py` and `llm_extract.py` resolve those assets from `sys._MEIPASS` when
frozen.

## White-paper invariants

- **Provenance:** no candidate without source + locator + exact quote;
  `--strict` exits 2 on violation.
- **Conflicts:** both definitions and holders remain visible; rulings write
  review events and never delete the loser.
- **Projection:** exports are build artifacts, not a second home; the loss
  report is mandatory and non-empty.
- **Model discipline:** LLM output is validated against source text and stays
  `standing=candidate`; the prompt/model version is recorded.

## Known gaps

- P1 breadth: CSV profiling and per-domain ontology authoring.
- No fuzz or performance testing; unreadable/locked files become gaps rather than crashes.
- Term folding is heuristic and English-biased: simple plurals and Unicode normalization only.
- The abbreviation vocabulary is enterprise/English-specific; unknown abbreviations fall back to string similarity.
- Key identification is declaration-only (PK/FK/UNIQUE/indexes/dbt tests); there is no data-profiling pass to infer natural or candidate keys.
- PDF, DOCX-as-prose, and legacy Office files are refused with explicit gaps; HTML is converted. There is no runtime plugin loader yet (see `EXTENDING.md`).
- OWL is checked structurally (parse, domain/range targets); no OWL DL reasoner or profile conformance is run. SPARQL is executed by RDFLib, not a triplestore endpoint.
- Large inputs are bounded, not fully chunked: ZIP/TAR expand, mbox is streamed per message, text files are capped at 64 MB, and LLM input is capped at 24k characters with a gap. Document/LLM chunking, restart, and progress remain open.
- Domain inference scopes artifacts, not every definition claim; per-domain authoring remains open.
- P2: SHACL validates ontology metadata, not instance data (no instance lane).
- P3: SSO/external identity; HTTP is localhost-only with no TLS.
- Alignment auto-proposal is not implemented; mappings are set by a reviewer.
- The cloud LLM route is blocked by the current OpenRouter key limit; local
  llama.cpp is the working default.

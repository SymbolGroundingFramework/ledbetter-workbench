# Atlas case job

Runs the complex five-lane Atlas corpus end to end:

```powershell
.\jobs\atlas_job.ps1
```

Outputs land in `runs\atlas_case\`:

```text
runs\atlas_case\studio.db      the register
runs\atlas_case\out\           profile, lexicon, similarity, reports
runs\atlas_case\dist\          SKOS/OWL/SHACL/Cypher/SQLite/JSON-LD/CSV/XLSX
runs\atlas_case\metrics.json   machine-readable counts
runs\atlas_case\SUMMARY.md     human-readable result card
```

The job is idempotent: it recreates the register and derived outputs. The corpus
and its SQLite database are not modified.

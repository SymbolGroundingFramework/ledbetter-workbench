# Ontology bundle

The bundle is the portable handoff from an analysis run. It is designed for a
platform team, a graph team, an auditor, or an archive.

## What is inside

```text
ontology-bundle.zip
  README.md
  manifest.json
  SHA256SUMS.txt
  analysis/
    register.yaml
    register.json
    coverage.md
    gap-report.md
    profile.md
    profile.json
    lexicon.md
    lexicon.json
    systems.md
    systems.json
    provenance.json
    run.json
  exports/
    skos.ttl
    rdfs.ttl
    ontology-candidate.ttl
    ontology-accepted.ttl
    ontology-candidate.rdf
    ontology-accepted.rdf
    graph.nt
    shapes.ttl
    graph.cypher
    ontology.db
    jsonld.json
    review.csv
    review.xlsx
    loss-report.md
    conformance-report.md
    conformance.json
    export-manifest.json
```

The exact set depends on what was generated.

## Build it

```powershell
lb bundle --analysis out --out dist
```

or in the UI:

```text
Export & Conformance → Download ontology bundle (.zip)
```

## Verify it

```powershell
Expand-Archive ontology-bundle.zip -DestinationPath bundle
cd bundle
sha256sum -c SHA256SUMS.txt
```

On Windows without `sha256sum`, compare the hashes in `SHA256SUMS.txt` with
`Get-FileHash`.

## What it is

- a register with evidence;
- reports: coverage, gaps, profile, lexicon, systems, provenance;
- standards exports;
- a declared loss report;
- a file inventory and hashes.

## What it is not

- a running graph;
- an instance knowledge graph;
- a backup of the source corpus;
- a credential or secret bundle;
- a substitute for reading the loss report.

`graph.cypher` is a type graph, not an instance loader. The bundle does not
contain customers, orders, or inventory rows.

## Why it matters

The bundle is the artifact a customer can hand to a platform or graph team
without handing over the source data or a vendor contract. It is also the unit
an auditor can verify: every file has a hash, and the loss report declares what
the projection dropped.

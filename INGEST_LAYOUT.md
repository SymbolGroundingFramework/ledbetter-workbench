# Ingestion layout and scope manifests

The Workbench needs to know **which system and department a file belongs to**.
Folder names are a hint. A small `scope.yaml` is the authority.

## Recommended tree

```text
dropzone/
  corpus.yaml                    # group: optional but recommended
  systems/
    boreworks/
      scope.yaml                 # business unit / sister company
      departments/
        estimating/
          scope.yaml             # department
          schema/
            tunnel_estimate.sql
          documents/
            estimating_notes.md
          email/
            buyout_thread.mbox
          code/
            estimate_service.py
          tickets/
            EST-44.json
        operations/
          scope.yaml
          ...
    railworks/
      scope.yaml
      departments/
        maintenance/
          scope.yaml
          ...
```

## One manifest per scope, not per folder

| Folder | Manifest? | Why |
|---|---|---|
| root | `corpus.yaml` | group name, owner, description |
| `systems/<unit>/` | `scope.yaml` | sister company/business unit |
| `departments/<dept>/` | `scope.yaml` | department scope |
| `schema/`, `documents/`, `email/`, `code/`, `tickets/` | no | they are file-type folders under a scope |
| any deeper folder | no | the nearest ancestor scope applies |

The nearest ancestor manifest wins. A file under
`systems/boreworks/departments/estimating/schema/` inherits the estimating
department scope; it does not need its own YAML.

## Manifest examples

Root:

```yaml
kind: group
name: Vantora Infrastructure Group
description: Six operating units; shared group standards are advisory.
owner: Enterprise Data
```

Business unit:

```yaml
kind: business_unit
name: Boreworks
system: boreworks
parent: vantora
domains: [Estimating, Operations, Safety]
description: Tunnels and shafts.
owner: Boreworks Data Steward
```

Department:

```yaml
kind: department
name: Estimating
system: boreworks
department: estimating
parent: boreworks
domain: Estimating
description: Bid, quantity, and unit-price models.
owner: Estimating Lead
```

## Does every folder need a `scope.yaml`?

**No.** One manifest per **scope**, not one per folder.

- root: `corpus.yaml` (group) — optional but recommended;
- `systems/<unit>/`: `scope.yaml` — business unit;
- `systems/<unit>/departments/<dept>/`: `scope.yaml` — department;
- `schema/`, `documents/`, `email/`, `code/`, `tickets/`: **no manifest**;
- any deeper folder: **no manifest**; the nearest ancestor applies.

A manifest in every file-type folder is noise. The scope is a boundary, not a
file-type label.

## Precedence

1. **Nearest `scope.yaml`** — explicit and authoritative.
2. **Path convention** — `systems/<unit>/departments/<dept>/`.
3. **Corpus root name** — fallback system for a flat corpus.

## What happens if a manifest is missing

The default is **analyze, do not refuse**:

- the path convention still assigns a system/department;
- the scope is treated as inferred from the path, not declared;
- the run continues and the Systems page shows the inferred scope;
- a strict deployment can require manifests later.

Refusing the whole corpus because one YAML is missing is hostile to a first
drop. A missing manifest is a **scope-quality warning**, not a parse failure.

The current build supports the path convention and reads `scope.yaml` /
`scope.yml` / `corpus.yaml` from the nearest ancestor. A missing manifest falls
back to the path. The Sources page warns when files have no declared scope; a
persistent gap row per scope is not yet emitted.

## What the UI does

- If the **folder path is wrong**, **Sources** returns an error page with the
  path and a link to this document, instead of a raw JSON error.
- If files have **no declared scope**, analysis still runs and **Sources** shows
  a warning with the count and a link to this document.
- A warning is not a refusal. It tells the user the scope was inferred from the
  path and that a manifest can make it explicit.

## Do not auto-insert manifests

Never write `scope.yaml` into the customer’s corpus. That creates false authority
and mutates source material.

Instead, the next increment is to emit a proposal under the output directory:

```text
out/scope-proposals.yaml
```

The user reviews it, copies the accepted manifests into the corpus, and reruns.
The Workbench does not silently “fix” the customer’s folder structure. This
proposal file is not generated yet; the current build reads manifests and falls
back to paths without writing anything.

## Minimum viable drop

```text
dropzone/
  systems/acme/schema.sql
  systems/beta/schema.sql
```

This works: two inferred systems. Add manifests when names, owners, or
descriptions matter.

## What not to do

- Do not create a YAML in every file-type folder.
- Do not treat a folder name as a legal entity or department without evidence.
- Do not refuse ingestion for a missing manifest.
- Do not rewrite the corpus.
- Do not let the same label in two scopes become one candidate.

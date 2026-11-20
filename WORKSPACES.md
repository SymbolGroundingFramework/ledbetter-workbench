# Workspaces and multi-tenancy

## Decision

- **Multi-project now:** yes. One isolated store per customer/project.
- **Multi-tenant SaaS now:** no. It is not a small feature; it is an operating
  model and a security boundary.

## Multi-project: the right model for seven customers

```text
workspaces/
  acme/
    studio.db
    studio.settings.json
    corpus/
    out/
    dist/
    RUNBOOK.md
  beta/
    studio.db
    ...
```

Each workspace is independent:

```powershell
lb --db workspaces\acme\studio.db ingest workspaces\acme\corpus
lb --db workspaces\acme\studio.db discover --out workspaces\acme\out
lb --db workspaces\acme\studio.db serve --port 8771
```

- Separate SQLite store.
- Separate settings (analysis/export folders).
- Separate outputs.
- Separate users, conflicts, domains, systems, lexicon links.
- No cross-customer query path.

The simplest secure deployment is **one process and one port per workspace**, or
one workspace active at a time. Do not put seven customers in one database and
call `system` a tenant boundary; `system` is a semantic scope, not access
control.

## The two meanings of "workspace"

They are easy to confuse, so keep them apart:

| Term in the app | Means | Where |
|---|---|---|
| **Workspace switcher** (header) | the **corpus** whose sources are shown, derived from the corpus folder | `/sources`, the header |
| **Workspace** in this document | an **isolated store per customer**, one `--db` each | this page |

The app serves one `--db`, and the header switcher selects a corpus *inside that
store*; it does not switch stores or cross a customer boundary.

## What is missing for a polished multi-project UI

The current app serves one `--db`. It has no **store** registry or per-store
launch screen. The example below is **proposed, not available**:

```text
# proposed, not implemented
lb workspace list
lb workspace create acme
lb workspace serve acme --port 8771
```

A registry would store name, path, owner, and last opened. It would still launch
a separate store per workspace.

## Multi-tenant: why it is not easy-peasy

A true multi-tenant service needs:

1. **Identity and authentication** — SSO, MFA, session security, password reset.
2. **Authorization** — per-tenant roles, tenant boundary on every query and file.
3. **Data isolation** — schema/database/process separation, no shared blobs.
4. **Migrations** — per-tenant schema upgrades with rollback.
5. **Backups and restore** — per-tenant, tested.
6. **Data residency and deletion** — where data lives and how it is destroyed.
7. **Audit** — who accessed which tenant, with tamper resistance.
8. **Quotas and fairness** — storage, CPU, LLM calls, exports.
9. **Abuse and rate limits** — ingestion and LLM endpoints.
10. **TLS, CSRF, secure cookies, key management.**
11. **Incident response** — cross-tenant leak is a company-ending event.

The current product has local PBKDF2 users and a local web UI. That is honest
local RBAC, not a tenant boundary.

## Recommended isolation model if hosted later

**Tenant per database and process**, not one shared database with a
`tenant_id` column.

- A tenant gets its own store, directories, settings, process, and port.
- A thin control plane maps users to tenants and starts/stops instances.
- Cross-tenant queries are impossible by construction, not by a filter that can
  be forgotten.

This is operationally heavier than row filtering, and much easier to defend.

## When to revisit

Revisit multi-tenant only when:

- customers will access a shared hosted service, not a local exe;
- you have identity/SSO and an on-call security owner;
- per-tenant backup, migration, and deletion are specified;
- the business model justifies the operational cost.

Until then: seven workspaces, seven databases, no shared customer data.

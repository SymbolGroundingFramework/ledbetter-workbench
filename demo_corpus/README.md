# Demo corpora

Start with `easy`. Switch in **Settings → Default corpus folder**, then click
**Analyze all files**.

| Folder | What it is | Size |
|---|---|---|
| `easy/` | Bundled three-table demo: customer, order, product; DDL, document, email, Python, ticket | 7 files |
| `complex/` | Calhoun/Atlas: 30 tables, ~191k rows, six units, eight functional systems, documents, code, email, tickets | 38 files |
| `multi_unit/` | Vantora: six sister units, IT + local operations, twelve scopes, conflicting Customer definitions | 69 files |

The easy corpus is the default for `lb start`.

## Switch

1. **Settings**
2. **Default corpus folder**
3. `C:\ledbetter\demo_corpus\complex` or `...\multi_unit`
4. **Save settings**
5. **Overview → Analyze all files**

## What to show

- **easy** — evidence, one conflict, one email, one code class.
- **complex** — volume, domains, profiling, exports.
- **multi_unit** — system/department scopes, internal and cross-unit conflicts,
  cross-scope proposals.

No folder is ingested automatically until you click **Analyze all files**.

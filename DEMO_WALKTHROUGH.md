# Five-minute demo walkthrough

## Start

Double-click:

```text
start_ledbetter.cmd
```

or:

```powershell
lb start
```

It opens:

```text
http://127.0.0.1:8765/
```

No sign-in. The demo admin and demo corpus are local.

## Run the analysis

On **Overview**, click:

```text
[ Analyze all files ]
```

Or go to **Sources** and use the same button.

The button analyzes the configured corpus folder. With no folder configured,
it uses `demo_corpus/easy`.

You are taken to a job page:

```text
/jobs/<id>
```

It shows:

- status;
- stage: ingest → discover → report;
- files registered;
- progress;
- message;
- Cancel.

Three demo corpora are available:

| Folder | Use |
|---|---|
| `demo_corpus/easy` | first demo: 3 tables, 7 files, one conflict |
| `demo_corpus/complex` | Calhoun/Atlas: 30 tables, ~191k rows |
| `demo_corpus/multi_unit` | Vantora: six units, twelve scopes, local conflicts |

Switch in **Settings → Default corpus folder**, save, then click **Analyze all
files** again. Start with `easy`.

When it completes, open:

- **the job page** — what the run produced (counts, evidence coverage, LLM
  result) and what changed in the corpus since the previous run;
- **Candidates** — evidence and definitions;
- **Conflicts** — disagreements and rulings;
- **Gaps** — what was not parsed or resolved;
- **Systems** — sister units/departments and cross-scope proposals;
- **Export** — SKOS, OWL, SHACL, Cypher, SQLite, JSON-LD, CSV/XLSX, loss report;
- **Docs** — concepts, governance, ingestion layout.

## Files, not database tables

The Workbench does not connect to SQL Server, Postgres, or any live database. It
reads files. Put them in one folder:

```text
my_corpus/
  schema/          *.sql            DDL, keys, comments
  documents/       *.md, *.txt      definitions, policy
  email/           *.eml, *.mbox    decisions, disagreements
  tickets/         *.json           Jira exports
  code/            *.py, *.java, *.cs
  glossaries/      *.csv, *.xlsx
  systems/acme/    optional sister-company scope
```

A `.sql` file is read as text. A database table is not queried.

## Point at your folder

1. **Settings** → **Default corpus folder** → **Browse…**.
2. The folder list opens at **This machine** with every drive (`C:\`, and any
   others). Click a drive, then a folder, to walk down; **Use** returns the path
   to Settings.
3. **Save settings**.
4. Return to **Overview** → **Analyze all files**.

A browser cannot open a Windows folder dialog or hand the server a local path,
so the workbench lists its own folders instead. Pasting a path such as
`C:\corpora\acme` into the box works the same way and is faster when you know
it. **Run analysis** warns when the register already holds files from another
folder; tick **Start clean** to replace them instead of adding to them.

## LLM

**Settings → LLM routing**:

- `[ ] Use an LLM during analysis` — off by default;
- provider: OpenRouter or Ollama;
- OpenRouter key and model;
- Ollama endpoint and model.

The key lives in the environment, never in the app:

```text
setx OPENROUTER_KEY "sk-or-v1-..."
```

Then open a new shell, or just re-run analysis — the value is re-read on every
run from, in order: the process environment, your user environment
(`setx`), and the machine environment. A key stored by an earlier build is
deleted the first time the app reads its settings.

The page names which layer supplied the key and shows only its last four
characters. The wrapper's call ledger stores SHA-256 digests of prompts and
responses, never the key.

Model default:

```text
deepseek/deepseek-v4.1-flash-1017
```

Leave LLM off for the fastest, most deterministic demo. Turn it on only after
the deterministic run has completed, so the room sees the core pipeline first.

## What to say

> “It reads the files you already have — DDL, documents, email, tickets, code —
> and builds an evidence register. It is not connecting to your database.”

Then click a candidate and show the quote.

## If the button is missing

- hard-refresh with `Ctrl+F5`;
- confirm the URL is `/` or `/sources`;
- confirm the server was started with `lb start` or `-Demo`;
- check `runs/start_demo.err.log` if the page is blank.

## Switching between demo companies

- The header selector defaults to **All corpora**. Choosing one filters **Sources**
  to that company and shows a banner saying the other pages are register-wide.
- To analyze a different demo set, open `/demo-data` and press **Analyze fresh** on
  the corpus you want. That clears the register first, so one company's ontology
  never mixes with another's.
- Each corpus is labeled by company: Atlas (complex), Helvica Group (conglomerate),
  Vantora (multi_unit), OLTP systems, Easy, Prose lane.

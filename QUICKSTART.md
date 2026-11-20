# Quick start

Five minutes from a clone to a running workbench. Windows, macOS, and Linux use
the same commands; PowerShell variants are shown where they differ.

## 1. What you need

| Requirement | Notes |
|---|---|
| **Python 3.12** | `py -3.12 --version` on Windows, `python3.12 --version` elsewhere |
| **pip** | ships with Python |
| **A corpus folder** | files you already have: DDL, code, docs, tickets, email, CSV samples |
| **A model connection** | **required for ontology work**: OpenRouter (needs a key) or Ollama (local, no key). Without one the run is structural only. |

Check Python:

```powershell
py -3.12 --version      # Windows
python3.12 --version    # macOS / Linux
```

## 2. Install

Use a virtual environment. It keeps the tool's dependencies out of your system
Python and makes uninstalling a folder delete.

**Windows (PowerShell):**

```powershell
git clone <repo> C:\ledbetter
cd C:\ledbetter
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
```

**macOS / Linux:**

```bash
git clone <repo> ledbetter && cd ledbetter
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

That installs the runtime dependencies, which pip resolves for you. You do not
install them individually — but here is what they are and why:

| Package | Used for |
|---|---|
| `fastapi`, `uvicorn` | the local web UI |
| `jinja2` | page templates |
| `python-multipart` | form posts (review decisions, settings) |
| `pydantic` | request models |
| `pyyaml` | YAML manifests, ETL specs, dbt files |
| `sqlglot` | SQL/DDL parsing |
| `rdflib` | RDF/Turtle/SKOS/OWL/JSON-LD reading and writing |
| `pyshacl` | SHACL validation (brings `owlrl`) |
| `openpyxl` | XLSX glossaries and review packs |
| `markdown` | in-app documentation rendering |

Optional extras:

```powershell
python -m pip install -e ".[dev]"       # pytest, ruff, httpx — for contributing
python -m pip install -e ".[desktop]"   # pywebview, pyinstaller — desktop shell / one-folder build
```

## 3. Verify the install

```powershell
lb --version        # lb 0.2.0
lb --help           # 28 commands
```

If `lb` is not found, the virtual environment is not active — activate it again,
or call `.venv\Scripts\lb.exe` directly on Windows.

## 4. Structure check (no model calls, no cost)

This pass proves your corpus parses and shows the structural profile. **It is not
the ontology** — concepts, relationships, taxonomy, and prose rules need the model
you connect in step 6.

```powershell
lb --db demo.db init
lb --db demo.db ingest demo_corpus/complex
lb --db demo.db discover --out out --no-llm
lb --db demo.db report --out out
lb --db demo.db promote
lb --db demo.db instances
lb --db demo.db export --out dist
```

`promote` turns inferred candidates into the ontology you review. `instances`
builds the observed graph from your CSV samples: one individual per row, one edge
per resolvable foreign key. `export` writes SKOS, OWL, RDFS, SHACL, JSON-LD,
RDF/XML, N-Triples, Cypher, SQLite, CSV, XLSX, plus `dataset.ttl` and a loss
report.

Check the result before opening anything:

```powershell
Get-Content out\gap-report.md        # what the run could not do, and why
Get-Content dist\loss-report.md      # what each projection dropped
```

## 5. Open the workbench

```powershell
lb --db demo.db serve --port 8765
```

Then visit `http://127.0.0.1:8765/welcome` and, in order:

1. **Sources** — confirm the files were read and classified as you expect.
2. **Match review** — green / yellow / red with a written reason; accept a few greens.
3. **Ontology** — promote, then accept concepts, predicates, and rules in bulk.
4. **Relationships** — the named verbs and the foreign keys they rest on.
5. **Export** — the artifacts, including a Cypher file for a graph database.

## 6. Connect a model (required for the ontology)

Structure comes from the files. **Meaning comes from a model**: definitions,
named relationships, taxonomy, mereology, and prose rules are model work. The
deterministic pass alone produces a schema profile, not an ontology — useful, but
not the product.

A model *key* is optional. A model is not: Ollama is local and needs no key.

**OpenRouter (cloud):** set the key once, then re-run without `--no-llm`.

```powershell
setx OPENROUTER_KEY "sk-or-v1-..."     # then open a new shell
```

**Ollama (local, no key):** run `ollama serve`, pull a model (`ollama pull
qwen3:8b`), then in **Settings → Analysis model** choose Ollama, set the endpoint
(`http://127.0.0.1:11434/api/generate`) and model, and press **Test connection**.
Expect it to be slower and less capable than the best hosted models.

Either way: `lb model status` shows what is configured, `lb model test` makes one
small call. The key is read from the environment and never written to disk.

## 7. When something looks wrong

| Symptom | Look at |
|---|---|
| Results are thin, concepts are table names | the semantic layer is off — `lb model status` |
| A page is empty | `/sources` and `out/gap-report.md` |
| A decision failed | the item must exist; decisions on unknown ids are refused |
| Exports look incomplete | `dist/loss-report.md` names what was dropped |
| Anything else | [TROUBLESHOOTING.md](TROUBLESHOOTING.md) |

## 8. Uninstall

Deactivate the environment and delete the folder. Nothing is installed globally,
no service is registered, and nothing is written outside the paths you chose.

## Next

- [CAPABILITIES.md](CAPABILITIES.md) — what it does, page by page, with limits.
- [DEMO_WALKTHROUGH.md](DEMO_WALKTHROUGH.md) — a script for showing it to someone.
- [CLI_REFERENCE.md](CLI_REFERENCE.md) — every command.

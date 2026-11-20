"""Exercise every `lb` subcommand through the frozen Windows build.

    py -3.12 scripts\\smoke_cli.py --exe dist\\lb\\lb.exe --work runs\\smoke_cli

Exit code 0 means every command behaved. Output is a pass/fail table, also
written to `<work>/cli-report.md`.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

CHECKS: list[tuple[str, bool, str]] = []


def record(name: str, ok: bool, detail: str = "") -> bool:
    CHECKS.append((name, ok, detail))
    if not ok:
        print(f"  FAIL  {name}  {detail}")
    return ok


class Runner:
    def __init__(self, exe: Path, work: Path, corpus: Path):
        self.exe = exe
        self.work = work
        self.corpus = corpus
        self.db = work / "studio.db"
        self.out = work / "out"
        self.dist = work / "dist"
        self.env = {"PYTHONIOENCODING": "utf-8"}

    def run(self, args: list[str], expect=(0,), label: str | None = None,
            timeout: int = 300) -> subprocess.CompletedProcess:
        cmd = [str(self.exe)] + args
        name = label or "lb " + " ".join(args)
        try:
            proc = subprocess.run(cmd, cwd=str(self.work), capture_output=True,
                                  text=True, encoding="utf-8", errors="replace",
                                  timeout=timeout, env={**self.env})
        except subprocess.TimeoutExpired:
            record(name, False, f"timed out after {timeout}s")
            raise
        out = (proc.stdout or "") + (proc.stderr or "")
        clean = "Traceback (most recent call last)" not in out
        ok = proc.returncode in expect and clean
        detail = "" if ok else (f"exit {proc.returncode}: " if proc.returncode not in expect
                                else "traceback: ") + out.strip().splitlines()[-1][:200]
        record(name, ok, detail)
        return proc

    def sql(self, query: str, params: tuple = ()):
        conn = sqlite3.connect(self.db)
        try:
            return list(conn.execute(query, params))
        finally:
            conn.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default="dist/lb/lb.exe")
    ap.add_argument("--work", default="runs/smoke_cli")
    ap.add_argument("--corpus", default="demo_corpus/easy")
    args = ap.parse_args(argv)

    exe = Path(args.exe).resolve()
    work = Path(args.work).resolve()
    corpus = Path(args.corpus).resolve()
    if not exe.is_file():
        print(f"exe not found: {exe}")
        return 2
    if work.exists():
        shutil.rmtree(work)
    (work / "out").mkdir(parents=True)
    (work / "dist").mkdir(parents=True)
    r = Runner(exe, work, corpus)

    # --- version / help ------------------------------------------------
    proc = r.run(["--version"])
    record("version string", "lb " in proc.stdout, proc.stdout.strip())
    proc = r.run([])
    record("bare invocation prints help", "usage" in proc.stdout.lower())

    # --- core pipeline -------------------------------------------------
    r.run(["--db", str(r.db), "init"])
    record("store created", r.db.is_file())
    r.run(["--db", str(r.db), "ingest", str(corpus)])
    record("sources registered", len(r.sql("SELECT source_id FROM source")) >= 7)
    r.run(["--db", str(r.db), "discover", "--out", str(r.out)])
    record("register written", (r.out / "register.yaml").is_file()
           and (r.out / "register.json").is_file())
    record("candidates exist", len(r.sql("SELECT candidate_id FROM type_candidate")) > 0)
    r.run(["--db", str(r.db), "report", "--out", str(r.out)])
    record("coverage written", (r.out / "coverage.md").is_file())
    record("gap report written", (r.out / "gap-report.md").is_file())

    # --- read-only reports ---------------------------------------------
    proc = r.run(["--db", str(r.db), "conflicts"])
    record("conflicts lists a term", "vs" in proc.stdout or "no " in proc.stdout.lower())
    proc = r.run(["--db", str(r.db), "domains", "--json"])
    record("domains json parses", _json_ok(proc.stdout))
    r.run(["--db", str(r.db), "similar", "--threshold", "0.6", "--out", str(r.out)])
    r.run(["--db", str(r.db), "systems", "--out", str(r.out)])
    r.run(["--db", str(r.db), "lexicon", "--out", str(r.out)])
    r.run(["--db", str(r.db), "privacy", "--out", str(r.out)])
    record("privacy report written", any((r.out).glob("*pii*"))
           or any((r.out).glob("*privacy*")))

    # --- exports --------------------------------------------------------
    r.run(["--db", str(r.db), "export", "--out", str(r.dist)])
    for name in ("skos.ttl", "ontology-candidate.ttl", "shapes.ttl",
                 "graph.cypher", "ontology.db", "jsonld.json", "review.csv"):
        record(f"export {name}", (r.dist / name).is_file())
    r.run(["--db", str(r.db), "validate", "--shapes", str(r.dist / "shapes.ttl"),
           "--data", str(r.dist / "ontology-candidate.ttl"), "--out", str(r.dist)])
    record("conformance report written",
           any((r.dist).glob("*conformance*")))

    # --- bundle ---------------------------------------------------------
    r.run(["bundle", "--analysis", str(r.out), "--out", str(r.dist)])
    record("bundle zip written", (r.dist / "ontology-bundle.zip").is_file())

    # --- drift ----------------------------------------------------------
    r.run(["--db", str(r.db), "discover", "--out", str(work / "out2")])
    r.run(["diff", str(r.out / "register.json"), str(work / "out2" / "register.json"),
           "--out", str(r.out)])
    r.run(["ci", "--baseline", str(r.out / "register.json"),
           "--current", str(work / "out2" / "register.json"), "--out", str(r.out),
           "--fail-on", "none"])

    # --- users ----------------------------------------------------------
    r.run(["--db", str(r.db), "user", "add", "alice", "--role", "reviewer",
           "--password", "secret123"])
    proc = r.run(["--db", str(r.db), "user", "list"])
    record("user listed", "alice" in proc.stdout)
    r.run(["--db", str(r.db), "user", "add", "bob", "--role", "wizard",
           "--password", "x"], expect=(2,))

    # --- review ---------------------------------------------------------
    proc = r.run(["--db", str(r.db), "review", "--list"])
    r.run(["--db", str(r.db), "review", "--bulk", "--accept", "--kind", "class",
           "--actor", "ci", "--dry-run"])
    r.run(["--db", str(r.db), "review", "--bulk", "--accept", "--kind", "class",
           "--actor", "ci", "--limit", "1"])
    record("bulk accept changed a row",
           any(row[0] == "accepted" for row in
               r.sql("SELECT standing FROM type_candidate WHERE kind='class'")))
    r.run(["--db", str(r.db), "review", "--bulk", "--reset", "--kind", "class",
           "--actor", "ci"])
    r.run(["--db", str(r.db), "review"], expect=(0,))

    # --- glossary -------------------------------------------------------
    glossary = work / "glossary.csv"
    glossary.write_text("term,definition,holder\n"
                        "Order,A request to buy something.,Sales\n"
                        "Shipment,Goods moved by a carrier.,Logistics\n",
                        encoding="utf-8")
    r.run(["--db", str(r.db), "glossary", str(glossary), "--out", str(r.out)])
    r.run(["--db", str(r.db), "glossary", str(glossary), "--out", str(r.out),
           "--import"])
    record("glossary claims imported",
           len(r.sql("SELECT claim_id FROM definition_claim")) >= 2)

    # --- alignment ------------------------------------------------------
    r.run(["--db", str(r.db), "align", "init", "SmokeProfile", "--version", "1",
           "--iri", "https://example.org/smoke#", "--authority", "smoke"])
    cid = r.sql("SELECT candidate_id FROM type_candidate WHERE kind='class' LIMIT 1")
    if cid:
        r.run(["--db", str(r.db), "align", "set", cid[0][0],
               "--profile", "SmokeProfile@1", "--target",
               "https://example.org/smoke#Thing", "--match", "close",
               "--actor", "ci"])
        record("mapping stored", len(r.sql("SELECT mapping_id FROM mapping")) == 1)
    r.run(["--db", str(r.db), "align", "list", "--profile", "SmokeProfile@1"])
    r.run(["--db", str(r.db), "align", "export", "--profile", "SmokeProfile@1",
           "--out", str(r.out / "alignment-pack.yaml")])
    record("alignment pack written", (r.out / "alignment-pack.yaml").is_file())

    # --- profiler -------------------------------------------------------
    source_db = work / "sales.db"
    conn = sqlite3.connect(source_db)
    conn.executescript("""
        CREATE TABLE customer (customer_id INTEGER PRIMARY KEY, name TEXT, segment TEXT);
        CREATE TABLE sales_order (order_id INTEGER PRIMARY KEY,
                                  customer_id INTEGER REFERENCES customer(customer_id),
                                  total NUMERIC, status TEXT);
    """)
    conn.executemany("INSERT INTO customer VALUES (?,?,?)",
                     [(1, "Ada", "enterprise"), (2, "Bo", "smb")])
    conn.executemany("INSERT INTO sales_order VALUES (?,?,?,?)",
                     [(10, 1, 99.5, "open"), (11, 2, 20.0, "closed")])
    conn.commit()
    conn.close()
    r.run(["--db", str(r.db), "profile", "--source-db", str(source_db),
           "--out", str(r.out)])
    record("profile source registered",
           any("sales.db" in (row[0] or "") for row in
               r.sql("SELECT display_name FROM source")))

    # --- demo seeding ---------------------------------------------------
    demo_dir = work / "demo" / "easy"
    r.run(["--db", str(work / "demo.db"), "demo", "--dir", str(demo_dir),
           "--out", str(work / "demo" / "out"), "--force"])
    record("demo corpus seeded", (demo_dir / "schema" / "core.sql").is_file())
    record("demo analyzed", (work / "demo" / "out" / "register.yaml").is_file())

    # --- failure paths ---------------------------------------------------
    r.run(["--db", str(work / "none.db"), "ingest", str(work / "missing-folder")],
          expect=(1, 2))
    r.run(["--db", str(r.db), "export", "--formats", "nonsense",
           "--out", str(r.dist)], expect=(1, 2))
    r.run(["--db", str(r.db), "review", "--bulk", "--actor", "x"], expect=(2,))
    r.run(["--db", str(r.db), "align", "export", "--profile", "nope@9",
           "--out", str(r.out / "x.yaml")], expect=(1, 2))

    # --- summary ---------------------------------------------------------
    passed = sum(1 for _, ok, _ in CHECKS if ok)
    print(f"\n{passed}/{len(CHECKS)} CLI checks passed")
    lines = ["# CLI sweep", "",
             f"Exe: `{exe}`  ",
             f"Checks: **{passed}/{len(CHECKS)}** passed", "",
             "| Result | Check | Detail |", "|---|---|---|"]
    for name, ok, detail in CHECKS:
        lines.append(f"| {'pass' if ok else '**FAIL**'} | {name} | "
                     f"{detail.replace('|', '/')} |")
    (work / "cli-report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0 if passed == len(CHECKS) else 1


def _json_ok(text: str) -> bool:
    try:
        json.loads(text)
        return True
    except ValueError:
        return False


if __name__ == "__main__":
    raise SystemExit(main())

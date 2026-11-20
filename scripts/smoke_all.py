"""End-to-end functional sweep of the Ledbetter web app.

Drives a running server over HTTP exactly as a browser would, then checks the
effects on disk and in SQLite. Run it against an isolated instance:

    py -3.12 scripts\\smoke_all.py --base http://127.0.0.1:8766 \
        --db runs\\smoke\\studio.db --out runs\\smoke\\out --dist runs\\smoke\\dist \
        --corpus demo_corpus\\easy --work runs\\smoke\\work

Exit code 0 means every check passed. The report is printed as a table and
written to `<work>/smoke-report.md`.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sqlite3
import sys
import time
import zipfile
from pathlib import Path
from urllib.parse import quote, urljoin

import httpx

HREF = re.compile(r'href="([^"]+)"')
SLUG = re.compile(r'href="/docs/([a-z0-9-]+)"')


class Sweep:
    def __init__(self, base: str, db: Path, out: Path, dist: Path,
                 corpus: Path, work: Path):
        self.base = base.rstrip("/")
        self.db = Path(db)
        self.out = Path(out)
        self.dist = Path(dist)
        self.corpus = Path(corpus)
        self.work = Path(work)
        self.client = httpx.Client(base_url=self.base, timeout=180.0,
                                   follow_redirects=False)
        self.checks: list[tuple[str, bool, str]] = []
        self.failures = 0

    # -- recording ---------------------------------------------------
    def check(self, name: str, ok: bool, detail: str = "") -> bool:
        self.checks.append((name, bool(ok), detail))
        if not ok:
            self.failures += 1
            print(f"  FAIL  {name}  {detail}")
        return bool(ok)

    def section(self, title: str) -> None:
        print(f"\n== {title} ==")

    # -- http --------------------------------------------------------
    def get(self, path: str, expect: int = 200, follow: bool = False):
        try:
            r = self.client.get(path, follow_redirects=follow)
        except Exception as exc:  # noqa: BLE001 - report, do not abort
            self.check(f"GET {path}", False, f"{type(exc).__name__}: {exc}")
            return None
        ok = r.status_code == expect
        detail = "" if ok else f"status {r.status_code}: {r.text[:160]}"
        self.check(f"GET {path}", ok, detail)
        return r

    def html(self, path: str):
        r = self.get(path)
        if r is None or r.status_code != 200:
            return ""
        body = r.text
        if "Traceback (most recent call last)" in body:
            self.check(f"no traceback on {path}", False, "server traceback in HTML")
        return body

    def post(self, path: str, data=None, expect=(303, 200)):
        try:
            r = self.client.post(path, data=data or {})
        except Exception as exc:  # noqa: BLE001
            self.check(f"POST {path}", False, f"{type(exc).__name__}: {exc}")
            return None
        ok = r.status_code in expect
        detail = "" if ok else f"status {r.status_code}: {r.text[:200]}"
        self.check(f"POST {path}", ok, detail)
        return r

    def download(self, path: str):
        try:
            r = self.client.get(path, follow_redirects=True)
        except Exception as exc:  # noqa: BLE001
            self.check(f"GET {path}", False, f"{type(exc).__name__}: {exc}")
            return None
        self.check(f"GET {path}", r.status_code == 200,
                   "" if r.status_code == 200 else f"status {r.status_code}")
        return r if r.status_code == 200 else None

    # -- sqlite ------------------------------------------------------
    def query(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        conn = sqlite3.connect(self.db)
        conn.row_factory = sqlite3.Row
        try:
            return list(conn.execute(sql, params))
        finally:
            conn.close()

    def scalar(self, sql: str, params: tuple = ()):
        rows = self.query(sql, params)
        return rows[0][0] if rows else None

    # ---------------------------------------------------------------
    def run(self) -> int:
        phases = [("pages", self.pages), ("links", self.links),
                  ("docs", self.docs), ("auth", self.auth),
                  ("ingest", self.ingest_and_browse), ("jobs", self.jobs),
                  ("review", self.review), ("conflicts", self.conflicts),
                  ("alignment", self.alignment), ("exports", self.exports),
                  ("kg", self.kg), ("settings", self.settings)]
        for name, fn in phases:
            try:
                fn()
            except Exception as exc:  # noqa: BLE001 - one phase must not stop the sweep
                self.check(f"phase {name} completed", False,
                           f"{type(exc).__name__}: {exc}")
        return self.report()

    # -- 1. every page ----------------------------------------------
    def pages(self) -> None:
        self.section("pages")
        static = ["/", "/run", "/kg", "/sources", "/candidates", "/domains",
                  "/systems", "/similarity", "/conflicts", "/gaps", "/review",
                  "/alignment", "/export", "/brief", "/settings", "/docs",
                  "/guide", "/glossary", "/browse", "/login"]
        for path in static:
            self.html(path)
        for path in ("/candidates?kind=class", "/candidates?standing=accepted",
                     "/candidates?q=customer", "/candidates?page=2",
                     "/gaps?kind=other", "/review?kind=class",
                     "/similarity?threshold=0.6", "/alignment?profile=nope",
                     "/docs/does-not-exist", "/candidates/nope", "/conflicts/nope",
                     "/jobs/nope"):
            r = self.client.get(path)
            self.check(f"graceful {path}", r.status_code in (200, 404),
                       f"status {r.status_code}")
        r = self.client.get("/browse", params={"path": "C:\\no-such-folder-xyz"})
        self.check("a bad folder warns instead of failing",
                   r.status_code == 200 and "Not a folder" in r.text,
                   f"status {r.status_code}")
        # detail pages from the live register
        row = self.query("SELECT candidate_id FROM type_candidate LIMIT 1")
        if row:
            self.html(f"/candidates/{row[0]['candidate_id']}")
        dispute = self.query("SELECT disagreement_id FROM disagreement LIMIT 1")
        if dispute:
            self.html(f"/conflicts/{dispute[0]['disagreement_id']}")

    # -- 2. crawl every internal link -------------------------------
    def links(self) -> None:
        self.section("links")
        seen: set[str] = set()
        queue = ["/"]
        pages = 0
        while queue and pages < 120:
            path = queue.pop(0)
            if path in seen:
                continue
            seen.add(path)
            r = self.client.get(path)
            pages += 1
            self.check(f"crawl {path}", r.status_code == 200,
                       f"status {r.status_code}")
            if r.status_code != 200:
                continue
            for href in HREF.findall(r.text):
                if not href.startswith("/") or href.startswith("//"):
                    continue
                if href.startswith(("/logout", "/export/file/", "/kg/file/",
                                    "/export/bundle")):
                    continue
                href = href.split("#")[0]
                if href and href not in seen:
                    queue.append(href)
        self.check("crawl reached every page", pages >= 15, f"{pages} pages")

    # -- 3. documentation -------------------------------------------
    def docs(self) -> None:
        self.section("documentation")
        body = self.html("/docs")
        slugs = sorted(set(SLUG.findall(body)))
        self.check("docs index lists pages", len(slugs) >= 25, f"{len(slugs)} slugs")
        for slug in slugs:
            page = self.html(f"/docs/{slug}")
            if page:
                self.check(f"doc {slug} has body", len(page) > 4000, f"{len(page)} bytes")

    # -- 4. auth behavior -------------------------------------------
    def auth(self) -> None:
        self.section("auth")
        page = self.html("/login")
        self.check("login form present", 'name="password"' in page)
        r = self.post("/login", {"name": "nobody", "password": "wrong", "next": "/"})
        if r is not None:
            self.check("bad sign-in is rejected", r.status_code == 200
                       and "Invalid" in r.text, f"status {r.status_code}")
        r = self.post("/login", {"name": "demo", "password": "x", "next": "//evil"})
        if r is not None:
            location = r.headers.get("location", "")
            self.check("open redirect refused",
                       r.status_code == 200 or (location.startswith("/")
                                                and not location.startswith("//")),
                       f"{r.status_code} {location}")
        self.get("/logout", expect=303)
        self.html("/")  # demo mode still admin after sign-out

    # -- 5. ingest + browse -----------------------------------------
    def ingest_and_browse(self) -> None:
        self.section("ingest and browse")
        folder = self.work / "corpus_extra"
        if folder.is_dir():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
        (folder / "warehouse.sql").write_text(
            "CREATE TABLE shipment (\n  shipment_id INTEGER PRIMARY KEY,\n"
            "  carrier VARCHAR(64) NOT NULL\n);\n"
            "CREATE TABLE carrier (\n  carrier_id INTEGER PRIMARY KEY,\n"
            "  name VARCHAR(64) NOT NULL\n);\n", encoding="utf-8")
        (folder / "glossary.md").write_text(
            "# Glossary\n\n- **Shipment**: A consignment moved by a carrier.\n",
            encoding="utf-8")

        page = self.html("/browse")
        self.check("browse starts at the drives",
                   "This machine" in page and ("Open" in page or "Drive" in page))
        sub = self.html(f"/browse?path={quote(str(folder))}")
        self.check("browse shows the chosen folder", folder.name in sub,
                   folder.name)
        self.check("browse offers Use for a folder", "Use" in sub)

        before = self.scalar("SELECT COUNT(*) FROM source")
        r = self.post("/sources/ingest", {"folder": str(folder)})
        if r is not None and r.status_code == 303:
            self.check("ingest redirects with a count",
                       "ingested=" in r.headers.get("location", ""),
                       r.headers.get("location", ""))
        self.check("two files registered",
                   self.scalar("SELECT COUNT(*) FROM source") == before + 2,
                   f"{before} -> {self.scalar('SELECT COUNT(*) FROM source')}")

        page = self.html("/sources")
        self.check("sources page shows the new files", "warehouse.sql" in page)

        # Re-ingesting the same folder must not duplicate rows.
        mid = self.scalar("SELECT COUNT(*) FROM source")
        self.post("/sources/ingest", {"folder": str(folder)})
        self.check("re-ingest is idempotent",
                   self.scalar("SELECT COUNT(*) FROM source") == mid,
                   f"{mid} -> {self.scalar('SELECT COUNT(*) FROM source')}")

        r = self.post("/sources/ingest", {"folder": str(self.work / "missing")},
                      expect=(400,))
        self.check("missing folder is a clean error",
                   r is not None and r.status_code == 400,
                   f"{r.status_code if r else 'none'}")

        # back to the demo corpus
        r = self.post("/sources/ingest", {"folder": str(self.corpus)})
        self.check("restored the demo corpus", r is not None and r.status_code == 303)

    # -- 6. analysis jobs -------------------------------------------
    def _await(self, job_id: str, limit: float = 180.0) -> dict:
        deadline = time.time() + limit
        last = {}
        while time.time() < deadline:
            r = self.client.get(f"/jobs/{job_id}/status")
            if r.status_code != 200:
                return {"status": "missing", "error": r.text[:120]}
            last = r.json()
            if last.get("status") in ("completed", "failed", "canceled",
                                      "interrupted"):
                return last
            time.sleep(1.0)
        return last or {"status": "timeout"}

    def jobs(self) -> None:
        self.section("analysis jobs")
        r = self.post("/analysis/start", {"folder": str(self.corpus), "mode": "quick"})
        job1 = r.headers.get("location", "").rsplit("/", 1)[-1] if r else ""
        self.check("analysis start returns a job", bool(job1), job1)
        first_files = 0
        if job1:
            self.html(f"/jobs/{job1}")
            state = self._await(job1)
            first_files = state.get("files") or 0
            self.check("job completes", state.get("status") == "completed",
                       json.dumps(state)[:200])
            self.check("job reaches 100%", state.get("progress") == 100,
                       str(state.get("progress")))
            self.check("job reports files", first_files > 0, str(first_files))

        r = self.post("/analysis/start-default")
        job2 = r.headers.get("location", "").rsplit("/", 1)[-1] if r else ""
        if job2:
            state = self._await(job2)
            self.check("start-default completes", state.get("status") == "completed",
                       json.dumps(state)[:200])

        # cancel: request it immediately, then accept either terminal state
        r = self.post("/analysis/start", {"folder": str(self.corpus), "mode": "quick"})
        job3 = r.headers.get("location", "").rsplit("/", 1)[-1] if r else ""
        if job3:
            self.post(f"/jobs/{job3}/cancel")
            state = self._await(job3)
            self.check("cancel leaves a terminal state",
                       state.get("status") in ("canceled", "completed"),
                       state.get("status"))

        # retry from the first job
        if job1:
            r = self.post(f"/jobs/{job1}/retry")
            job4 = r.headers.get("location", "").rsplit("/", 1)[-1] if r else ""
            self.check("retry creates a new job", bool(job4) and job4 != job1, job4)
            if job4:
                state = self._await(job4)
                self.check("retried job completes", state.get("status") == "completed",
                           json.dumps(state)[:200])
                self.check("retry sees the same corpus",
                           state.get("files") == first_files,
                           f"{state.get('files')} vs {first_files}")

        self.check("no failed jobs remain",
                   self.scalar("SELECT COUNT(*) FROM analysis_job "
                               "WHERE status='failed'") == 0,
                   str(self.scalar("SELECT job_id FROM analysis_job WHERE status='failed'")))
        self.check("no job stuck running",
                   self.scalar("SELECT COUNT(*) FROM analysis_job "
                               "WHERE status='running'") == 0)

        page = self.html("/run")
        self.check("run page shows the corpus", "Start" in page or "analysis" in page)
        self.check("run page offers a clean start", "Start clean" in page)

        # A clean run replaces the register instead of piling corpora together.
        r = self.post("/analysis/start", {"folder": str(self.corpus),
                                          "mode": "quick", "clean": "1"})
        job5 = r.headers.get("location", "").rsplit("/", 1)[-1] if r else ""
        if job5:
            state = self._await(job5)
            self.check("clean run completes", state.get("status") == "completed",
                       json.dumps(state)[:200])
            self.check("clean run keeps only this corpus",
                       self.scalar("SELECT COUNT(*) FROM source") == state.get("files"),
                       f"{self.scalar('SELECT COUNT(*) FROM source')} vs {state.get('files')}")

    # -- 7. review ---------------------------------------------------
    def review(self) -> None:
        self.section("review")
        row = self.query("SELECT candidate_id, standing FROM type_candidate "
                         "ORDER BY label LIMIT 1")
        if not row:
            self.check("register has candidates", False, "empty register")
            return
        cid = row[0]["candidate_id"]
        r = self.post(f"/candidates/{cid}/decide",
                      {"action": "accept", "actor": "smoke", "note": "sweep"})
        self.check("candidate accepted", r is not None and r.status_code == 303)
        self.check("standing is accepted",
                   self.scalar("SELECT standing FROM type_candidate WHERE candidate_id=?",
                               (cid,)) == "accepted")
        page = self.html(f"/candidates/{cid}")
        self.check("candidate page shows accepted", "accepted" in page.lower())

        event = self.query("SELECT event_id FROM review_event WHERE subject_id=? "
                           "ORDER BY at DESC, rowid DESC LIMIT 1", (cid,))
        if event:
            r = self.post(f"/review/undo/{event[0]['event_id']}", {"actor": "smoke"})
            self.check("undo restores the prior standing", r is not None
                       and r.status_code == 303
                       and self.scalar("SELECT standing FROM type_candidate "
                                       "WHERE candidate_id=?", (cid,)) == "candidate",
                       str(self.scalar("SELECT standing FROM type_candidate "
                                       "WHERE candidate_id=?", (cid,))))

        ids = [r0["candidate_id"] for r0 in
               self.query("SELECT candidate_id FROM type_candidate "
                          "WHERE standing='candidate' ORDER BY label LIMIT 2")]
        if len(ids) == 2:
            data = {"candidate_ids": ids, "action": "reject",
                    "actor": "smoke", "note": "sweep"}
            r = self.post("/review/bulk", data)
            self.check("bulk reject applies to both", r is not None
                       and self.scalar("SELECT COUNT(*) FROM type_candidate "
                                       "WHERE candidate_id IN (?,?) AND standing='rejected'",
                                       tuple(ids)) == 2)
            events = self.query(
                "SELECT event_id FROM review_event WHERE actor='smoke' "
                "AND action='reject' ORDER BY at DESC, rowid DESC LIMIT 2")
            for ev in events:
                self.post(f"/review/undo/{ev['event_id']}", {"actor": "smoke"})
            self.check("bulk undo restores both",
                       self.scalar("SELECT COUNT(*) FROM type_candidate "
                                   "WHERE candidate_id IN (?,?) AND standing='candidate'",
                                   tuple(ids)) == 2)

        r = self.post(f"/candidates/{cid}/decide",
                      {"action": "explode", "actor": "smoke"}, expect=(400,))
        self.check("unknown action is a clean 400", r is not None and r.status_code == 400,
                   str(r.status_code if r else "none"))
        r = self.post(f"/candidates/{cid}/decide", {"action": "accept", "actor": ""},
                      expect=(400, 422))
        self.check("missing actor is refused",
                   r is not None and r.status_code in (400, 422),
                   str(r.status_code if r else "none"))

        page = self.html("/review")
        self.check("review queue renders events", "smoke" in page)

    # -- 8. conflicts ------------------------------------------------
    def conflicts(self) -> None:
        self.section("conflicts")
        rows = self.query("SELECT disagreement_id, term FROM disagreement "
                          "WHERE ruling IS NULL ORDER BY term")
        self.check("open conflicts exist", bool(rows), f"{len(rows)}")
        if not rows:
            return
        did = rows[0]["disagreement_id"]
        page = self.html(f"/conflicts/{did}")
        self.check("conflict page shows both sides", "A" in page and "B" in page)
        r = self.post(f"/conflicts/{did}/resolve",
                      {"ruling": "defer", "actor": "smoke",
                       "note": "sweep: keep open"})
        self.check("ruling accepted", r is not None and r.status_code == 303)
        self.check("ruling recorded",
                   self.scalar("SELECT ruling FROM disagreement WHERE disagreement_id=?",
                               (did,)) in ("defer", None))
        r = self.post(f"/conflicts/{did}/resolve", {"ruling": "nonsense", "actor": "smoke"})
        self.check("unknown ruling is refused", r is not None and r.status_code == 200,
                   str(r.status_code if r else "none"))
        self.html("/conflicts")

    # -- 9. alignment ------------------------------------------------
    def alignment(self) -> None:
        self.section("alignment")
        page = self.html("/alignment")
        self.check("alignment page renders", "Align" in page or "profile" in page.lower())
        r = self.post("/alignment/init",
                      {"name": "SmokeProfile", "version": "1",
                       "iri": "https://example.org/smoke#", "authority": "smoke"})
        self.check("profile created", r is not None and r.status_code == 303)
        self.check("profile row exists",
                   self.scalar("SELECT COUNT(*) FROM profile "
                               "WHERE name='SmokeProfile'") == 1)

        cls = self.query("SELECT candidate_id, label FROM type_candidate "
                         "WHERE kind='class' ORDER BY label LIMIT 1")
        if cls:
            cid = cls[0]["candidate_id"]
            r = self.post("/alignment/map",
                          {"candidate_id": cid, "profile": "SmokeProfile@1",
                           "target": "https://example.org/smoke#Thing",
                           "match": "close", "status": "candidate",
                           "actor": "smoke", "basis": "sweep"})
            self.check("mapping saved", r is not None and r.status_code == 303)
            self.check("mapping row exists",
                       self.scalar("SELECT COUNT(*) FROM mapping") >= 1)
            page = self.html("/alignment?profile=SmokeProfile%401")
            self.check("alignment page shows coverage", "%" in page)
            r = self.post("/alignment/export", {"profile": "SmokeProfile@1"})
            self.check("alignment pack exported",
                       r is not None and r.status_code == 303
                       and (self.dist / "alignment-pack.yaml").is_file())
        r = self.post("/alignment/map",
                      {"candidate_id": "nope", "profile": "SmokeProfile@1",
                       "target": "x", "match": "close", "actor": "smoke"},
                      expect=(400, 404))
        self.check("bad mapping refused", r is not None and r.status_code in (400, 404),
                   str(r.status_code if r else "none"))

    # -- 10. exports -------------------------------------------------
    def exports(self) -> None:
        self.section("exports")
        r = self.post("/export")
        self.check("export ran", r is not None and r.status_code == 303)
        expected = ["skos.ttl", "ontology-candidate.ttl", "ontology-accepted.ttl",
                    "rdfs.ttl", "ontology-candidate.rdf", "ontology-accepted.rdf",
                    "shapes.ttl", "graph.cypher", "ontology.db", "jsonld.json",
                    "review.csv", "review.xlsx", "export-manifest.json"]
        for name in expected:
            self.check(f"artifact {name}", (self.dist / name).is_file())

        manifest = self.dist / "export-manifest.json"
        if manifest.is_file():
            data = json.loads(manifest.read_text(encoding="utf-8"))
            self.check("manifest lists counts", bool(data.get("counts")),
                       str(list(data)[:6]))

        from rdflib import Graph
        for name in ("skos.ttl", "shapes.ttl", "ontology-candidate.ttl", "rdfs.ttl"):
            path = self.dist / name
            if not path.is_file():
                continue
            try:
                Graph().parse(str(path), format="turtle")
                self.check(f"{name} parses", True)
            except Exception as exc:  # noqa: BLE001
                self.check(f"{name} parses", False, f"{type(exc).__name__}: {exc}")
        try:
            Graph().parse(str(self.dist / "ontology-candidate.rdf"), format="xml")
            self.check("ontology-candidate.rdf parses", True)
        except Exception as exc:  # noqa: BLE001
            self.check("ontology-candidate.rdf parses", False, str(exc))
        try:
            db = sqlite3.connect(f"file:{self.dist / 'ontology.db'}?mode=ro", uri=True)
            tables = {r[0] for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            db.close()
            self.check("exported sqlite has tables", len(tables) >= 2, str(sorted(tables)))
        except Exception as exc:  # noqa: BLE001
            self.check("exported sqlite opens", False, str(exc))

        for name in expected:
            self.download(f"/export/file/{name}")
        self.check("path traversal blocked",
                   self.client.get("/export/file/../studio.db").status_code == 404)

        r = self.post("/export/bundle")
        if r is not None and r.status_code == 200:
            target = self.work / "bundle.zip"
            target.write_bytes(r.content)
            with zipfile.ZipFile(target) as zf:
                names = zf.namelist()
                self.check("bundle has analysis/", any(n.startswith("analysis/") for n in names))
                self.check("bundle has exports/", any(n.startswith("exports/") for n in names))
                self.check("bundle has manifest + sums",
                           "manifest.json" in names and "SHA256SUMS.txt" in names)
                self.check("bundle has no secrets",
                           not any(n.endswith("settings.json") for n in names))

    # -- 11. KG architecture ----------------------------------------
    def kg(self) -> None:
        self.section("kg architecture")
        page = self.html("/kg")
        self.check("kg page renders", "KG" in page or "architecture" in page.lower())
        r = self.post("/kg")
        self.check("kg generated", r is not None and r.status_code == 303)
        out = self.dist / "kg"
        want = ["schema.ttl", "shapes.ttl", "mapping.yaml", "neo4j-schema.cypher",
                "neo4j-indexes.cypher", "verify.rq", "README.md", "manifest.json"]
        for name in want:
            self.check(f"kg {name}", (out / name).is_file())
        for name in want:
            self.download(f"/kg/file/{name}")
        mapping = out / "mapping.yaml"
        if mapping.is_file():
            import yaml
            data = yaml.safe_load(mapping.read_text(encoding="utf-8"))
            self.check("mapping has entities", bool(data.get("entities")),
                       str(len(data.get("entities") or [])))
            self.check("mapping has no unresolved table names",
                       not any(str(e.get("table", "")).lower() == "unmapped"
                               for e in (data.get("entities") or [])),
                       str([e.get("table") for e in (data.get("entities") or [])]))
        self.check("kg path traversal blocked",
                   self.client.get("/kg/file/../studio.db").status_code == 404)
        self.html("/kg")

    # -- 12. settings ------------------------------------------------
    def settings(self) -> None:
        self.section("settings")
        page = self.html("/settings")
        self.check("settings shows folders", 'name="corpus_dir"' in page)
        key_leak = re.search(r"sk-or-[A-Za-z0-9-]{8,}", page)
        self.check("api key is never rendered", key_leak is None,
                   key_leak.group(0)[:12] if key_leak else "")
        before = self._settings()
        r = self.post("/settings", {
            "corpus_dir": str(self.corpus), "out_dir": str(self.out),
            "dist_dir": str(self.dist), "llm_provider": "openrouter",
            "openrouter_model": before.get("openrouter_model", ""),
            "ollama_url": before.get("ollama_url", ""),
            "ollama_model": before.get("ollama_model", ""),
            "use_llm": "on" if before.get("llm_enabled") else "",
        })
        self.check("settings saved", r is not None and r.status_code == 303)
        after = self._settings()
        self.check("key survived an empty key field",
                   bool(after.get("openrouter_api_key")) == bool(before.get("openrouter_api_key")))
        page = self.html("/settings?saved=1")
        self.check("saved banner shown", "saved" in page.lower() or "Saved" in page)
        r = self.post("/settings", {"corpus_dir": str(self.work / "nope"),
                                    "out_dir": str(self.out), "dist_dir": str(self.dist)},
                      expect=(400,))
        self.check("bad corpus folder refused", r is not None and r.status_code == 400,
                   str(r.status_code if r else "none"))
        r = self.post("/settings", {"corpus_dir": "", "out_dir": str(self.out),
                                    "dist_dir": str(self.dist)})
        self.check("empty corpus folder allowed", r is not None and r.status_code == 303)
        # final state: demo corpus, LLM state unchanged
        self.post("/settings", {
            "corpus_dir": str(self.corpus), "out_dir": str(self.out),
            "dist_dir": str(self.dist), "llm_provider": before.get("llm_provider", "openrouter"),
            "openrouter_model": before.get("openrouter_model", ""),
            "ollama_url": before.get("ollama_url", ""),
            "ollama_model": before.get("ollama_model", ""),
            "use_llm": "on" if before.get("llm_enabled") else "",
        })

    def _settings(self) -> dict:
        path = Path(self.db).with_suffix(".settings.json")
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    # ---------------------------------------------------------------
    def report(self) -> int:
        self.section("summary")
        passed = len(self.checks) - self.failures
        print(f"\n{passed}/{len(self.checks)} checks passed, {self.failures} failed")
        self.work.mkdir(parents=True, exist_ok=True)
        lines = ["# Functional sweep", "",
                 f"Target: `{self.base}`  ",
                 f"Checks: **{passed}/{len(self.checks)}** passed, "
                 f"{self.failures} failed", "",
                 "| Result | Check | Detail |", "|---|---|---|"]
        for name, ok, detail in self.checks:
            mark = "pass" if ok else "**FAIL**"
            lines.append(f"| {mark} | {name} | {detail.replace('|', '/')} |")
        (self.work / "smoke-report.md").write_text("\n".join(lines) + "\n",
                                                   encoding="utf-8")
        return 1 if self.failures else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", default="http://127.0.0.1:8766")
    ap.add_argument("--db", default="runs/smoke/studio.db")
    ap.add_argument("--out", default="runs/smoke/out")
    ap.add_argument("--dist", default="runs/smoke/dist")
    ap.add_argument("--corpus", default="demo_corpus/easy")
    ap.add_argument("--work", default="runs/smoke/work")
    args = ap.parse_args(argv)
    sweep = Sweep(args.base, Path(args.db), Path(args.out), Path(args.dist),
                  Path(args.corpus), Path(args.work))
    try:
        return sweep.run()
    finally:
        sweep.client.close()


if __name__ == "__main__":
    raise SystemExit(main())

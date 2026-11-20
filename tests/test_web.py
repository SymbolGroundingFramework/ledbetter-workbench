"""P3 web UI tests: routes, evidence panes, ruling form, export button."""
from __future__ import annotations

import io
import os
import re
import sqlite3
import time
import zipfile
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from ledbetter.auth import add_user
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store
from ledbetter.web import create_app

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "sample"


@pytest.fixture()
def env(tmp_path):
    db = tmp_path / "studio.db"
    store = Store(db)
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))
    add_user(store, "admin", "admin", "password123")
    add_user(store, "reviewer", "reviewer", "password123")
    add_user(store, "viewer", "viewer", "password123")
    store.close()
    app = create_app(str(db), str(tmp_path / "dist"))
    client = TestClient(app)
    client.post("/login", data={"name": "admin", "password": "password123"})
    return client, db


def test_job_page_summarizes_the_run(env, tmp_path):
    client, _ = env
    corpus = tmp_path / "summary_corpus"
    corpus.mkdir()
    (corpus / "one.sql").write_text(
        "CREATE TABLE customer (customer_id INTEGER PRIMARY KEY);\n", encoding="utf-8")
    client.app.state.corpus_dir = str(corpus)
    response = client.post("/analysis/start-default", follow_redirects=False)
    location = response.headers["location"]
    for _ in range(150):
        status = client.get(f"{location}/status").json()
        if status["status"] in ("completed", "failed", "canceled", "interrupted"):
            break
        time.sleep(0.1)
    page = client.get(location)
    assert "What this run produced" in page.text
    assert "Corpus:" in page.text
    assert "candidate" in page.text


def test_export_button_also_runs_conformance(env):
    """The page is called Export & Conformance; the button must do both."""
    client, db = env
    response = client.post("/export", follow_redirects=True)
    assert response.status_code == 200
    dist = db.parent / "dist"
    assert (dist / "shapes.ttl").is_file()
    assert (dist / "conformance.json").is_file()
    assert (dist / "conformance-report.md").is_file()
    page = client.get("/export")
    assert "Conformance" in page.text
    assert "Conforms" in page.text or "Does not conform" in page.text


def test_glossary_separates_term_matching_from_entity_resolution(env):
    client, _ = env
    page = client.get("/glossary")
    assert page.status_code == 200
    # Two names for one concept is built; two rows for one entity is not.
    assert "Term matching (type level)" in page.text
    assert "Instance / entity resolution" in page.text
    assert "reads no records" in page.text
    assert "nothing is merged automatically" in page.text


def test_lexicon_page_shows_grounding(env):
    client, db = env
    conn = sqlite3.connect(db)
    conn.execute(
        """INSERT INTO lexicon_entry
           (entry_id, namespace, canonical_id, lemma, part_of_speech, microgloss,
            gloss, source, is_public, status, created_at)
           VALUES ('e1','atlas','en.customer.buyer.noun.atlas','customer','NOUN',
                   'buyer','A person who buys.','private',0,'proposed',datetime('now'))""")
    conn.execute(
        """INSERT INTO term_link
           (term, term_normalized, entry_id, namespace, relation, method,
            confidence, status, definition, alternatives, created_at)
           VALUES ('Customer','customer','e1','atlas','exactMatch',
                   'private_definition',1.0,'proposed','A person who buys.','[]',
                   datetime('now'))""")
    conn.execute(
        """INSERT INTO term_link
           (term, term_normalized, entry_id, namespace, relation, method,
            confidence, status, definition, alternatives, created_at)
           VALUES ('GhostTerm','ghostterm',NULL,NULL,NULL,'no_evidence',0.0,
                   'ghost',NULL,'[]',datetime('now'))""")
    conn.commit()
    conn.close()

    page = client.get("/lexicon")
    assert page.status_code == 200
    assert "en.customer.buyer.noun.atlas" in page.text
    assert "GhostTerm" in page.text
    assert "50%" in page.text, "one bound of two terms is half coverage"


def test_lexicon_page_explains_an_empty_workspace(env):
    client, _ = env
    page = client.get("/lexicon")
    assert page.status_code == 200
    assert "No grounding has run" in page.text
    assert "lb lexicon" in page.text


def test_reconciliation_page_lists_and_decides(env):
    client, db = env
    conn = sqlite3.connect(db)
    conn.execute(
        """INSERT INTO reconcile_proposal
           (proposal_id, term_a, term_b, file_a, file_b, relation, confidence,
            method, status, why, quote_a, quote_b, created_at)
           VALUES ('p1','customer','client','a.sql','b.sql','sameConcept',0.8,
                   'llm-reconcile','proposed','same buyer','q1','q2',datetime('now'))""")
    conn.commit()
    conn.close()

    page = client.get("/reconciliation")
    assert page.status_code == 200
    assert "customer" in page.text and "client" in page.text
    assert "sameConcept" in page.text

    decided = client.post("/reconciliation/p1/decide", data={"status": "accepted"},
                          follow_redirects=True)
    assert decided.status_code == 200
    row = sqlite3.connect(db).execute(
        "SELECT status FROM reconcile_proposal WHERE proposal_id='p1'").fetchone()
    assert row[0] == "accepted"


def test_reconciliation_page_explains_an_empty_workspace(env):
    client, _ = env
    page = client.get("/reconciliation")
    assert page.status_code == 200
    assert "No reconciliation has run" in page.text
    assert "lb reconcile" in page.text


def test_one_click_analyze_uses_configured_folder(env, tmp_path):
    client, _ = env
    corpus = tmp_path / "oneclick"
    corpus.mkdir()
    (corpus / "one.sql").write_text(
        "CREATE TABLE one_click (id INTEGER PRIMARY KEY);\n", encoding="utf-8")
    client.app.state.corpus_dir = str(corpus)
    response = client.post("/analysis/start-default", follow_redirects=False)
    assert response.status_code == 303
    location = response.headers["location"]
    status = None
    for _ in range(100):
        status = client.get(f"{location}/status").json()
        if status["status"] in ("completed", "failed", "canceled", "interrupted"):
            break
        time.sleep(0.1)
    assert status and status["status"] == "completed", status


def test_llm_settings_key_is_never_stored(env, tmp_path, monkeypatch):
    """The key belongs to the environment. The form must not persist it."""
    client, db = env
    out = tmp_path / "llm-out"
    dist = tmp_path / "llm-dist"
    monkeypatch.delenv("OPENROUTER_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr("ledbetter.settings._registry_env", lambda: None)

    response = client.post("/settings", data={
        "corpus_dir": "", "out_dir": str(out), "dist_dir": str(dist),
        "use_llm": "on", "llm_provider": "ollama",
        "openrouter_key": "test-secret-value",
        "openrouter_model": "test/model",
        "ollama_url": "http://127.0.0.1:11434/api/generate",
        "ollama_model": "qwen3:8b",
    }, follow_redirects=True)
    assert response.status_code == 200

    page = client.get("/settings")
    assert "test-secret-value" not in page.text
    assert "OPENROUTER_KEY" in page.text
    settings = (db.parent / "studio.settings.json").read_text(encoding="utf-8")
    assert "test-secret-value" not in settings
    assert "openrouter_api_key" not in settings
    assert '"llm_provider": "ollama"' in settings

    # With the variable present the page says where the key came from.
    monkeypatch.setenv("OPENROUTER_KEY", "test-secret-value")
    page = client.get("/settings")
    assert "Reading" in page.text and "OPENROUTER_KEY" in page.text
    assert "test-secret-value" not in page.text
    assert "...alue" in page.text


def test_kg_architecture_generation(env):
    client, db = env
    response = client.post("/kg", follow_redirects=True)
    assert response.status_code == 200
    assert "schema.ttl" in response.text
    assert "neo4j-schema.cypher" in response.text
    assert "mapping.yaml" in response.text
    assert client.get("/kg/file/schema.ttl").status_code == 200
    mapping = yaml.safe_load(
        (db.parent / "dist" / "kg" / "mapping.yaml").read_text(encoding="utf-8"))
    assert mapping["entities"]
    assert isinstance(mapping["unmapped"], list)


def test_export_bundle_download(env):
    client, _ = env
    assert client.post("/export", follow_redirects=True).status_code == 200
    response = client.post("/export/bundle")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/zip")
    with zipfile.ZipFile(io.BytesIO(response.content)) as zf:
        assert "manifest.json" in zf.namelist()
        assert "SHA256SUMS.txt" in zf.namelist()


def test_demo_mode_skips_signin(env):
    client, db = env
    app = create_app(str(db), str(db.parent / "demo-dist"), demo=True)
    demo = TestClient(app)
    page = demo.get("/sources")
    assert page.status_code == 200
    assert "/analysis/start" in page.text
    assert "Sign in to start analysis" not in page.text


def test_analysis_job_runs_with_progress(env, tmp_path):
    client, _ = env
    corpus = tmp_path / "jobcorpus"
    corpus.mkdir()
    (corpus / "job.sql").write_text(
        "CREATE TABLE job_table (job_id INTEGER PRIMARY KEY);\n", encoding="utf-8")
    response = client.post("/analysis/start", data={"folder": str(corpus)},
                           follow_redirects=False)
    assert response.status_code == 303
    location = response.headers["location"]
    status = None
    for _ in range(100):
        status = client.get(f"{location}/status").json()
        if status["status"] in ("completed", "failed", "canceled", "interrupted"):
            break
        time.sleep(0.1)
    assert status is not None
    assert status["status"] == "completed", status
    assert status["progress"] == 100
    page = client.get(location)
    assert page.status_code == 200
    assert "Analysis run" in page.text


def test_sources_missing_folder_explains_docs(env, tmp_path):
    client, _ = env
    response = client.post("/sources/ingest",
                           data={"folder": str(tmp_path / "does-not-exist")})
    assert response.status_code == 400
    assert "Analysis did not start" in response.text
    assert "/docs/ingest-layout" in response.text


def test_sources_missing_scope_warns(env, tmp_path):
    client, _ = env
    corpus = tmp_path / "unscoped"
    corpus.mkdir()
    (corpus / "one.sql").write_text(
        "CREATE TABLE one (one_id INTEGER PRIMARY KEY);\n", encoding="utf-8")
    response = client.post("/sources/ingest", data={"folder": str(corpus)},
                           follow_redirects=True)
    assert response.status_code == 200
    assert "no declared scope" in response.text
    assert "/docs/ingest-layout" in response.text


def test_pages_render(env):
    client, _ = env
    for path in ("/", "/run", "/kg", "/guide", "/glossary", "/docs", "/docs/readme",
                 "/sources", "/candidates", "/domains", "/systems",
                 "/similarity", "/conflicts", "/gaps", "/export", "/brief",
                 "/settings"):
        response = client.get(path)
        assert response.status_code == 200, path
    assert "Ledbetter Studio" in client.get("/").text
    assert "Provenance" in client.get("/").text
    docs = client.get("/docs/ingest-layout")
    assert docs.status_code == 200
    assert "scope.yaml" in docs.text
    fit = client.get("/docs/pain-points")
    assert fit.status_code == 200
    assert "Fit checklist" in fit.text
    kg = client.get("/docs/knowledge-graph")
    assert kg.status_code == 200
    assert "ABox" in kg.text
    concepts = client.get("/docs/ontology-concepts")
    assert concepts.status_code == 200
    assert "TBox" in concepts.text
    governance = client.get("/docs/ontology-governance")
    assert governance.status_code == 200
    assert "standing" in governance.text.lower()
    triage = client.get("/docs/triage")
    assert triage.status_code == 200
    assert "green" in triage.text.lower()
    bundle_doc = client.get("/docs/ontology-bundle")
    assert bundle_doc.status_code == 200
    assert "SHA256SUMS" in bundle_doc.text
    runs = client.get("/docs/analysis-runs")
    assert runs.status_code == 200
    assert "Quick" in runs.text and "Deep" in runs.text
    architecture = client.get("/docs/architecture")
    assert architecture.status_code == 200
    assert "CLI-first" in architecture.text
    demo = client.get("/docs/demo-walkthrough")
    assert demo.status_code == 200
    assert "Analyze all files" in demo.text


def test_settings_browse_and_file_links(env):
    client, db = env
    root = db.parent
    corpus = root / "corpus_for_settings"
    corpus.mkdir()
    analysis = root / "analysis_out"
    exports = root / "export_out"
    response = client.post("/settings", data={
        "corpus_dir": str(corpus),
        "out_dir": str(analysis),
        "dist_dir": str(exports),
    }, follow_redirects=True)
    assert response.status_code == 200
    assert "Settings saved" in response.text
    assert (root / "studio.settings.json").is_file()
    assert analysis.is_dir() and exports.is_dir()

    response = client.get("/sources")
    assert str(corpus) in response.text

    response = client.get("/browse", params={"path": str(root)})
    assert response.status_code == 200
    assert corpus.name in response.text

    (exports / "skos.ttl").write_text(
        "@prefix skos: <http://www.w3.org/2004/02/skos/core#> .\n", encoding="utf-8")
    response = client.get("/export")
    assert response.status_code == 200
    assert "skos.ttl" in response.text
    assert "/export/file/skos.ttl" in response.text


def test_browse_starts_at_the_drives_not_the_home_folder(env):
    client, _ = env
    page = client.get("/browse")
    assert page.status_code == 200
    assert "This machine" in page.text
    # Every browse page offers a way back to the drive list.
    assert "/browse?target=" in page.text
    if os.name == "nt":
        assert "C:\\" in page.text, "the drive list must show the system drive"
        assert "<th>Drive</th>" in page.text
        drive = client.get("/browse", params={"path": "C:\\"})
        assert drive.status_code == 200
        assert "<th>Folder</th>" in drive.text
        assert "parent folder" in drive.text or "drives" in drive.text
    else:
        # POSIX has no drive letters; the same page must browse from the root.
        root = client.get("/browse", params={"path": "/"})
        assert root.status_code == 200
        assert "<th>Folder</th>" in root.text


def test_browse_target_routes_use_back_to_settings(env):
    client, db = env
    folder = db.parent / "pick_me"
    folder.mkdir()
    page = client.get("/browse", params={"path": str(db.parent), "target": "settings"})
    assert page.status_code == 200
    assert "/settings?corpus_dir=" in page.text
    picked = client.get("/settings", params={"corpus_dir": str(folder)})
    assert str(folder) in picked.text
    assert "Folder selected" in picked.text
    assert "Browse…" in picked.text


def test_browse_reports_a_path_that_does_not_exist(env):
    client, db = env
    missing = db.parent / "definitely-not-here-9f3a"
    page = client.get("/browse", params={"path": str(missing)})
    # A dead end would look broken: the page still renders, warns, and offers
    # the drive list so the user can recover.
    assert page.status_code == 200
    assert "Not a folder on this machine" in page.text
    assert "This machine" not in page.text or "Drives" in page.text


def test_candidate_page_shows_quote(env):
    client, db = env
    conn = sqlite3.connect(db)
    cid, label = conn.execute(
        "SELECT candidate_id, label FROM type_candidate WHERE kind='class' LIMIT 1"
    ).fetchone()
    conn.close()
    response = client.get(f"/candidates/{cid}")
    assert response.status_code == 200
    assert label in response.text
    assert "quote" in response.text.lower()


def test_conflict_page_and_ruling_form(env):
    client, db = env
    conn = sqlite3.connect(db)
    did = conn.execute("SELECT disagreement_id FROM disagreement LIMIT 1").fetchone()[0]
    conn.close()
    page = client.get(f"/conflicts/{did}")
    assert page.status_code == 200
    assert "CLAIM A" in page.text and "Ruling" in page.text

    response = client.post(f"/conflicts/{did}/resolve",
                           data={"ruling": "a_governs", "actor": "D. Okafor",
                                 "note": "UI ruling"},
                           follow_redirects=True)
    assert response.status_code == 200
    conn = sqlite3.connect(db)
    status = conn.execute("SELECT status FROM disagreement WHERE disagreement_id=?",
                          (did,)).fetchone()[0]
    event = conn.execute("SELECT actor FROM review_event ORDER BY rowid DESC LIMIT 1"
                         ).fetchone()[0]
    conn.close()
    assert status == "adjudicated"
    assert event == "D. Okafor"


def test_export_button_projects(env, tmp_path):
    client, _ = env
    response = client.post("/export", follow_redirects=True)
    assert response.status_code == 200
    assert "loss" in response.text.lower()
    assert (tmp_path / "dist" / "skos.ttl").exists()
    assert (tmp_path / "dist" / "loss-report.md").exists()


def test_invalid_ruling_renders_error(env):
    client, db = env
    conn = sqlite3.connect(db)
    did = conn.execute("SELECT disagreement_id FROM disagreement LIMIT 1").fetchone()[0]
    conn.close()
    response = client.post(f"/conflicts/{did}/resolve",
                           data={"ruling": "split", "actor": "D. Okafor"},
                           follow_redirects=True)
    assert response.status_code == 200
    assert "distinct" in response.text.lower()


def test_bulk_review_and_undo(env):
    client, db = env
    assert client.get("/review").status_code == 200
    conn = sqlite3.connect(db)
    ids = [r[0] for r in conn.execute(
        "SELECT candidate_id FROM type_candidate WHERE kind='property' LIMIT 3")]
    conn.close()

    response = client.post("/review/bulk",
                           data={"candidate_ids": ids, "action": "accept",
                                 "actor": "D. Okafor", "note": "bulk"},
                           follow_redirects=True)
    assert response.status_code == 200
    conn = sqlite3.connect(db)
    accepted = conn.execute(
        "SELECT COUNT(*) FROM type_candidate WHERE standing='accepted'").fetchone()[0]
    last_event = conn.execute(
        "SELECT event_id FROM review_event WHERE subject_kind='candidate' "
        "ORDER BY at DESC, rowid DESC LIMIT 1").fetchone()[0]
    conn.close()
    assert accepted == 3

    response = client.post(f"/review/undo/{last_event}",
                           data={"actor": "D. Okafor"}, follow_redirects=True)
    assert response.status_code == 200
    conn = sqlite3.connect(db)
    accepted_after = conn.execute(
        "SELECT COUNT(*) FROM type_candidate WHERE standing='accepted'").fetchone()[0]
    undo_events = conn.execute(
        "SELECT COUNT(*) FROM review_event WHERE action='edit'").fetchone()[0]
    conn.close()
    assert accepted_after == 2
    assert undo_events == 1


def test_alignment_flow(env):
    client, db = env
    page = client.get("/alignment")
    assert page.status_code == 200
    assert "Register a profile" in page.text

    response = client.post("/alignment/init",
                           data={"name": "bfo-cco-subset", "version": "2.0",
                                 "iri": "http://example.org/bfo", "authority": "EA"},
                           follow_redirects=True)
    assert response.status_code == 200

    conn = sqlite3.connect(db)
    cid = conn.execute(
        "SELECT candidate_id FROM type_candidate WHERE kind='class' LIMIT 1").fetchone()[0]
    conn.close()
    response = client.post("/alignment/map",
                           data={"candidate_id": cid,
                                 "profile": "bfo-cco-subset@2.0",
                                 "target": "http://example.org/Entity",
                                 "match": "close", "status": "asserted",
                                 "actor": "D. Okafor", "basis": "test"},
                           follow_redirects=True)
    assert response.status_code == 200
    assert "http://example.org/Entity" in response.text

    response = client.post("/alignment/export",
                           data={"profile": "bfo-cco-subset@2.0"},
                           follow_redirects=True)
    assert response.status_code == 200
    pack = Path(client.app.state.dist_dir) / "alignment-pack.yaml"
    assert pack.exists()
    data = yaml.safe_load(pack.read_text(encoding="utf-8"))
    assert len(data["mappings"]) == 1
    assert data["mappings"][0]["target_iri"] == "http://example.org/Entity"
    assert data["declared_loss"]


def test_roles_gate_mutations(env):
    client, db = env
    conn = sqlite3.connect(db)
    did = conn.execute("SELECT disagreement_id FROM disagreement LIMIT 1").fetchone()[0]
    ids = [r[0] for r in conn.execute(
        "SELECT candidate_id FROM type_candidate WHERE kind='property' LIMIT 2")]
    conn.close()

    client.get("/logout", follow_redirects=True)
    client.post("/login", data={"name": "viewer", "password": "password123"})
    denied = client.post(f"/conflicts/{did}/resolve",
                         data={"ruling": "a_governs", "actor": "viewer"},
                         follow_redirects=False)
    assert denied.status_code == 403

    client.get("/logout", follow_redirects=True)
    client.post("/login", data={"name": "reviewer", "password": "password123"})
    allowed = client.post("/review/bulk",
                          data={"candidate_ids": ids, "action": "accept",
                                "actor": "reviewer"},
                          follow_redirects=True)
    assert allowed.status_code == 200
    export_denied = client.post("/export", follow_redirects=False)
    assert export_denied.status_code == 403


def test_all_rendered_links_resolve(env):
    client, _ = env
    pages = ["/", "/run", "/guide", "/glossary", "/docs", "/sources",
             "/candidates", "/domains", "/systems", "/similarity", "/conflicts",
             "/gaps", "/review", "/alignment", "/export", "/brief", "/settings"]
    seen: set[str] = set()
    bad = []
    for page in pages:
        response = client.get(page)
        assert response.status_code == 200, page
        for href in re.findall(r'href="([^"]+)"', response.text):
            if not href.startswith("/") or href.startswith("//"):
                continue
            path = href.split("#")[0]
            if path == "/logout" or path in seen:
                continue
            seen.add(path)
            check = client.get(path)
            if check.status_code >= 400:
                bad.append((path, check.status_code))
    assert len(seen) >= 30
    assert bad == []


def test_login_failure_and_bootstrap_hint(env):
    client, _ = env
    client.get("/logout", follow_redirects=True)
    response = client.post("/login", data={"name": "admin", "password": "wrong"})
    assert response.status_code == 200
    assert "Invalid" in response.text
    page = client.get("/login")
    assert "lb user add" in page.text


def test_candidates_pagination(env):
    client, _ = env
    page = client.get("/candidates?page=2")
    assert page.status_code == 200
    assert "Showing 51" in page.text
    assert "page=1" in page.text or "previous" in page.text


def test_export_files_are_downloadable(env):
    client, _ = env
    client.post("/export", follow_redirects=True)
    response = client.get("/export/file/skos.ttl")
    assert response.status_code == 200
    assert "skos:Concept" in response.text
    assert client.get("/export/file/..%2Fstudio.db").status_code == 404


def test_sources_ingest_from_web(env, tmp_path):
    client, db = env
    corpus = tmp_path / "extra"
    corpus.mkdir()
    (corpus / "extra.sql").write_text(
        "CREATE TABLE extra_table (extra_id INTEGER PRIMARY KEY);\n",
        encoding="utf-8")
    before = sqlite3.connect(db).execute("SELECT COUNT(*) FROM source").fetchone()[0]
    response = client.post("/sources/ingest", data={"folder": str(corpus)},
                           follow_redirects=True)
    assert response.status_code == 200
    assert "Start analysis" in response.text
    after = sqlite3.connect(db).execute("SELECT COUNT(*) FROM source").fetchone()[0]
    assert after > before
    labels = {r[0] for r in sqlite3.connect(db).execute(
        "SELECT label FROM type_candidate WHERE kind='class'")}
    assert "ExtraTable" in labels


def test_empty_overview_onboarding_text(tmp_path):
    from ledbetter.web import create_app

    client = TestClient(create_app(str(tmp_path / "empty.db"), str(tmp_path / "dist")))
    assert "No corpus registered yet" in client.get("/").text


def test_settings_offers_a_palette_panel(env):
    client, _ = env
    page = client.get("/settings")
    assert page.status_code == 200
    assert "Appearance" in page.text
    for label in ("Steel &amp; Amber", "Signal Red", "Blueprint", "Ledger"):
        assert label in page.text


def test_palette_choice_is_saved_and_rendered(env):
    import json

    client, db = env
    saved = client.post("/settings/theme", data={"theme": "ledger"},
                        follow_redirects=False)
    assert saved.status_code == 303

    settings = json.loads(db.with_suffix(".settings.json").read_text(encoding="utf-8"))
    assert settings["theme"] == "ledger"
    page = client.get("/settings")
    assert 'data-theme="ledger"' in page.text


def test_unknown_palette_falls_back_instead_of_breaking(env):
    client, _ = env
    client.post("/settings/theme", data={"theme": "not-a-palette"})
    page = client.get("/settings")
    assert page.status_code == 200
    assert 'data-theme="steel-amber"' in page.text


def test_white_paper_is_readable_in_app(env):
    client, _ = env
    page = client.get("/docs/ontology-inference")
    assert page.status_code == 200
    assert "terminology is not identity" in page.text.lower()
    assert "investigation loop" in page.text.lower()


def test_domain_pages_show_cross_unit_alignment(tmp_path):
    from ledbetter.pipeline import run_discover, run_ingest
    from ledbetter.store import Store
    from ledbetter.web import create_app

    root = tmp_path / "corpus"
    for unit in ("alpha", "beta"):
        hr = root / "systems" / unit / "departments" / "hr"
        hr.mkdir(parents=True)
        (hr / "schema.sql").write_text(
            "-- A customer is the party that buys.\nCREATE TABLE customer (id INTEGER);\n",
            encoding="utf-8")
    db = tmp_path / "studio.db"
    store = Store(db)
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))
    store.close()

    app = create_app(str(db), str(tmp_path / "dist"), demo=True)
    with TestClient(app) as client:
        index = client.get("/domains")
        assert index.status_code == 200
        assert "Cross-unit matches" in index.text
        detail = client.get("/domains/hr")
        assert detail.status_code == 200
        assert "alpha" in detail.text and "beta" in detail.text
        assert "Same-domain matches across units" in detail.text


def test_business_unit_and_cross_unit_navigation(tmp_path):
    from ledbetter.pipeline import run_discover, run_ingest
    from ledbetter.store import Store
    from ledbetter.web import create_app

    root = tmp_path / "corpus"
    for unit in ("alpha", "beta"):
        hr = root / "systems" / unit / "departments" / "hr"
        hr.mkdir(parents=True)
        (hr / "schema.sql").write_text(
            "-- A customer is the party that buys.\nCREATE TABLE customer (id INTEGER);\n",
            encoding="utf-8")
    db = tmp_path / "studio.db"
    store = Store(db)
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))
    store.close()

    app = create_app(str(db), str(tmp_path / "dist"), demo=True)
    with TestClient(app) as client:
        systems = client.get("/systems")
        assert systems.status_code == 200
        assert "/systems/alpha" in systems.text

        unit = client.get("/systems/alpha")
        assert unit.status_code == 200
        assert "hr" in unit.text.lower()
        assert "Same-domain matches involving this unit" in unit.text

        cross = client.get("/cross-unit")
        assert cross.status_code == 200
        assert "compare units" in cross.text
        assert "hr" in cross.text.lower()


def test_cross_unit_alignment_can_be_decided(tmp_path):
    from ledbetter.pipeline import run_discover, run_ingest
    from ledbetter.store import Store
    from ledbetter.web import create_app

    root = tmp_path / "corpus"
    for unit in ("alpha", "beta"):
        hr = root / "systems" / unit / "departments" / "hr"
        hr.mkdir(parents=True)
        (hr / "schema.sql").write_text(
            "CREATE TABLE employee (id INTEGER PRIMARY KEY);\n", encoding="utf-8")
    db = tmp_path / "studio.db"
    store = Store(db)
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))
    link_id = store.conn.execute("SELECT link_id FROM system_link LIMIT 1").fetchone()[0]
    store.close()

    app = create_app(str(db), str(tmp_path / "dist"), demo=True)
    with TestClient(app) as client:
        response = client.post(f"/cross-unit/{link_id}/decide",
                               data={"status": "accepted"}, follow_redirects=False)
        assert response.status_code == 303
        page = client.get("/cross-unit")
        assert page.status_code == 200
    store = Store(db)
    assert store.conn.execute(
        "SELECT status FROM system_link WHERE link_id=?", (link_id,)).fetchone()[0] == "accepted"
    store.close()


def test_provenance_page_traces_a_term(env):
    client, _ = env
    page = client.get("/provenance?term=customer")
    assert page.status_code == 200
    assert "Inference provenance" in page.text
    assert "Business lineage" in page.text


def test_table_alignment_page_renders(tmp_path):
    from ledbetter.pipeline import run_discover, run_ingest
    from ledbetter.store import Store
    from ledbetter.web import create_app

    root = tmp_path / "corpus"
    for unit, table, cols in (
            ("alpha", "employee", "first_name TEXT, email_address TEXT"),
            ("beta", "staff", "given_name TEXT, email_address TEXT")):
        folder = root / "systems" / unit / "departments" / "hr"
        folder.mkdir(parents=True)
        (folder / "schema.sql").write_text(
            f"CREATE TABLE {table} ({cols});\n", encoding="utf-8")
    db = tmp_path / "studio.db"
    store = Store(db)
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))
    store.close()

    app = create_app(str(db), str(tmp_path / "dist"), demo=True)
    with TestClient(app) as client:
        page = client.get("/table-alignment")
    assert page.status_code == 200
    assert "employee" in page.text and "staff" in page.text


def test_table_alignment_page_shows_proposals_and_decides(tmp_path, monkeypatch):
    from ledbetter import tablematch
    from ledbetter.llm_extract import LLMOptions
    from ledbetter.pipeline import run_discover, run_ingest
    from ledbetter.store import Store
    from ledbetter.web import create_app

    canned = ('<answer>{"relationship":"overlapping","confidence":0.7,'
              '"why":"same shape","conditions":[],"differences":[]}</answer>')
    monkeypatch.setattr("ledbetter.tablematch.run_resilient",
                        lambda *args, **kwargs: (canned, None, False))
    root = tmp_path / "corpus"
    for unit, table, cols in (
            ("alpha", "employee", "first_name TEXT, email_address TEXT"),
            ("beta", "staff", "given_name TEXT, email_address TEXT")):
        folder = root / "systems" / unit / "departments" / "hr"
        folder.mkdir(parents=True)
        (folder / "schema.sql").write_text(
            f"CREATE TABLE {table} ({cols});\n", encoding="utf-8")
    db = tmp_path / "studio.db"
    store = Store(db)
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))
    tablematch.adjudicate(store, LLMOptions(enabled=True, model="stub"),
                          tmp_path / "out", limit=2)
    match_id = store.table_matches()[0]["match_id"]
    store.close()

    app = create_app(str(db), str(tmp_path / "dist"), demo=True)
    with TestClient(app) as client:
        page = client.get("/table-alignment")
        assert page.status_code == 200
        assert "Proposals" in page.text
        response = client.post(f"/table-alignment/{match_id}/decide",
                               data={"status": "accepted"}, follow_redirects=False)
        assert response.status_code == 303
    store = Store(db)
    assert store.conn.execute(
        "SELECT status FROM table_match WHERE match_id=?", (match_id,)).fetchone()[0] == "accepted"
    store.close()


def test_table_pair_detail_page_renders_conditions(tmp_path, monkeypatch):
    from ledbetter import tablematch
    from ledbetter.llm_extract import LLMOptions
    from ledbetter.pipeline import run_discover, run_ingest
    from ledbetter.store import Store
    from ledbetter.web import create_app

    canned = ('<answer>{"relationship":"conditional","confidence":0.8,'
              '"why":"same record","conditions":["start_date is hire date"],'
              '"differences":["names differ"]}</answer>')
    monkeypatch.setattr("ledbetter.tablematch.run_resilient",
                        lambda *args, **kwargs: (canned, None, False))
    root = tmp_path / "corpus"
    for unit, table, cols in (
            ("alpha", "employee", "first_name TEXT, email_address TEXT"),
            ("beta", "staff", "given_name TEXT, email_address TEXT")):
        folder = root / "systems" / unit / "departments" / "hr"
        folder.mkdir(parents=True)
        (folder / "schema.sql").write_text(
            f"CREATE TABLE {table} ({cols});\n", encoding="utf-8")
    db = tmp_path / "studio.db"
    store = Store(db)
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))
    tablematch.adjudicate(store, LLMOptions(enabled=True, model="stub"),
                          tmp_path / "out", limit=2)
    match_id = store.table_matches()[0]["match_id"]
    store.close()

    app = create_app(str(db), str(tmp_path / "dist"), demo=True)
    with TestClient(app) as client:
        page = client.get(f"/table-alignment/{match_id}")
        assert page.status_code == 200
        assert "start_date is hire date" in page.text
        assert "employee" in page.text and "staff" in page.text
        assert "Decision" in page.text


def test_search_page_renders_and_filters(env):
    client, _ = env
    page = client.get("/search?q=customer")
    assert page.status_code == 200
    assert "Candidates" in page.text
    empty = client.get("/search?q=")
    assert empty.status_code == 200


def test_calibration_page_renders(env):
    client, _ = env
    page = client.get("/calibration")
    assert page.status_code == 200
    assert "Calibration" in page.text
    assert "Policy dry run" in page.text


def test_pattern_review_bulk_post(env):
    client, _ = env
    page = client.get("/reconciliation")
    assert page.status_code == 200
    assert "Pattern review" in page.text
    response = client.post("/reconciliation/bulk",
                           data={"status": "accepted", "scope": "reconcile",
                                 "relation": "sameConcept", "min_confidence": "0.0"},
                           follow_redirects=True)
    assert response.status_code == 200


def test_calibration_policy_actions(env):
    client, _ = env
    page = client.get("/calibration")
    assert "Provisional decisions" in page.text
    applied = client.post("/calibration/apply", follow_redirects=False)
    assert applied.status_code == 303
    revoked = client.post("/calibration/revoke", follow_redirects=False)
    assert revoked.status_code == 303


def test_calibration_enforce_route(env):
    client, _ = env
    assert client.post("/calibration/enforce", follow_redirects=False).status_code == 303
    page = client.get("/calibration")
    assert "Audit status" in page.text


def test_reconciliation_shows_priority_queue(env):
    from ledbetter.store import Store

    client, db = env
    store = Store(str(db))
    store.conn.execute(
        """INSERT INTO reconcile_proposal
           (proposal_id, term_a, term_b, file_a, file_b, relation, confidence,
            method, status, why, created_at)
           VALUES ('queue-1','customer','client','a.sql','b.sql','sameConcept',
                   0.62,'test','proposed','', '2026-11-12')""")
    store.conn.commit()
    store.close()
    page = client.get("/reconciliation")
    assert page.status_code == 200
    assert "Priority queue" in page.text
    assert "customer" in page.text and "client" in page.text


def test_releases_page_and_publish(env):
    client, _ = env
    page = client.get("/releases")
    assert page.status_code == 200
    made = client.post("/releases", data={"label": "test release"},
                       follow_redirects=False)
    assert made.status_code == 303
    listed = client.get("/releases")
    assert "test release" in listed.text


def test_match_review_page(env):
    client, _ = env
    page = client.get("/matches")
    assert page.status_code == 200
    assert "Match review" in page.text


def test_welcome_page_renders(env):
    client, _ = env
    page = client.get("/welcome")
    assert page.status_code == 200
    assert "Ledbetter Workbench" in page.text
    assert "pain it removes" in page.text


def test_demo_data_page_renders(env):
    client, _ = env
    page = client.get("/demo-data")
    assert page.status_code == 200
    assert "Demo data" in page.text
    assert "Conglomerate" in page.text


def test_api_schema_is_published_and_separate_from_product_docs(env):
    client, _ = env
    schema = client.get("/openapi.json")
    assert schema.status_code == 200
    assert "openapi" in schema.json()
    assert client.get("/api/docs").status_code == 200
    # product documentation still owns /docs
    docs = client.get("/docs")
    assert docs.status_code == 200
    assert "Documentation" in docs.text or "Guides" in docs.text

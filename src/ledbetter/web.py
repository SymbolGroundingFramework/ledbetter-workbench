"""Local web UI (SPEC §12): FastAPI + Jinja, one store, no logic duplication."""
from __future__ import annotations

import json
import os
import secrets
from pathlib import Path
from urllib.parse import quote, urlencode

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from . import __version__
from . import settings as app_settings
from .alignment import (MATCH_TYPES, STATUSES, coverage, ensure_profile,
                        export_pack, find_profile, mappings, profiles,
                        set_mapping)
from .auth import allowed, authenticate, get_user
from .bundle import build_bundle
from .domains import domain_tables, list_domains
from .jobs import (cancel_job, create_job, get_job, mark_interrupted,
                   start_thread)
from .kg import generate as generate_kg
from .demo import seed as seed_demo
from .docs import get as get_doc, index as doc_index, render as render_doc
from .exporters import run_export
from .ingest import undeclared_scope
from .pipeline import run_discover, run_ingest
from .provenance import audit
from .review import (RULINGS, bulk_decide, decide_candidate, resolve,
                     undo_event)
from .similarity import similar_pairs
from .calibration import (apply as apply_policy, audit_metrics, audit_sample,
                          audit_status, enforce as enforce_audit,
                          plan as calibration_plan, report as calibration_report,
                          revoke as revoke_policy)
from .review_ops import (bulk as bulk_review, preview as preview_review,
                          queue as ranked_queue)
from . import org as org_tree
from . import rollups as rollup_ops
from . import (axioms as axiom_store, codesystems, demodata, guardrails,
               instances as inst, lint as onto_lint, methodology, mine as miner,
               ontology as onto, reasoning, relrules, synonyms, taxonomy,
               triage, ums, vocab, workspaces as ws)
from .releases import create as create_release, diff as diff_releases, snapshots as list_releases
from .search import search as run_search
from .reconcile import (decide as reconcile_decide,
                        proposals as reconcile_proposals,
                        questions as reconcile_questions)
from .concepts import build_concepts
from .prov import lineage_trace, stale as stale_evidence, trace as prov_trace
from .store import Store
from .validate import run_validate
from .tablematch import (decide as decide_table_match, detail as table_match_detail,
                          suggest as table_suggestions)
from .systems import (cross_unit_summary, decide as decide_link, domain_detail,
                      matrix as system_matrix,
                      domain_summary, unit_detail,
                      links as system_links, overview as system_overview,
                      same_domain_links)

TEMPLATES = Path(__file__).parent / "templates"
RULING_LABELS = {
    "a_governs": "A governs",
    "b_governs": "B governs",
    "split": "Split into two concepts",
    "supersede": "Supersede (later version wins)",
    "scope_partition": "Scope-partition (both, in domains)",
    "defer": "Defer / escalate",
}


def _safe_next(value: str | None, default: str = "/") -> str:
    """Only local paths are valid return destinations."""
    if value and value.startswith("/") and not value.startswith("//"):
        return value
    return default


def _run_summary(out_dir: Path) -> dict | None:
    """Counts, evidence, LLM outcome, and corpus changes for a finished run."""
    run = out_dir / "run.json"
    if not run.is_file():
        return None
    try:
        data = json.loads(run.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    changes = None
    change_file = out_dir / "changes.json"
    if change_file.is_file():
        try:
            changes = json.loads(change_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            changes = None
    return {
        "run_id": data.get("run_id"),
        "counts": data.get("counts") or {},
        "provenance": data.get("provenance") or {},
        "llm": data.get("llm"),
        "changes": changes,
    }


def _drive_roots() -> list[dict]:
    """Every readable root on this machine, so browsing starts at the disk."""
    roots: list[str] = []
    if os.name == "nt":
        for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            root = f"{letter}:\\"
            if os.path.exists(root):
                roots.append(root)
    else:
        roots.append("/")
    return [{"name": r, "path": r, "url": quote(r)} for r in roots]


def _session_secret(db_path: str) -> str:
    if os.environ.get("LB_SECRET"):
        return os.environ["LB_SECRET"]
    path = Path(db_path).parent / ".session-secret"
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    secret = secrets.token_hex(32)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(secret, encoding="utf-8")
    return secret


def _settings_path(db_path: str) -> Path:
    return Path(db_path).with_suffix(".settings.json")


def _load_settings(db_path: str) -> dict:
    return app_settings.load(db_path)


def _save_settings(db_path: str, settings: dict) -> None:
    app_settings.save(db_path, settings)


def create_app(db_path: str = "studio.db", dist_dir: str = "dist",
               out_dir: str = "out", demo: bool = False) -> FastAPI:
    app = FastAPI(title="Ledbetter Workbench", version="0.2.0",
              docs_url="/api/docs", redoc_url=None,
              openapi_url="/openapi.json")
    app.add_middleware(SessionMiddleware, secret_key=_session_secret(db_path),
                       same_site="lax", https_only=False)

    @app.middleware("http")
    async def no_stale_html(request: Request, call_next):
        response = await call_next(request)
        if response.headers.get("content-type", "").startswith("text/html"):
            response.headers["Cache-Control"] = "no-store, max-age=0"
        return response
    settings = _load_settings(db_path)
    app.state.db_path = str(db_path)
    app.state.demo = bool(demo)
    app.state.dist_dir = settings.get("dist_dir") or str(dist_dir)
    app.state.out_dir = settings.get("out_dir") or str(out_dir)
    app.state.corpus_dir = settings.get("corpus_dir") or ""
    templates = Jinja2Templates(directory=str(TEMPLATES))
    try:
        boot = Store(app.state.db_path)
        mark_interrupted(app.state.db_path)
        boot.close()
    except Exception:
        pass

    def store() -> Store:
        return Store(app.state.db_path)

    def current_user(request: Request):
        name = request.session.get("user")
        if not name:
            if app.state.demo:
                return {"user_id": "demo", "name": "demo", "role": "admin"}
            return None
        s = store()
        try:
            return get_user(s, name)
        finally:
            s.close()

    def require(request: Request, minimum: str = "reviewer"):
        user = current_user(request)
        if user is None:
            raise HTTPException(401, "sign in required")
        if not allowed(user["role"], minimum):
            raise HTTPException(403, f"role '{user['role']}' cannot perform this action")
        return user

    def render(request: Request, name: str, **context):
        status_code = context.pop("status_code", 200)
        context.setdefault("active", "")
        context.setdefault("rulings", [(r, RULING_LABELS[r]) for r in RULINGS])
        context.setdefault("user", current_user(request))
        context.setdefault(
            "theme",
            app_settings.theme_or_default(
                _load_settings(app.state.db_path).get("theme")))
        try:
            _s = store()
            try:
                context.setdefault("workspace", ws.current(_s))
                _all = ws.workspaces(_s)
                for _w in _all:
                    _w["label"] = ws.label(_w["name"])
                context.setdefault("workspaces", _all)
                context.setdefault("source_total", sum(w["sources"] for w in _all))
            finally:
                _s.close()
        except Exception:  # noqa: BLE001 - workspace is context, never a gate
            context.setdefault("workspace", "default")
            context.setdefault("workspaces", [])
        try:
            _settings = _load_settings(app.state.db_path)
            context.setdefault("llm", app_settings.llm_status(_settings))
            context.setdefault("llm_banner_hidden",
                               bool(_settings.get("llm_banner_dismissed")))
        except Exception:  # noqa: BLE001 - never gate a page on settings
            context.setdefault("llm", {"configured": False, "reason": ""})
            context.setdefault("llm_banner_hidden", True)
        return templates.TemplateResponse(request=request, name=name,
                                          context=context, status_code=status_code)

    @app.get("/guide", response_class=HTMLResponse)
    def guide(request: Request):
        return render(request, "guide.html", active="guide", crumb="Guide")

    @app.get("/glossary", response_class=HTMLResponse)
    def glossary(request: Request):
        return render(request, "glossary.html", active="glossary", crumb="Glossary")

    @app.get("/docs", response_class=HTMLResponse)
    def docs_page(request: Request):
        return render(request, "docs.html", active="docs", crumb="Documentation",
                      docs=doc_index())

    @app.get("/docs/{slug}", response_class=HTMLResponse)
    def doc_page(request: Request, slug: str):
        entry = get_doc(slug)
        if entry is None:
            raise HTTPException(404, "document not found")
        try:
            body = render_doc(entry)
        except FileNotFoundError:
            raise HTTPException(404, "document file is not bundled")
        return render(request, "doc.html", active="docs", crumb=entry["title"],
                      doc=entry, body=body)

    @app.get("/login", response_class=HTMLResponse)
    def login_page(request: Request):
        return render(request, "login.html", crumb="Sign in",
                      error=None, next=_safe_next(request.query_params.get("next")))

    @app.post("/login")
    def login(request: Request, name: str = Form(...),
              password: str = Form(...), next: str = Form("/")):
        s = store()
        try:
            user = authenticate(s, name, password)
        finally:
            s.close()
        if user is None:
            return render(request, "login.html", crumb="Sign in",
                          error="Invalid name or password", next=_safe_next(next))
        request.session["user"] = user["name"]
        request.session["role"] = user["role"]
        return RedirectResponse(url=_safe_next(next), status_code=303)

    @app.get("/logout")
    def logout(request: Request):
        request.session.clear()
        return RedirectResponse(url="/login", status_code=303)

    @app.get("/", response_class=HTMLResponse)
    def overview(request: Request):
        s = store()
        try:
            counts = s.counts()
            prov = audit(s)
            roles = s.conn.execute(
                "SELECT role, COUNT(*) n FROM source_table GROUP BY role ORDER BY role"
            ).fetchall()
            sources = s.sources()[:6]
            conflicts = s.disagreements()[:5]
            return render(request, "overview.html", active="overview",
                          crumb="Overview", counts=counts, prov=prov,
                          roles=roles, sources=sources, conflicts=conflicts)
        finally:
            s.close()

    @app.get("/rollups", response_class=HTMLResponse)
    def rollups_page(request: Request):
        s = store()
        try:
            rollup_ops.propose(s)
            items = rollup_ops.proposals(s)
        finally:
            s.close()
        return render(request, "rollups.html", active="rollups",
                      crumb="Rollups", rollups=items)

    @app.post("/rollups/{rollup_id}/decide")
    def rollups_decide(request: Request, rollup_id: str,
                       status: str = Form(...)):
        require(request, "reviewer")
        s = store()
        try:
            try:
                rollup_ops.decide(s, rollup_id, status)
            except ValueError as exc:
                raise HTTPException(400, str(exc))
        finally:
            s.close()
        return RedirectResponse(url="/rollups", status_code=303)

    @app.get("/releases", response_class=HTMLResponse)
    def releases_page(request: Request):
        base = dist_dir
        items = list_releases(base)
        comparison = diff_releases(items[1], items[0]) if len(items) >= 2 else None
        return render(request, "releases.html", active="releases",
                      crumb="Releases", snapshots=items, comparison=comparison)

    @app.post("/releases")
    def releases_create(request: Request, label: str = Form("")):
        require(request, "admin")
        s = store()
        try:
            create_release(s, dist_dir, label=label.strip()[:80])
        finally:
            s.close()
        return RedirectResponse(url="/releases", status_code=303)

    @app.post("/export/ums")
    def export_ums(request: Request):
        require(request, "reviewer")
        from pathlib import Path as _P
        s = store()
        try:
            out = _P("out/ums")
            candidates = ums.write_candidates(s, out)
            # descriptor for the first DDL source that has tables
            row = s.conn.execute(
                "SELECT source_id, system FROM source_table LIMIT 1").fetchone()
            descriptor = None
            if row:
                descriptor = ums.write_descriptor(s, row["source_id"], out,
                                                  row["system"] or "")
        finally:
            s.close()
        return render(request, "ums_done.html", active="export",
                      crumb="UMS export", candidates=str(candidates),
                      descriptor=str(descriptor) if descriptor else None)

    @app.get("/query", response_class=HTMLResponse)
    def query_page(request: Request):
        q = (request.query_params.get("q") or "").strip()
        s = store()
        try:
            result = reasoning.run_query(s, q) if q else None
            competency = reasoning.answer_competency(s)
            derived = reasoning.derived_facts(s)
        finally:
            s.close()
        return render(request, "query.html", active="query", crumb="Query",
                      result=result, q=q, samples=reasoning.SAMPLE_QUERIES,
                      competency=competency, derived=derived)

    @app.get("/methodology", response_class=HTMLResponse)
    def methodology_page(request: Request):
        s = store()
        try:
            stages = methodology.stages(s)
            questions = methodology.questions(s)
        finally:
            s.close()
        return render(request, "methodology.html", active="methodology",
                      crumb="Methodology", stages=stages, questions=questions)

    @app.post("/methodology/questions")
    def methodology_add_question(request: Request, text: str = Form(...)):
        require(request, "reviewer")
        s = store()
        try:
            try:
                methodology.add_question(s, text)
            except ValueError as exc:
                raise HTTPException(400, str(exc))
        finally:
            s.close()
        return RedirectResponse(url="/methodology", status_code=303)

    @app.post("/methodology/questions/{question_id}/answer")
    def methodology_answer_question(request: Request, question_id: str):
        require(request, "reviewer")
        s = store()
        try:
            try:
                methodology.answer_with_query(s, question_id)
            except ValueError as exc:
                raise HTTPException(404, str(exc)) from exc
        finally:
            s.close()
        return RedirectResponse(url="/methodology", status_code=303)

    @app.post("/methodology/questions/{question_id}/check")
    def methodology_check_question(request: Request, question_id: str):
        require(request, "reviewer")
        s = store()
        try:
            try:
                methodology.check_question(s, question_id)
            except ValueError as exc:
                raise HTTPException(404, str(exc)) from exc
        finally:
            s.close()
        return RedirectResponse(url="/methodology", status_code=303)

    @app.get("/lint", response_class=HTMLResponse)
    def lint_page(request: Request):
        s = store()
        try:
            findings = onto_lint.lint(s)
            summary = onto_lint.summary(findings)
        finally:
            s.close()
        return render(request, "lint.html", active="lint", crumb="Ontology lint",
                      findings=findings, summary=summary)

    @app.get("/axioms", response_class=HTMLResponse)
    def axioms_page(request: Request):
        s = store()
        try:
            items = axiom_store.axioms(s, include_deprecated=True)
            summary = axiom_store.summary(s)
        finally:
            s.close()
        return render(request, "axioms.html", active="axioms", crumb="Axioms",
                      axioms=items, summary=summary)

    @app.post("/axioms/{axiom_id}/decide")
    def axioms_decide(request: Request, axiom_id: str, status: str = Form(...)):
        require(request, "reviewer")
        s = store()
        try:
            try:
                axiom_store.decide(s, axiom_id, status)
            except ValueError as exc:
                raise HTTPException(400, str(exc)) from exc
        finally:
            s.close()
        return RedirectResponse(url="/axioms", status_code=303)

    @app.get("/taxonomy", response_class=HTMLResponse)
    def taxonomy_page(request: Request):
        s = store()
        try:
            data = taxonomy.build(s)
        finally:
            s.close()
        return render(request, "taxonomy.html", active="taxonomy",
                      crumb="Taxonomy", links=data["links"],
                      unresolved=data.get("unresolved", []),
                      negated=data["negated"])

    @app.get("/code-systems", response_class=HTMLResponse)
    def code_systems_page(request: Request):
        s = store()
        try:
            systems = codesystems.systems(s)
            anchors = codesystems.anchors(s)
        finally:
            s.close()
        return render(request, "code_systems.html", active="code-systems",
                      crumb="Code systems", systems=systems, anchors=anchors)

    @app.post("/code-systems/register")
    def code_systems_register(request: Request, name: str = Form(...),
                              version: str = Form("")):
        require(request, "reviewer")
        s = store()
        try:
            codesystems.register_system(s, name.strip(), version.strip())
        finally:
            s.close()
        return RedirectResponse(url="/code-systems", status_code=303)

    @app.get("/vocabulary", response_class=HTMLResponse)
    def vocabulary_page(request: Request):
        s = store()
        try:
            proposals = vocab.crosswalk_proposals(s)
            reference = onto.concepts(s, "accepted")
            reference = [c for c in reference if c["source"] == "schema.org"]
        finally:
            s.close()
        return render(request, "vocabulary.html", active="vocabulary",
                      crumb="Vocabulary", proposals=proposals,
                      reference=reference)

    @app.post("/vocabulary/import")
    def vocabulary_import(request: Request):
        require(request, "reviewer")
        s = store()
        try:
            vocab.import_reference(s)
        finally:
            s.close()
        return RedirectResponse(url="/vocabulary", status_code=303)

    @app.get("/instances", response_class=HTMLResponse)
    def instances_page(request: Request):
        concept = (request.query_params.get("concept") or "").strip()
        s = store()
        try:
            counts = inst.concepts_with_counts(s)
            items = inst.instances(s, concept)
            total = inst.count(s)
            edges = inst.edges(s, 100)
            edge_total = inst.edge_count(s)
        finally:
            s.close()
        return render(request, "instances.html", active="instances",
                      crumb="Instances", counts=counts, items=items,
                      concept=concept, total=total, edges=edges,
                      edge_total=edge_total)

    @app.post("/instances/link")
    def instances_link(request: Request):
        require(request, "reviewer")
        s = store()
        try:
            inst.link_instances(s)
        finally:
            s.close()
        return RedirectResponse(url="/instances", status_code=303)

    @app.post("/instances/populate")
    def instances_populate(request: Request):
        require(request, "reviewer")
        s = store()
        try:
            inst.populate(s)
        finally:
            s.close()
        return RedirectResponse(url="/instances", status_code=303)

    @app.get("/guardrails", response_class=HTMLResponse)
    def guardrails_page(request: Request):
        s = store()
        try:
            result = guardrails.validate(s)
        finally:
            s.close()
        return render(request, "guardrails.html", active="guardrails",
                      crumb="Guardrails", result=result)

    @app.get("/demo", response_class=HTMLResponse)
    def demo_page(request: Request):
        return render(request, "demo.html", active="demo", crumb="Demo walkthrough")

    @app.get("/demo-data", response_class=HTMLResponse)
    def demo_data_page(request: Request):
        try:
            items = demodata.catalog("demo_corpus")
        except Exception:  # noqa: BLE001
            items = []
        return render(request, "demo_data.html", active="demo-data",
                      crumb="Demo data", items=items,
                      corpus_labels={name: ws.label(name)
                                     for name in ws.LABELS})

    @app.post("/workspace")
    def workspace_switch(request: Request, name: str = Form(...)):
        require(request, "viewer")     # switching the corpus is a signed-in action
        s = store()
        try:
            # A stale bookmark or a hand-edited form must not leave the app
            # pointed at a corpus that does not exist: unknown names are ignored
            # and the current workspace stands.
            known = {w["name"] for w in ws.workspaces(s)}
            if name == ws.ALL or name in known:
                ws.set_current(s, name)
        finally:
            s.close()
        return RedirectResponse(url=request.headers.get("referer", "/"), status_code=303)

    @app.get("/welcome", response_class=HTMLResponse)
    def welcome_page(request: Request):
        return render(request, "welcome.html", active="welcome", crumb="Welcome")

    @app.get("/ontology", response_class=HTMLResponse)
    def ontology_page(request: Request):
        s = store()
        try:
            accepted_concepts = onto.concepts(s, "accepted")
            proposed_concepts = onto.concepts(s, "proposed")
            accepted_pred = onto.predicates(s, "accepted")
            proposed_pred = onto.predicates(s, "proposed")
            accepted_rules = onto.rules(s, "accepted")
            proposed_rules = onto.rules(s, "proposed")
            summary = onto.overview(s)
        finally:
            s.close()
        return render(request, "ontology.html", active="ontology",
                      crumb="Ontology", summary=summary,
                      promoted=request.query_params.get("promoted") or "",
                      accepted_concepts=accepted_concepts,
                      proposed_concepts=proposed_concepts,
                      accepted_pred=accepted_pred, proposed_pred=proposed_pred,
                      accepted_rules=accepted_rules, proposed_rules=proposed_rules)

    @app.get("/ontology/concept/{concept_id}", response_class=HTMLResponse)
    def concept_detail_page(request: Request, concept_id: str):
        s = store()
        try:
            view = onto.detail(s, concept_id)
            if view is not None:
                view["acceptance"] = onto.acceptance_provenance(s, concept_id)
        finally:
            s.close()
        if view is None:
            raise HTTPException(404, "concept not found")
        return render(request, "concept_detail.html", active="ontology",
                      crumb=f"Ontology / {view['concept']['label']}", view=view)

    @app.post("/ontology/promote")
    def ontology_promote(request: Request):
        require(request, "reviewer")
        s = store()
        try:
            nconcepts = onto.promote_concepts(s)
            npred = onto.promote_predicates(s)
            nrules = onto.promote_rules(s)
        finally:
            s.close()
        return RedirectResponse(
            url=f"/ontology?promoted={nconcepts},{npred},{nrules}", status_code=303)

    @app.post("/ontology/mine")
    def ontology_mine(request: Request):
        require(request, "reviewer")
        _opts = _analysis_llm()
        if _opts is None:
            return RedirectResponse(url="/ontology?llm=off", status_code=303)
        s = store()
        try:
            opts = _opts
            totals = miner.mine_prose(s, opts, app.state.out_dir
                                      if hasattr(app.state, "out_dir") else "out")
        finally:
            s.close()
        return RedirectResponse(url="/ontology", status_code=303)

    @app.post("/ontology/concept/{concept_id}/kind")
    def concept_set_kind(request: Request, concept_id: str,
                         kind: str = Form(...)):
        require(request, "reviewer")
        s = store()
        try:
            try:
                onto.set_concept_kind(s, concept_id, kind)
            except ValueError as exc:
                raise HTTPException(400, str(exc)) from exc
        finally:
            s.close()
        return RedirectResponse(url=f"/ontology/concept/{concept_id}",
                                status_code=303)

    @app.post("/ontology/concept/{concept_id}/curate")
    def concept_curate(request: Request, concept_id: str,
                       definition: str = Form(...)):
        require(request, "reviewer")
        s = store()
        try:
            onto.curate(s, concept_id, definition)
        finally:
            s.close()
        return RedirectResponse(url=f"/ontology/concept/{concept_id}",
                                status_code=303)

    @app.post("/ontology/{kind}/{item_id}/decide")
    def ontology_decide(request: Request, kind: str, item_id: str,
                        status: str = Form(...)):
        require(request, "reviewer")
        s = store()
        try:
            try:
                onto.decide(s, kind, item_id, status)
            except ValueError as exc:
                raise HTTPException(400, str(exc))
        finally:
            s.close()
        return RedirectResponse(url="/ontology", status_code=303)

    @app.get("/relationships", response_class=HTMLResponse)
    def relationships_page(request: Request, status: str = ""):
        s = store()
        try:
            structural = relrules.structure(s)
            inferred = relrules.infer_relationships(s)
            all_predicates = onto.predicates(s)
            counts = {}
            for predicate in all_predicates:
                key = predicate["status"]
                counts[key] = counts.get(key, 0) + 1
            predicates = [x for x in all_predicates
                          if not status or x["status"] == status]
        finally:
            s.close()
        return render(request, "relationships.html", active="relationships",
                      crumb="Relationships", structural=structural,
                      candidates=predicates, inferred_count=len(inferred),
                      status=status, counts=counts)

    @app.post("/ontology/bulk")
    def ontology_bulk(request: Request, kind: str = Form(...),
                      status: str = Form(...),
                      ids: list[str] = Form(default=[])):
        """Decide many items at once. One actor, one review event each."""
        require(request, "reviewer")
        if kind not in ("concept", "predicate", "rule"):
            raise HTTPException(400, f"unknown kind: {kind}")
        if not ids:
            return RedirectResponse(url=request.headers.get("referer", "/ontology"),
                                    status_code=303)
        s = store()
        decided = 0
        try:
            for item_id in ids:
                try:
                    onto.decide(s, kind, item_id, status)
                    decided += 1
                except ValueError:
                    continue      # a stale id is skipped, never invented
        finally:
            s.close()
        target = request.headers.get("referer") or "/ontology"
        return RedirectResponse(url=target, status_code=303)

    @app.get("/rules", response_class=HTMLResponse)
    def rules_page(request: Request):
        s = store()
        try:
            data = relrules.rules(s)
            corroboration = onto.corroboration(s)
        finally:
            s.close()
        return render(request, "rules.html", active="rules",
                      crumb="Rules", corroboration=corroboration,
                      rule_target=onto.rule_target, **data)

    @app.get("/matches", response_class=HTMLResponse)
    def matches_page(request: Request):
        color = (request.query_params.get("color") or "").strip()
        query = (request.query_params.get("q") or "").strip()
        kind = (request.query_params.get("kind") or "").strip()
        status = (request.query_params.get("status") or "").strip()
        sort = (request.query_params.get("sort") or "").strip()
        s = store()
        try:
            everything = triage.classify(s)
            summary = triage.counts(everything)
            filtered = triage.filter_items(everything, color=color, query=query,
                                           kind=kind, status=status, sort=sort)
            cap = 200
            items = filtered[:cap]
            truncated = len(filtered) > cap
        finally:
            s.close()
        return render(request, "matches.html", active="matches",
                      crumb="Match review", items=items, summary=summary,
                      total=len(everything), shown=len(filtered),
                      truncated=truncated, cap=cap,
                      filters={"color": color,
                      "q": query, "kind": kind, "status": status, "sort": sort},
                      auto=request.query_params.get("auto") or "")

    @app.post("/matches/bulk")
    async def matches_bulk(request: Request):
        require(request, "reviewer")
        form = await request.form()
        status = form.get("status", "")
        selected = form.getlist("sel")
        s = store()
        applied = 0
        try:
            for token in selected:
                kind, _, item_id = token.partition(":")
                if not item_id:
                    continue
                try:
                    if kind == "term":
                        reconcile_decide(s, item_id, status, actor="bulk:selected")
                    elif kind == "table":
                        decide_table_match(s, item_id, status, actor="bulk:selected")
                    else:
                        decide_link(s, item_id, status, actor="bulk:selected")
                    applied += 1
                except (ValueError, KeyError):
                    continue
        finally:
            s.close()
        return RedirectResponse(url=f"/matches?auto={applied}", status_code=303)

    @app.post("/matches/auto")
    def matches_auto(request: Request):
        require(request, "reviewer")
        s = store()
        try:
            result = triage.auto_apply(s)
        finally:
            s.close()
        return RedirectResponse(url=f"/matches?auto={result['total']}", status_code=303)

    @app.get("/org", response_class=HTMLResponse)
    def org_page(request: Request):
        s = store()
        try:
            units = org_tree.rows(s)
            tree = org_tree.tree(s)
        finally:
            s.close()
        return render(request, "org.html", active="org", crumb="Org chart",
                      units=units, tree=tree)

    @app.post("/org/parent")
    def org_set_parent(request: Request, child: str = Form(...),
                       parent: str = Form("")):
        require(request, "admin")
        s = store()
        try:
            try:
                org_tree.set_parent(s, child, parent or None)
            except ValueError as exc:
                raise HTTPException(400, str(exc))
        finally:
            s.close()
        return RedirectResponse(url="/org", status_code=303)

    @app.get("/search", response_class=HTMLResponse)
    def search_page(request: Request):
        query = (request.query_params.get("q") or "").strip()
        unit = (request.query_params.get("unit") or "").strip()
        domain = (request.query_params.get("domain") or "").strip()
        s = store()
        try:
            result = run_search(s, query, unit=unit, domain=domain)
        finally:
            s.close()
        return render(request, "search.html", active="search", crumb="Search",
                      result=result)

    @app.get("/sources", response_class=HTMLResponse)
    def sources(request: Request):
        s = store()
        try:
            active = ws.current(s)
            scoped = active != ws.ALL
            rows = [r for r in s.conn.execute(
                """SELECT s.source_id, s.kind, s.display_name, s.status,
                          s.byte_size, s.sha256, s.captured_at, s.uri,
                          (SELECT COUNT(*) FROM source_table st
                            WHERE st.source_id = s.source_id) AS tables,
                          (SELECT COUNT(DISTINCT ce.candidate_id)
                             FROM artifact_span sp
                             JOIN candidate_evidence ce ON ce.span_id = sp.span_id
                            WHERE sp.source_id = s.source_id) AS candidates
                   FROM source s ORDER BY s.display_name"""
            ).fetchall() if (not scoped or ws._workspace_of(r["uri"]) == active)]
            folder = request.query_params.get("folder") or app.state.corpus_dir
            return render(request, "sources.html", active="sources",
                          crumb="Sources", rows=rows, folder=folder,
                          scoped=scoped, scope_label=ws.label(active),
                          shown=len(rows),
                          ingested=request.query_params.get("ingested"),
                          scope_missing=request.query_params.get("scope_missing"),
                          error=request.query_params.get("error"))
        finally:
            s.close()

    @app.get("/sources/{source_id}/view", response_class=HTMLResponse)
    def source_view(request: Request, source_id: str):
        s = store()
        try:
            row = s.conn.execute(
                "SELECT * FROM source WHERE source_id=?", (source_id,)).fetchone()
        finally:
            s.close()
        if row is None:
            raise HTTPException(404, "source not found")
        textual = {".md", ".markdown", ".txt", ".sql", ".csv", ".tsv", ".json",
                   ".yaml", ".yml", ".py", ".cs", ".java", ".ts", ".js", ".html",
                   ".htm", ".eml", ".proto", ".avsc", ".xml", ".c", ".cpp", ".h",
                   ".go", ".rs", ".rb", ".php", ".kt", ".swift", ".scala"}
        from pathlib import Path as _P
        suffix = _P(row["uri"]).suffix.lower()
        content, truncated, error = "", False, None
        if suffix not in textual:
            error = f"no text viewer for {suffix or 'this file type'}"
        else:
            try:
                raw = _P(row["uri"]).read_text(encoding="utf-8", errors="replace")
                if len(raw) > 200_000:
                    content, truncated = raw[:200_000], True
                else:
                    content = raw
            except OSError as exc:
                error = f"cannot read file: {exc}"
        return render(request, "source_view.html", active="sources",
                      crumb=f"Sources / {row['display_name']}", source=row,
                      content=content, truncated=truncated, error=error,
                      suffix=suffix)

    @app.get("/browse", response_class=HTMLResponse)
    def browse(request: Request, path: str = "", target: str = "corpus"):
        require(request, "reviewer")
        drives = _drive_roots()
        if not path:
            # No path means the machine, not the home folder: show the drives
            # so the whole disk is reachable in one click.
            return render(request, "browse.html", active="sources",
                          crumb="Choose folder", path="", drives=drives,
                          parent="", dirs=[], target=target, use_url="")
        p = Path(path).expanduser()
        if not p.is_absolute():
            p = (Path.cwd() / p)
        if p.is_file():
            p = p.parent
        if not p.exists() or not p.is_dir():
            return render(request, "browse.html", active="sources",
                          crumb="Choose folder", path=str(path), drives=drives,
                          parent="", dirs=[], target=target, use_url="",
                          error=f"Not a folder on this machine: {path}")
        dirs = []
        try:
            for child in sorted(p.iterdir(), key=lambda x: x.name.lower()):
                if child.is_dir() and not child.name.startswith("."):
                    dirs.append({"name": child.name, "path": str(child),
                                 "url": quote(str(child))})
        except OSError as exc:
            dirs = []
            return render(request, "browse.html", active="sources",
                          crumb="Choose folder", path=str(p), drives=drives,
                          parent="", dirs=[], target=target, use_url="",
                          error=f"Cannot read that folder — Windows denied access: {exc}")
        parent = str(p.parent) if p.parent != p else ""
        use_url = (f"/settings?corpus_dir={quote(str(p))}" if target == "settings"
                   else f"/sources?folder={quote(str(p))}")
        return render(request, "browse.html", active="sources", crumb="Choose folder",
                      path=str(p), drives=drives, parent=parent,
                      parent_url=quote(parent), dirs=dirs, target=target,
                      use_url=use_url)

    @app.post("/sources/ingest")
    def ingest_folder(request: Request, folder: str = Form(...)):
        require(request, "reviewer")
        folder = folder.strip()
        if not folder:
            return render(request, "sources.html", active="sources", crumb="Sources",
                          rows=[], folder=folder, error="Enter a corpus folder.",
                          status_code=400)
        folder = str(Path(folder).expanduser().resolve())
        s = store()
        try:
            rows = run_ingest(s, folder)
            run_discover(s, app.state.out_dir)
        except (FileNotFoundError, OSError, ValueError) as exc:
            return render(request, "sources.html", active="sources", crumb="Sources",
                          rows=[], folder=folder,
                          error=f"Could not analyze that folder: {exc}",
                          status_code=400)
        finally:
            s.close()
        app.state.corpus_dir = folder
        settings = _load_settings(app.state.db_path)
        settings["corpus_dir"] = folder
        _save_settings(app.state.db_path, settings)
        missing = undeclared_scope(folder, rows)
        query = f"ingested={len(rows)}"
        if missing:
            query += f"&scope_missing={len(missing)}"
        return RedirectResponse(url=f"/sources?{query}", status_code=303)

    @app.post("/sources/demo")
    def load_demo(request: Request):
        require(request, "reviewer")
        folder = seed_demo("demo_corpus")
        s = store()
        try:
            rows = run_ingest(s, str(folder))
            run_discover(s, app.state.out_dir)
        finally:
            s.close()
        app.state.corpus_dir = str(folder)
        return RedirectResponse(url=f"/sources?ingested={len(rows)}", status_code=303)

    @app.get("/run", response_class=HTMLResponse)
    def run_page(request: Request):
        folder = app.state.corpus_dir or "demo_corpus/easy"
        foreign = 0
        s = store()
        try:
            root = Path(folder).expanduser().resolve()
            for row in s.conn.execute("SELECT uri FROM source"):
                try:
                    Path(row["uri"]).resolve().relative_to(root)
                except (ValueError, OSError):
                    foreign += 1
        finally:
            s.close()
        return render(request, "run.html", active="run", crumb="Run analysis",
                      folder=folder, foreign=foreign)

    @app.post("/analysis/start-default")
    def analysis_start_default(request: Request, clean: str = Form(""),
                               mode: str = Form("quick")):
        require(request, "reviewer")
        folder = app.state.corpus_dir
        if not folder or not Path(folder).is_dir():
            folder = str(seed_demo("demo_corpus"))
        if clean:
            s = store()
            try:
                s.clear_corpus()
            finally:
                s.close()
        job = create_job(app.state.db_path, folder, app.state.out_dir, mode,
                         app.state.dist_dir)
        start_thread(app.state.db_path, job["job_id"])
        return RedirectResponse(url=f"/jobs/{job['job_id']}", status_code=303)

    @app.post("/analysis/start")
    def analysis_start(request: Request, folder: str = Form(...),
                       mode: str = Form("quick"), clean: str = Form("")):
        require(request, "reviewer")
        folder = folder.strip()
        if not folder:
            raise HTTPException(400, "a corpus folder is required")
        folder = str(Path(folder).expanduser().resolve())
        if clean:
            s = store()
            try:
                s.clear_corpus()
            finally:
                s.close()
        app.state.corpus_dir = folder
        settings = _load_settings(app.state.db_path)
        settings["corpus_dir"] = folder
        _save_settings(app.state.db_path, settings)
        job = create_job(app.state.db_path, folder, app.state.out_dir, mode,
                         app.state.dist_dir)
        start_thread(app.state.db_path, job["job_id"])
        return RedirectResponse(url=f"/jobs/{job['job_id']}", status_code=303)

    @app.get("/jobs/{job_id}", response_class=HTMLResponse)
    def job_page(request: Request, job_id: str):
        job = get_job(app.state.db_path, job_id)
        if job is None:
            raise HTTPException(404, "job not found")
        summary = _run_summary(Path(job["out_dir"])) \
            if job["status"] == "completed" else None
        return render(request, "job.html", active="sources", crumb="Analysis run",
                      job=job, summary=summary)

    @app.get("/jobs/{job_id}/status")
    def job_status(request: Request, job_id: str):
        job = get_job(app.state.db_path, job_id)
        if job is None:
            raise HTTPException(404, "job not found")
        return job

    @app.post("/jobs/{job_id}/cancel")
    def job_cancel(request: Request, job_id: str):
        require(request, "reviewer")
        cancel_job(app.state.db_path, job_id)
        return RedirectResponse(url=f"/jobs/{job_id}", status_code=303)

    @app.post("/jobs/{job_id}/retry")
    def job_retry(request: Request, job_id: str):
        require(request, "reviewer")
        old = get_job(app.state.db_path, job_id)
        if old is None:
            raise HTTPException(404, "job not found")
        job = create_job(app.state.db_path, old["folder"], old["out_dir"],
                         old["mode"], old.get("dist_dir") or app.state.dist_dir)
        start_thread(app.state.db_path, job["job_id"])
        return RedirectResponse(url=f"/jobs/{job['job_id']}", status_code=303)

    @app.get("/kg", response_class=HTMLResponse)
    def kg_page(request: Request):
        out = Path(app.state.dist_dir) / "kg"
        files = sorted(p.name for p in out.iterdir() if p.is_file()) if out.is_dir() else []
        manifest = None
        if (out / "manifest.json").is_file():
            manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
        s = store()
        try:
            counts = s.counts()
            class_count = s.conn.execute(
                "SELECT COUNT(*) FROM type_candidate WHERE kind='class'").fetchone()[0]
        finally:
            s.close()
        return render(request, "kg.html", active="kg", crumb="KG architecture",
                      files=files, manifest=manifest, counts=counts,
                      class_count=class_count)

    @app.post("/kg")
    def kg_generate(request: Request):
        require(request, "admin")
        s = store()
        try:
            generate_kg(s, Path(app.state.dist_dir) / "kg")
        finally:
            s.close()
        return RedirectResponse(url="/kg", status_code=303)

    @app.get("/kg/file/{name}")
    def kg_file(request: Request, name: str):
        if Path(name).name != name:
            raise HTTPException(404, "not found")
        path = Path(app.state.dist_dir) / "kg" / name
        if not path.is_file():
            raise HTTPException(404, "not found")
        return FileResponse(path, filename=name)

    def _analysis_llm():
        from .jobs import _llm_options
        return _llm_options(app.state.db_path)

    @app.post("/settings/test-llm")
    def settings_test_llm(request: Request):
        """Prove the wiring with one small call instead of a failed analysis."""
        require(request, "admin")
        import time
        from .llm_extract import run_resilient
        opts = _analysis_llm()
        if opts is None:
            status = app_settings.llm_status(_load_settings(app.state.db_path))
            return RedirectResponse(
                url="/settings?test=off&detail=" + quote(status["reason"]),
                status_code=303)
        probe = app_settings.for_connection_test(opts)
        started = time.monotonic()
        raw, error, _cached = run_resilient(
            "Reply with the single word: ready.", probe,
            Path(app.state.out_dir or "out"))
        elapsed = int((time.monotonic() - started) * 1000)
        if raw:
            detail = f"{opts.source} answered in {elapsed} ms: {str(raw).strip()[:80]}"
            return RedirectResponse(
                url="/settings?test=ok&detail=" + quote(detail), status_code=303)
        detail = f"{opts.source} call failed: {error or 'no response'}"
        return RedirectResponse(
            url="/settings?test=fail&detail=" + quote(detail), status_code=303)

    @app.post("/settings/dismiss-llm")
    def settings_dismiss_llm(request: Request):
        require(request, "viewer")
        settings = _load_settings(app.state.db_path)
        settings["llm_banner_dismissed"] = True
        _save_settings(app.state.db_path, settings)
        return RedirectResponse(url=request.headers.get("referer", "/"),
                                status_code=303)

    @app.get("/settings", response_class=HTMLResponse)
    def settings_page(request: Request):
        settings = _load_settings(app.state.db_path)
        picked = request.query_params.get("corpus_dir") or ""
        key, source = app_settings.resolve_key(settings)
        llm_state = app_settings.llm_status(settings)
        return render(request, "settings.html", active="settings", crumb="Settings",
                      llm_state=llm_state,
                      test=request.query_params.get("test") or "",
                      test_detail=request.query_params.get("detail") or "",
                      corpus_dir=picked or app.state.corpus_dir, picked=bool(picked),
                      out_dir=app.state.out_dir, dist_dir=app.state.dist_dir,
                      llm_enabled=llm_state["configured"],
                      llm_provider=settings.get("llm_provider") or "openrouter",
                      openrouter_model=settings.get("openrouter_model") or
                      "deepseek/deepseek-v4.1-flash-1017",
                      ollama_url=settings.get("ollama_url") or
                      "http://127.0.0.1:11434/api/generate",
                      ollama_model=settings.get("ollama_model") or "qwen3:8b",
                      has_openrouter_key=bool(key),
                      key_source=source,
                      key_origin=app_settings.describe(source),
                      key_fingerprint=app_settings.fingerprint(key),
                      themes=app_settings.THEMES,
                      theme=app_settings.theme_or_default(settings.get("theme")),
                      saved=request.query_params.get("saved"))

    @app.post("/settings/theme")
    def settings_theme(request: Request, theme: str = Form("")):
        """Save the palette for this workbench, so new browsers pick it up too."""
        require(request, "admin")
        data = _load_settings(app.state.db_path)
        data["theme"] = app_settings.theme_or_default(theme)
        _save_settings(app.state.db_path, data)
        return RedirectResponse(url="/settings?saved=1#appearance", status_code=303)

    @app.post("/settings")
    def settings_save(request: Request, corpus_dir: str = Form(""),
                      out_dir: str = Form("out"), dist_dir: str = Form("dist"),
                      use_llm: str = Form(""), llm_provider: str = Form("openrouter"),
                      openrouter_model: str = Form(""),
                      ollama_url: str = Form(""), ollama_model: str = Form("")):
        require(request, "admin")
        corpus_dir = str(Path(corpus_dir).expanduser().resolve()) if corpus_dir.strip() else ""
        out_dir = str(Path(out_dir).expanduser().resolve())
        dist_dir = str(Path(dist_dir).expanduser().resolve())
        if corpus_dir and not Path(corpus_dir).is_dir():
            raise HTTPException(400, f"corpus folder does not exist: {corpus_dir}")
        provider = llm_provider if llm_provider in ("openrouter", "ollama") else "openrouter"
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        Path(dist_dir).mkdir(parents=True, exist_ok=True)
        app.state.corpus_dir = corpus_dir
        app.state.out_dir = out_dir
        app.state.dist_dir = dist_dir
        settings = _load_settings(app.state.db_path)
        settings.update(
            corpus_dir=corpus_dir, out_dir=out_dir, dist_dir=dist_dir,
            llm_enabled=bool(use_llm), llm_provider=provider,
            openrouter_model=openrouter_model.strip() or
            "deepseek/deepseek-v4.1-flash-1017",
            ollama_url=ollama_url.strip() or "http://127.0.0.1:11434/api/generate",
            ollama_model=ollama_model.strip() or "qwen3:8b",
        )
        # The key is never written here: it is read from the environment.
        app_settings.purge_stored_key(settings)
        _save_settings(app.state.db_path, settings)
        return RedirectResponse(url="/settings?saved=1", status_code=303)

    @app.get("/candidates", response_class=HTMLResponse)
    def candidates(request: Request):
        kind = request.query_params.get("kind", "")
        standing = request.query_params.get("standing", "")
        q = request.query_params.get("q", "").strip()
        domain_id = request.query_params.get("domain", "")
        try:
            page = max(1, int(request.query_params.get("page", "1")))
        except ValueError:
            page = 1
        per_page = 50
        where = " WHERE 1=1"
        params: list = []
        if kind:
            where += " AND c.kind=?"
            params.append(kind)
        if standing:
            where += " AND c.standing=?"
            params.append(standing)
        if q:
            where += " AND c.label LIKE ?"
            params.append(f"%{q}%")
        if domain_id:
            where += (" AND c.candidate_id IN (SELECT member_ref FROM domain_membership "
                      "WHERE domain_id=? AND member_kind='candidate')")
            params.append(domain_id)
        sql = ("""SELECT c.*, COUNT(e.span_id) AS evidence_count
                  FROM type_candidate c
                  LEFT JOIN candidate_evidence e USING (candidate_id)"""
               + where +
               " GROUP BY c.candidate_id ORDER BY c.kind, c.label LIMIT ? OFFSET ?")
        s = store()
        try:
            total = s.conn.execute(
                "SELECT COUNT(*) FROM type_candidate c" + where, params).fetchone()[0]
            rows = s.conn.execute(
                sql, params + [per_page, (page - 1) * per_page]).fetchall()
            kinds = [r[0] for r in s.conn.execute(
                "SELECT DISTINCT kind FROM type_candidate ORDER BY kind")]
            standings = [r[0] for r in s.conn.execute(
                "SELECT DISTINCT standing FROM type_candidate ORDER BY standing")]
            base_qs = urlencode({k: v for k, v in {
                "kind": kind, "standing": standing, "q": q,
                "domain": domain_id}.items() if v})
            return render(request, "candidates.html", active="candidates",
                          crumb="Candidates", rows=rows, kinds=kinds,
                          standings=standings, kind=kind, standing=standing,
                          q=q, domain_id=domain_id, total=total, page=page,
                          per_page=per_page, base_qs=base_qs)
        finally:
            s.close()

    @app.get("/candidates/{candidate_id}", response_class=HTMLResponse)
    def candidate(request: Request, candidate_id: str):
        s = store()
        try:
            row = s.conn.execute(
                "SELECT * FROM type_candidate WHERE candidate_id=?",
                (candidate_id,)).fetchone()
            if row is None:
                raise HTTPException(404, "candidate not found")
            spans = s.conn.execute(
                """SELECT src.display_name AS source, s.selector_kind, s.selector,
                          s.quoted_text AS quote
                   FROM candidate_evidence e
                   JOIN artifact_span s USING (span_id)
                   JOIN source src ON src.source_id = s.source_id
                   WHERE e.candidate_id=? ORDER BY src.display_name""",
                (candidate_id,)).fetchall()
            return render(request, "candidate.html", active="candidates",
                          crumb=f"Candidates / {row['label']}", row=row, spans=spans)
        finally:
            s.close()

    @app.get("/conflicts", response_class=HTMLResponse)
    def conflicts(request: Request):
        s = store()
        try:
            rows = s.disagreements()
            from .conflicts import CLASSES, classify
            classes = {}
            for row in rows:
                try:
                    key = classify(s.claim(row["claim_a"]), s.claim(row["claim_b"]))
                except Exception:  # noqa: BLE001 - an unclassifiable row still shows
                    key = "possible_same_scope_contradiction"
                classes[row["disagreement_id"]] = CLASSES.get(key, key)
            return render(request, "conflicts.html", active="conflicts",
                          crumb="Conflict Explorer", rows=rows, classes=classes)
        finally:
            s.close()

    def _conflict_context(s: Store, dispute) -> dict:
        a = s.claim(dispute["claim_a"])
        b = s.claim(dispute["claim_b"])

        def prov(claim):
            return s.conn.execute(
                """SELECT src.display_name AS source, sp.selector, sp.quoted_text AS quote
                   FROM definition_claim c
                   JOIN artifact_span sp ON sp.span_id = c.span_id
                   JOIN source src ON src.source_id = sp.source_id
                   WHERE c.claim_id=?""", (claim["claim_id"],)).fetchone()

        return {"d": dispute, "a": a, "b": b, "prov_a": prov(a), "prov_b": prov(b)}

    @app.get("/conflicts/{disagreement_id}", response_class=HTMLResponse)
    def conflict(request: Request, disagreement_id: str, error: str | None = None):
        s = store()
        try:
            dispute = s.disagreement(disagreement_id)
            if dispute is None:
                raise HTTPException(404, "conflict not found")
            return render(request, "conflict.html", active="conflicts",
                          crumb=f"Conflicts / {dispute['term']}",
                          error=error, **_conflict_context(s, dispute))
        finally:
            s.close()

    @app.post("/conflicts/{disagreement_id}/resolve")
    def resolve_conflict(request: Request, disagreement_id: str,
                         ruling: str = Form(...), actor: str = Form(...),
                         note: str = Form(""), scope_a: str = Form(""),
                         scope_b: str = Form(""), term_a: str = Form(""),
                         term_b: str = Form("")):
        require(request, "reviewer")
        s = store()
        try:
            resolve(s, disagreement_id, ruling, actor, note=note or None,
                    scope_a=scope_a or None, scope_b=scope_b or None,
                    term_a=term_a or None, term_b=term_b or None)
        except ValueError as exc:
            dispute = s.disagreement(disagreement_id)
            if dispute is None:
                raise HTTPException(404, "conflict not found")
            return render(request, "conflict.html", active="conflicts",
                          crumb=f"Conflicts / {dispute['term']}", error=str(exc),
                          **_conflict_context(s, dispute))
        finally:
            s.close()
        return RedirectResponse(url="/conflicts", status_code=303)

    @app.get("/export", response_class=HTMLResponse)
    def export_page(request: Request):
        out = Path(app.state.dist_dir)
        out.mkdir(parents=True, exist_ok=True)
        manifest = None
        if (out / "export-manifest.json").exists():
            manifest = json.loads((out / "export-manifest.json").read_text(encoding="utf-8"))
        conformance = None
        if (out / "conformance.json").is_file():
            try:
                conformance = json.loads(
                    (out / "conformance.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                conformance = None
        files = sorted(p.name for p in out.iterdir() if p.is_file())
        return render(request, "export.html", active="export",
                      crumb="Export & Conformance", manifest=manifest,
                      conformance=conformance, files=files,
                      exported=request.query_params.get("exported"),
                      conformance_error=request.query_params.get("conformance_error"))

    @app.post("/export")
    def do_export(request: Request):
        require(request, "admin")
        s = store()
        try:
            run_export(s, app.state.dist_dir)
        finally:
            s.close()
        # The page is called "Export & Conformance", so the button must also
        # run the shapes. A validation fault must not swallow the export.
        error = None
        dist = Path(app.state.dist_dir)
        try:
            run_validate(dist / "shapes.ttl", dist / "ontology-candidate.ttl", dist)
        except Exception as exc:  # noqa: BLE001 - report, do not lose the export
            error = f"{type(exc).__name__}: {exc}"
        url = "/export?exported=1"
        if error:
            url += "&conformance_error=" + quote(error)
        return RedirectResponse(url=url, status_code=303)

    @app.post("/export/bundle")
    def export_bundle(request: Request):
        require(request, "admin")
        try:
            path, count = build_bundle(app.state.out_dir, app.state.dist_dir)
        except FileNotFoundError as exc:
            raise HTTPException(400, str(exc))
        return FileResponse(path, filename="ontology-bundle.zip",
                            media_type="application/zip")

    @app.get("/domains", response_class=HTMLResponse)
    def domains_page(request: Request):
        s = store()
        try:
            rows = list_domains(s)
            members = {r["domain_id"]: domain_tables(s, r["domain_id"]) for r in rows}
            summary = {row["name"].lower(): row for row in domain_summary(s)}
            return render(request, "domains.html", active="domains",
                          crumb="Domains", rows=rows, members=members,
                          summary=summary)
        finally:
            s.close()

    @app.get("/domains/{name}", response_class=HTMLResponse)
    def domain_page(request: Request, name: str):
        s = store()
        try:
            detail = domain_detail(s, name)
            summary = {row["name"].lower(): row for row in domain_summary(s)}
        finally:
            s.close()
        return render(request, "domain.html", active="domains",
                      crumb=f"Domain / {detail['department']}",
                      detail=detail, summary=summary)

    @app.get("/systems", response_class=HTMLResponse)
    def systems_page(request: Request):
        s = store()
        try:
            return render(request, "systems.html", active="systems",
                          crumb="Systems", systems=system_overview(s),
                          links=system_links(s))
        finally:
            s.close()

    @app.post("/cross-unit/{link_id}/decide")
    def cross_unit_decide(request: Request, link_id: str, status: str = Form(...),
                          next: str = Form("")):
        require(request, "reviewer")
        s = store()
        try:
            try:
                user = current_user(request) or {}
                actor = user["name"] if "name" in user else "local"
            except (KeyError, TypeError):
                actor = "local"
            try:
                decide_link(s, link_id, status, actor=actor)
            except ValueError as exc:
                raise HTTPException(400, str(exc))
        finally:
            s.close()
        return RedirectResponse(url=_safe_next(next, "/cross-unit"), status_code=303)

    @app.get("/systems/{name}", response_class=HTMLResponse)
    def unit_page(request: Request, name: str):
        s = store()
        try:
            detail = unit_detail(s, name)
        finally:
            s.close()
        return render(request, "unit.html", active="systems",
                      crumb=f"Business unit / {detail['system']}", detail=detail)

    @app.get("/cross-unit", response_class=HTMLResponse)
    def cross_unit_page(request: Request):
        s = store()
        try:
            groups = cross_unit_summary(s)
            grid = system_matrix(s)
            synonym_candidates = synonyms.find_synonyms(s)
        finally:
            s.close()
        return render(request, "cross_unit.html", active="cross-unit",
                      crumb="Cross-unit alignment", groups=groups, grid=grid,
                      synonyms=synonym_candidates)

    @app.get("/gaps", response_class=HTMLResponse)
    def gaps_page(request: Request):
        kind = request.query_params.get("kind", "")
        s = store()
        try:
            where = " WHERE kind=?" if kind else ""
            params = (kind,) if kind else ()
            rows = s.conn.execute(
                f"SELECT * FROM gap_item{where} ORDER BY created_at DESC, subject",
                params).fetchall()
            counts = s.conn.execute(
                "SELECT kind, COUNT(*) n FROM gap_item GROUP BY kind ORDER BY kind"
            ).fetchall()
            return render(request, "gaps.html", active="gaps", crumb="Gaps",
                          rows=rows, counts=counts, kind=kind)
        finally:
            s.close()

    @app.get("/review", response_class=HTMLResponse)
    def review_queue(request: Request):
        kind = request.query_params.get("kind", "")
        standing = request.query_params.get("standing", "")
        q = request.query_params.get("q", "").strip()
        s = store()
        try:
            rows = s.candidates_filtered(kind=kind, standing=standing, q=q, limit=500)
            kinds = [r[0] for r in s.conn.execute(
                "SELECT DISTINCT kind FROM type_candidate ORDER BY kind")]
            standings = [r[0] for r in s.conn.execute(
                "SELECT DISTINCT standing FROM type_candidate ORDER BY standing")]
            events = s.conn.execute(
                """SELECT e.*, c.label FROM review_event e
                   LEFT JOIN type_candidate c ON c.candidate_id=e.subject_id
                   ORDER BY e.at DESC, e.rowid DESC LIMIT 12""").fetchall()
            return render(request, "review.html", active="review",
                          crumb="Review Queue", rows=rows, kinds=kinds,
                          standings=standings, kind=kind, standing=standing,
                          q=q, events=events)
        finally:
            s.close()

    @app.post("/review/bulk")
    def review_bulk(request: Request,
                    candidate_ids: list[str] = Form(default=[]),
                    action: str = Form(...), actor: str = Form(...),
                    note: str = Form("")):
        require(request, "reviewer")
        if candidate_ids:
            s = store()
            try:
                bulk_decide(s, candidate_ids, action, actor, note or None)
            except ValueError as exc:
                raise HTTPException(400, str(exc))
            finally:
                s.close()
        return RedirectResponse(url="/review", status_code=303)

    @app.post("/review/undo/{event_id}")
    def review_undo(request: Request, event_id: str, actor: str = Form(...)):
        require(request, "reviewer")
        s = store()
        try:
            undo_event(s, event_id, actor)
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        finally:
            s.close()
        return RedirectResponse(url="/review", status_code=303)

    @app.post("/candidates/{candidate_id}/decide")
    def candidate_decide(request: Request, candidate_id: str,
                         action: str = Form(...), actor: str = Form(...),
                         note: str = Form("")):
        require(request, "reviewer")
        s = store()
        try:
            decide_candidate(s, candidate_id, action, actor, note or None)
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        finally:
            s.close()
        return RedirectResponse(url=f"/candidates/{candidate_id}", status_code=303)

    @app.get("/alignment", response_class=HTMLResponse)
    def alignment(request: Request):
        spec = request.query_params.get("profile", "")
        s = store()
        try:
            all_profiles = profiles(s)
            profile = find_profile(s, spec) if spec else (all_profiles[0] if all_profiles else None)
            classes = s.conn.execute(
                "SELECT * FROM type_candidate WHERE kind='class' ORDER BY label").fetchall()
            mapped = {}
            cov = None
            if profile is not None:
                mapped = {m["candidate_id"]: m for m in mappings(s, profile["profile_id"])}
                cov = coverage(s, profile["profile_id"])
            return render(request, "alignment.html", active="alignment",
                          crumb="Alignment", profile_list=all_profiles,
                          profile=profile, classes=classes, mapped=mapped,
                          cov=cov, match_types=MATCH_TYPES, statuses=STATUSES,
                          exported=request.query_params.get("exported"))
        finally:
            s.close()

    @app.post("/alignment/init")
    def alignment_init(request: Request, name: str = Form(...),
                       version: str = Form(...),
                       iri: str = Form(""), authority: str = Form("")):
        require(request, "reviewer")
        s = store()
        try:
            ensure_profile(s, name, version, iri or None, authority or None)
        finally:
            s.close()
        return RedirectResponse(url=f"/alignment?profile={quote(name)}@{quote(version)}",
                                status_code=303)

    @app.post("/alignment/map")
    def alignment_map(request: Request, candidate_id: str = Form(...),
                      profile: str = Form(...), target: str = Form(...),
                      match: str = Form(...), status: str = Form("candidate"),
                      actor: str = Form(...), basis: str = Form("")):
        require(request, "reviewer")
        s = store()
        try:
            p = find_profile(s, profile)
            if p is None:
                raise HTTPException(404, "profile not found")
            try:
                set_mapping(s, candidate_id, p["profile_id"], target, match,
                            actor, basis or None, status)
            except ValueError as exc:
                raise HTTPException(400, str(exc))
        finally:
            s.close()
        return RedirectResponse(url=f"/alignment?profile={quote(profile)}",
                                status_code=303)

    @app.post("/alignment/export")
    def alignment_export(request: Request, profile: str = Form(...)):
        require(request, "admin")
        s = store()
        try:
            p = find_profile(s, profile)
            if p is None:
                raise HTTPException(404, "profile not found")
            export_pack(s, p["profile_id"],
                        Path(app.state.dist_dir) / "alignment-pack.yaml")
        finally:
            s.close()
        return RedirectResponse(
            url=f"/alignment?profile={quote(profile)}&exported=1", status_code=303)

    @app.get("/lexicon", response_class=HTMLResponse)
    def lexicon_page(request: Request):
        s = store()
        try:
            links = s.conn.execute(
                "SELECT * FROM term_link ORDER BY term").fetchall()
            entries = {row["entry_id"]: row for row in s.conn.execute(
                "SELECT * FROM lexicon_entry")}
            counts = {row[0]: row[1] for row in s.conn.execute(
                "SELECT status, COUNT(*) FROM term_link GROUP BY status")}
            bound = sum(1 for link in links if link["status"] != "ghost")
            coverage = round(100 * bound / len(links)) if links else 0
            return render(request, "lexicon.html", active="lexicon",
                          crumb="Lexicon", links=links, entries=entries,
                          counts=counts, bound=bound, total=len(links),
                          coverage=coverage)
        finally:
            s.close()

    @app.get("/reconciliation", response_class=HTMLResponse)
    def reconciliation_page(request: Request):
        relation = (request.query_params.get("relation") or "").strip()
        scope = (request.query_params.get("scope") or "reconcile").strip()
        try:
            minimum = float(request.query_params.get("min") or 0.9)
        except ValueError:
            minimum = 0.9
        applied = request.query_params.get("bulk") or ""
        s = store()
        try:
            rows = reconcile_proposals(s)
            counts: dict[str, int] = {}
            for row in rows:
                counts[row["status"]] = counts.get(row["status"], 0) + 1
            preview = preview_review(s, scope=scope, relation=relation,
                                     min_confidence=minimum)
            queue_items = ranked_queue(s, limit=5)
            return render(request, "reconciliation.html", active="reconciliation",
                          crumb="Reconciliation", rows=rows, counts=counts,
                          preview=preview, bulk_relation=relation,
                          bulk_scope=scope, bulk_min=minimum, applied=applied,
                          queue_items=queue_items)
        finally:
            s.close()

    @app.post("/reconciliation/bulk")
    def reconciliation_bulk(request: Request, status: str = Form(...),
                            scope: str = Form("reconcile"),
                            relation: str = Form(""),
                            min_confidence: float = Form(0.9),
                            max_confidence: float = Form(1.0)):
        require(request, "reviewer")
        s = store()
        try:
            result = bulk_review(s, status, scope=scope or "reconcile",
                                 relation=relation or "",
                                 min_confidence=min_confidence,
                                 max_confidence=max_confidence)
        finally:
            s.close()
        return RedirectResponse(url=f"/reconciliation?bulk={result['total']}",
                                status_code=303)

    @app.get("/calibration", response_class=HTMLResponse)
    def calibration_page(request: Request):
        applied = request.query_params.get("applied") or ""
        revoked = request.query_params.get("revoked") or ""
        s = store()
        try:
            report = calibration_report(s)
            policy = calibration_plan(s)
            sample = audit_sample(s, rate=0.1, minimum=3, limit=10)
            metrics = audit_metrics(s)
            audit = audit_status(s)
            provisional = s.conn.execute(
                """SELECT (SELECT COUNT(*) FROM reconcile_proposal
                           WHERE provisional=1)
                       + (SELECT COUNT(*) FROM table_match
                          WHERE provisional=1)""").fetchone()[0]
        finally:
            s.close()
        return render(request, "calibration.html", active="calibration",
                      crumb="Calibration", report=report, policy=policy,
                      sample=sample, metrics=metrics, provisional=provisional,
                      applied=applied, revoked=revoked, audit=audit)

    @app.post("/calibration/apply")
    def calibration_apply(request: Request):
        require(request, "admin")
        s = store()
        try:
            result = apply_policy(s)
        finally:
            s.close()
        return RedirectResponse(url=f"/calibration?applied={result['applied']}",
                                status_code=303)

    @app.post("/calibration/enforce")
    def calibration_enforce(request: Request):
        require(request, "admin")
        s = store()
        try:
            result = enforce_audit(s)
        finally:
            s.close()
        return RedirectResponse(url=f"/calibration?revoked={result['revoked']}",
                                status_code=303)

    @app.post("/calibration/revoke")
    def calibration_revoke(request: Request):
        require(request, "admin")
        s = store()
        try:
            changed = revoke_policy(s)
        finally:
            s.close()
        return RedirectResponse(url=f"/calibration?revoked={changed}",
                                status_code=303)

    @app.post("/reconciliation/{proposal_id}/decide")
    def reconciliation_decide(request: Request, proposal_id: str,
                              status: str = Form(...), next: str = Form("")):
        require(request, "reviewer")
        s = store()
        try:
            try:
                user = current_user(request) or {}
                try:
                    actor = user["name"]
                except (KeyError, TypeError):
                    actor = "local"
                reconcile_decide(s, proposal_id, status, actor=actor)
            except ValueError as exc:
                raise HTTPException(400, str(exc))
        finally:
            s.close()
        return RedirectResponse(url=_safe_next(next, "/reconciliation"), status_code=303)

    @app.get("/concepts", response_class=HTMLResponse)
    def concepts_page(request: Request):
        s = store()
        try:
            view = build_concepts(s)
        finally:
            s.close()
        return render(request, "concepts.html", active="concepts",
                      crumb="Concepts", view=view)

    @app.get("/lineage", response_class=HTMLResponse)
    def lineage_page(request: Request):
        s = store()
        try:
            rows = s.conn.execute(
                """SELECT * FROM data_lineage
                   ORDER BY target_table, source_table""").fetchall()
            column_rows = s.conn.execute(
                """SELECT * FROM data_lineage_column
                   ORDER BY target_table, target_column""").fetchall()
        finally:
            s.close()
        return render(request, "lineage.html", active="lineage",
                      crumb="Data lineage", rows=rows, columns=column_rows)

    @app.get("/table-alignment", response_class=HTMLResponse)
    def table_alignment_page(request: Request):
        purpose = (request.query_params.get("purpose") or "").strip()
        s = store()
        try:
            matches = [dict(row) for row in s.table_matches()
                       if not purpose or (row["purpose"] or "") == purpose]
            pairs = table_suggestions(s, limit=30) if not matches else []
        finally:
            s.close()
        return render(request, "table_alignment.html", active="table-alignment",
                      crumb="Table alignment", pairs=pairs, matches=matches,
                      purpose=purpose)

    @app.get("/table-alignment/{match_id}", response_class=HTMLResponse)
    def table_match_page(request: Request, match_id: str):
        s = store()
        try:
            view = table_match_detail(s, match_id)
        finally:
            s.close()
        if view is None:
            raise HTTPException(404, "table match not found")
        return render(request, "table_match.html", active="table-alignment",
                      crumb="Table alignment / pair", view=view)

    @app.post("/table-alignment/{match_id}/decide")
    def table_alignment_decide(request: Request, match_id: str,
                               status: str = Form(...), next: str = Form("")):
        require(request, "reviewer")
        s = store()
        try:
            try:
                user = current_user(request) or {}
                actor = user["name"] if "name" in user else "local"
            except (KeyError, TypeError):
                actor = "local"
            try:
                decide_table_match(s, match_id, status, actor=actor)
            except ValueError as exc:
                raise HTTPException(400, str(exc))
        finally:
            s.close()
        return RedirectResponse(url=_safe_next(next, "/table-alignment"), status_code=303)

    @app.get("/provenance", response_class=HTMLResponse)
    def provenance_page(request: Request):
        term = (request.query_params.get("term") or "").strip()
        s = store()
        try:
            counts = {
                "sources": s.conn.execute("SELECT COUNT(*) FROM source").fetchone()[0],
                "claims": s.conn.execute("SELECT COUNT(*) FROM definition_claim").fetchone()[0],
                "proposals": s.conn.execute("SELECT COUNT(*) FROM reconcile_proposal").fetchone()[0],
                "reviews": s.conn.execute("SELECT COUNT(*) FROM review_event").fetchone()[0],
                "transfers": s.conn.execute("SELECT COUNT(*) FROM data_lineage").fetchone()[0],
            }
            trace_rows = prov_trace(s, term) if term else []
            lineage_rows = lineage_trace(s, term) if term else []
        finally:
            s.close()
        return render(request, "provenance.html", active="provenance",
                      crumb="Provenance", term=term, trace=trace_rows,
                      lineage=lineage_rows, counts=counts)

    @app.get("/questions", response_class=HTMLResponse)
    def questions_page(request: Request):
        s = store()
        try:
            open_questions = reconcile_questions(s)
            stale = stale_evidence(s)
            for claim in stale["claims"]:
                claim["mappings"] = sum(
                    1 for p in stale["proposals"]
                    if claim["file"] in (p["file_a"], p["file_b"]))
        finally:
            s.close()
        return render(request, "questions.html", active="questions",
                      crumb="Open questions", questions=open_questions,
                      stale=stale)

    @app.get("/similarity", response_class=HTMLResponse)
    def similarity_page(request: Request):
        try:
            threshold = float(request.query_params.get("threshold", 0.85))
        except ValueError:
            threshold = 0.85
        s = store()
        try:
            pairs = similar_pairs(s, threshold, limit=200)
            return render(request, "similarity.html", active="similarity",
                          crumb="Identifier variants", pairs=pairs,
                          threshold=threshold)
        finally:
            s.close()

    @app.get("/export/file/{name}")
    def export_file(name: str):
        safe = Path(name).name
        if safe != name:
            raise HTTPException(404, "file not found")
        path = Path(app.state.dist_dir) / safe
        if not path.is_file():
            raise HTTPException(404, "file not found")
        return FileResponse(path, filename=safe)

    @app.get("/brief", response_class=HTMLResponse)
    def brief(request: Request):
        s = store()
        try:
            counts = s.counts()
            prov = audit(s)
            disputes = s.disagreements()
            gaps = s.gaps()
            return render(request, "brief.html", active="brief",
                          crumb="Executive Brief", counts=counts, prov=prov,
                          disputes=disputes, gaps=gaps)
        finally:
            s.close()

    return app

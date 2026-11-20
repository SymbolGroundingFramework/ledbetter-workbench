"""`lb` command line — P0 surface: init, ingest, discover, report."""
from __future__ import annotations

import argparse
import json
import time
import os
import sys
from pathlib import Path

from . import __version__
from .alignment import (MATCH_TYPES, STATUSES, ensure_profile, export_pack,
                        find_profile, coverage, mappings, set_mapping)
from .auth import ROLES, add_user, users as list_users
from .diff import compare, load_register, write_report
from .bundle import build_bundle
from .demo import seed as seed_demo
from .domains import list_domains
from .exporters import FORMATS, run_export
from .glossary import (import_rows, read_glossary, reconcile,
                       report as glossary_report)
from .lexicon import ground as ground_lexicon, report as lexicon_report
from .llm_extract import DEFAULT_MODEL, LLMOptions
from .pipeline import run_discover, run_ingest, run_report
from .privacy import scan_corpus, write_report as write_pii_report
from .profile import add_profile_candidates, profile_database
from .review import RULINGS, bulk_decide, decide_candidate, resolve
from .semantics import annotate_all, propose_matches, write_report as write_column_matches
from .similarity import similar_pairs, write_report as write_similarity_report
from .systems import propose_links as propose_system_links, write_report as write_system_report
from .store import Store
from .validate import run_validate


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lb",
        description="Ledbetter Workbench - files in, model out.",
    )
    parser.add_argument("--version", action="version", version=f"lb {__version__}")
    parser.add_argument("--db", default="studio.db", help="SQLite store (default: studio.db)")

    sub = parser.add_subparsers(dest="command")

    init = sub.add_parser("init", help="create an empty workspace store")
    init.add_argument("--reset", action="store_true", help="delete an existing store first")

    ingest = sub.add_parser("ingest", help="register a folder of files (hash, kind)")
    ingest.add_argument("folder")
    ingest.add_argument("--json", action="store_true", dest="as_json")

    doc = sub.add_parser("doctor", help="check register invariants")
    doc.add_argument("--fix", action="store_true",
                     help="repair resolvable endpoints (never invents one)")

    ev = sub.add_parser("evaluate",
                        help="precision and recall against a hand-curated gold ontology")
    ev.add_argument("--corpus", default="demo_corpus/easy")
    ev.add_argument("--gold", default="benchmarks/gold/easy.json")
    ev.add_argument("--out", default="")
    ev.add_argument("--json", action="store_true", dest="as_json")

    bench = sub.add_parser("benchmark",
                           help="run the semantic benchmark against its corpus")
    bench.add_argument("--corpus", default="benchmarks/semantic/corpus")
    bench.add_argument("--expected", default="benchmarks/semantic/expected.json")
    bench.add_argument("--out", default="")
    bench.add_argument("--json", action="store_true", dest="as_json")

    inst_cmd = sub.add_parser(
        "instances", help="populate observed instances and link them (the ABox)")
    inst_cmd.add_argument("--populate", action="store_true",
                          help="create instances from CSV samples (default: on)")
    inst_cmd.add_argument("--link", action="store_true",
                          help="link instances by shared ids (default: on)")
    inst_cmd.add_argument("--max-sources", type=int, default=24)
    inst_cmd.add_argument("--json", action="store_true", dest="as_json")

    promote = sub.add_parser(
        "promote", help="promote inferred candidates into the ontology registry")
    promote.add_argument("--json", action="store_true", dest="as_json")

    model = sub.add_parser("model", help="inspect or test the analysis model")
    model.add_argument("action", choices=["status", "test"],
                       help="status: what is configured; test: make one small call")

    discover = sub.add_parser("discover", help="parse, classify, extract candidates")
    discover.add_argument("--out", default="out")
    discover.add_argument("--json", action="store_true", dest="as_json")
    discover.add_argument("--no-llm", action="store_true",
                          help="structure only; skip the model (no ontology: no concepts, "
                 "relationships, taxonomy, or prose rules)")
    discover.add_argument("--llm", action="store_true",
                          help="enable LLM-assisted extraction (opt-in; sends file text to the provider)")
    discover.add_argument("--llm-source",
                          default=os.environ.get("LEDBETTER_LLM_SOURCE", "qwen"),
                          help="qwen/llamacpp (local), local/ollama, cloud/openrouter, mercury; "
                               "default from LEDBETTER_LLM_SOURCE or qwen")
    discover.add_argument("--llm-model", default=None,
                          help="model override; default depends on --llm-source")
    discover.add_argument("--llm-max-calls", type=int, default=6,
                          help="hard cap on LLM calls per run")
    discover.add_argument("--llm-timeout", type=int, default=90,
                          help="seconds per wrapper request")
    discover.add_argument("--strict", action="store_true",
                          help="exit 2 if any candidate lacks source, locator, or quote")

    report = sub.add_parser("report", help="write coverage.md and gap-report.md")
    report.add_argument("--out", default="out")
    report.add_argument("--json", action="store_true", dest="as_json")

    conflicts = sub.add_parser("conflicts", help="list definition conflicts")
    conflicts.add_argument("--json", action="store_true", dest="as_json")

    glossary = sub.add_parser("glossary", help="reconcile a baseline CSV/XLSX glossary")
    glossary.add_argument("file")
    glossary.add_argument("--out", default="out")
    glossary.add_argument("--import", action="store_true", dest="do_import",
                          help="import new/conflicting terms as claims with provenance")

    review = sub.add_parser("review", help="adjudicate a definition conflict")
    review.add_argument("disagreement_id", nargs="?")
    review.add_argument("--list", action="store_true", help="list open conflicts")
    review.add_argument("--ruling", choices=RULINGS)
    review.add_argument("--actor")
    review.add_argument("--note")
    review.add_argument("--scope-a")
    review.add_argument("--scope-b")
    review.add_argument("--term-a")
    review.add_argument("--term-b")
    review.add_argument("--accept", action="store_true", help="accept a candidate")
    review.add_argument("--reject", action="store_true", help="reject a candidate")
    review.add_argument("--reset", action="store_true", help="return a candidate to candidate")
    review.add_argument("--bulk", action="store_true", help="apply to a filtered set")
    review.add_argument("--kind")
    review.add_argument("--standing")
    review.add_argument("--q")
    review.add_argument("--limit", type=int, default=100)
    review.add_argument("--dry-run", action="store_true")

    align = sub.add_parser("align", help="alignment pack against an adopted profile")
    asub = align.add_subparsers(dest="align_action")
    ainit = asub.add_parser("init", help="register a profile version")
    ainit.add_argument("name")
    ainit.add_argument("--version", required=True)
    ainit.add_argument("--iri")
    ainit.add_argument("--authority")
    aset = asub.add_parser("set", help="map one candidate to a profile IRI")
    aset.add_argument("candidate")
    aset.add_argument("--profile", required=True, help="name@version")
    aset.add_argument("--target", required=True)
    aset.add_argument("--match", choices=MATCH_TYPES, default="candidate")
    aset.add_argument("--status", choices=STATUSES, default="candidate")
    aset.add_argument("--actor", required=True)
    aset.add_argument("--basis")
    alist = asub.add_parser("list", help="list mappings and coverage")
    alist.add_argument("--profile")
    aexp = asub.add_parser("export", help="write alignment-pack.yaml")
    aexp.add_argument("--profile", required=True)
    aexp.add_argument("--out", default="out/alignment-pack.yaml")

    export = sub.add_parser("export", help="project the register to open formats")
    export.add_argument("--out", default="dist")
    export.add_argument("--formats", default=",".join(FORMATS),
                        help="comma-separated: " + ",".join(FORMATS))
    export.add_argument("--redact", action="store_true",
                        help="redact email/phone in exported text (declared loss)")

    serve = sub.add_parser("serve", help="run the local web UI")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--dist", default="dist")
    serve.add_argument("--out", default="out")
    serve.add_argument("--demo", action="store_true",
                       help="loopback-only demo admin; bypasses sign-in")

    diff = sub.add_parser("diff", help="compare two registers for drift")
    diff.add_argument("baseline")
    diff.add_argument("current")
    diff.add_argument("--out", default="out")
    diff.add_argument("--fail-on", choices=("none", "drift", "breaking"),
                      default="none")

    ci = sub.add_parser("ci", help="CI drift gate")
    ci.add_argument("--baseline", required=True)
    ci.add_argument("--current", required=True)
    ci.add_argument("--out", default="out")
    ci.add_argument("--fail-on", choices=("none", "drift", "breaking"),
                    default="drift")

    user = sub.add_parser("user", help="manage local users and roles")
    usub = user.add_subparsers(dest="user_action")
    uadd = usub.add_parser("add", help="create a user")
    uadd.add_argument("name")
    uadd.add_argument("--role", choices=ROLES, default="reviewer")
    uadd.add_argument("--password", help="or set LB_PASSWORD")
    usub.add_parser("list", help="list users")

    validate = sub.add_parser("validate", help="run SHACL shapes over an exported graph")
    validate.add_argument("--shapes", default="dist/shapes.ttl")
    validate.add_argument("--data", default="dist/ontology-candidate.ttl")
    validate.add_argument("--out", default="dist")

    privacy = sub.add_parser("privacy", help="scan the corpus for PII")
    privacy.add_argument("--out", default="out")

    domains = sub.add_parser("domains", help="list inferred/declared domains")
    domains.add_argument("--json", action="store_true", dest="as_json")

    similar = sub.add_parser("similar", help="propose identifier-variant matches")
    similar.add_argument("--threshold", type=float, default=0.85,
                         help="0.85 strict variants; 0.65 to include broader/narrower")
    similar.add_argument("--kind", choices=("class", "property"))
    similar.add_argument("--limit", type=int, default=30)
    similar.add_argument("--out", default="out")

    semantics = sub.add_parser("semantics", help="LLM column purposes and matches")
    semantics.add_argument("--llm", action="store_true", help="annotate columns via LLM")
    semantics.add_argument("--source", default=os.environ.get("LEDBETTER_LLM_SOURCE", "qwen"))
    semantics.add_argument("--model")
    semantics.add_argument("--max-tables", type=int, default=10)
    semantics.add_argument("--timeout", type=int, default=120)
    semantics.add_argument("--out", default="out")

    reconcile = sub.add_parser(
        "reconcile",
        help="whole-corpus LLM pass: same concept, different names across departments")
    reconcile.add_argument("--source",
                           default=os.environ.get("LEDBETTER_LLM_SOURCE", "qwen"))
    reconcile.add_argument("--model")
    reconcile.add_argument("--timeout", type=int, default=600)
    reconcile.add_argument("--out", default="out")

    demo = sub.add_parser("demo", help="seed and analyze the bundled demo corpus")
    demo.add_argument("--dir", default="demo_corpus/easy")
    demo.add_argument("--out", default="out/demo")
    demo.add_argument("--force", action="store_true")

    start = sub.add_parser("start", help="seed, analyze, and open the demo UI")
    start.add_argument("--port", type=int, default=8765)
    start.add_argument("--no-open", action="store_true")

    bundle = sub.add_parser("bundle", help="package register, reports, and exports")
    bundle.add_argument("--analysis", default="out")
    bundle.add_argument("--out", default="dist")
    bundle.add_argument("--name", default="ontology-bundle.zip")

    profile = sub.add_parser("profile", help="profile a SQLite data source")
    profile.add_argument("--source-db", required=True)
    profile.add_argument("--out", default="out")
    profile.add_argument("--max-values", type=int, default=12)
    profile.add_argument("--no-candidates", action="store_true")

    lexicon = sub.add_parser("lexicon", help="ground terms against public/private dictionaries")
    lexicon.add_argument("--synapedia", help="optional path to synapedia.db")
    lexicon.add_argument("--namespace", default="atlas")
    lexicon.add_argument("--out", default="out")

    systems = sub.add_parser("systems", help="propose links between sister systems")
    systems.add_argument("--threshold", type=float, default=0.65)
    systems.add_argument("--out", default="out")

    return parser


def _resolved_key() -> str | None:
    """The same credential the web UI would use, so CLI and UI agree."""
    from .settings import resolve_key
    key, _source = resolve_key()
    return key


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0

    needs_store = args.command not in ("diff", "ci", "bundle", "start")
    store = Store(args.db, reset=getattr(args, "reset", False)) if needs_store else None
    try:
        if args.command == "start":
            from .start import run as run_start
            return run_start(args.port, open_browser=not args.no_open,
                             db_path=args.db if args.db != "studio.db" else None)
        if args.command == "init":
            print(f"workspace ready: {store.path}")
            return 0
        if args.command == "ingest":
            try:
                rows = run_ingest(store, args.folder)
            except (FileNotFoundError, OSError) as exc:
                print(f"error: {exc}", file=sys.stderr)
                return 1
            if args.as_json:
                print(json.dumps(rows, indent=2))
            else:
                for row in rows:
                    print(f"registered  {row['kind']:<9} {row['name']}  {row['source_id'][:8]}")
                print(f"{len(rows)} file(s) registered in {store.path}")
            return 0
        if args.command == "doctor":
            from . import doctor
            if args.fix:
                for line in doctor.fix(store):
                    print(f"  FIXED {line}")
            findings = doctor.run(store)
            for finding in findings:
                print(f"  {finding['level'].upper():5} {finding['code']:26} {finding['message']}")
            errors = sum(1 for f in findings if f["level"] == "error")
            print(f"\n{len(findings)} finding(s), {errors} error(s)")
            return 1 if errors else 0

        if args.command == "evaluate":
            from .evaluation import evaluate as run_eval
            out_dir = Path(args.out) if args.out else (
                Path(args.db).parent / "evaluate-out")
            out_dir.mkdir(parents=True, exist_ok=True)
            result = run_eval(args.corpus, args.gold,
                              out_dir / "evaluate.db", out_dir)
            if args.as_json:
                print(json.dumps(result, indent=2))
            else:
                print(f"corpus   {result['corpus']}")
                print(f"gold     {result['gold']}")
                for key in ("concepts", "relations", "taxonomy", "taxonomy_proposed"):
                    m = result[key]
                    p_ = "n/a" if m["precision"] is None else f"{m['precision']:.2f}"
                    r_ = "n/a" if m["recall"] is None else f"{m['recall']:.2f}"
                    print(f"  {key:18} expected={m['expected']:2} "
                          f"predicted={m['predicted']:2} matched={m['matched']:2} "
                          f"precision={p_} recall={r_}")
                    if m["missing"] and key in ("concepts", "relations"):
                        print(f"    missing: {m['missing'][:6]}")
            return 0

        if args.command == "benchmark":
            from .benchmark import evaluate
            out_dir = Path(args.out) if args.out else (
                Path(args.db).parent / "benchmark-out")
            out_dir.mkdir(parents=True, exist_ok=True)
            # the benchmark resets its own store; never the caller's
            result = evaluate(args.corpus, args.expected,
                              out_dir / "benchmark.db", out_dir)
            cases = result.get("cases", [])
            passed = sum(1 for c in cases if c.get("ok"))
            if args.as_json:
                print(json.dumps({"passed": passed, "total": len(cases),
                                  "cases": cases}, indent=2))
            else:
                for case in cases:
                    mark = "PASS" if case.get("ok") else "FAIL"
                    print(f"  {mark}  {case['case']:<18} {case['detail']}")
                print(f"benchmark  {passed}/{len(cases)} passed")
            return 0 if passed == len(cases) else 1

        if args.command == "instances":
            from . import instances as inst_mod
            do_all = not (args.populate or args.link)
            result = {}
            if do_all or args.populate:
                result["populate"] = inst_mod.populate(
                    store, max_sources=args.max_sources)
            if do_all or args.link:
                result["link"] = inst_mod.link_instances(store)
            result["instances"] = inst_mod.count(store)
            result["edges"] = inst_mod.edge_count(store)
            if args.as_json:
                print(json.dumps(result, indent=2))
            else:
                print(f"instances  {result['instances']} observed | "
                      f"{result['edges']} edge(s)")
            return 0

        if args.command == "promote":
            from . import ontology as onto
            counts = {"concepts": onto.promote_concepts(store),
                      "predicates": onto.promote_predicates(store),
                      "rules": onto.promote_rules(store)}
            if args.as_json:
                print(json.dumps(counts, indent=2))
            else:
                print(f"promoted  {counts['concepts']} concept(s) | "
                      f"{counts['predicates']} predicate(s) | "
                      f"{counts['rules']} rule(s)")
            return 0

        if args.command == "model":
            from . import settings as app_settings
            from .jobs import _llm_options
            from .llm_extract import run_resilient
            data = app_settings.load(args.db)
            status = app_settings.llm_status(data)
            if args.action == "status":
                print(f"configured  {'yes' if status['configured'] else 'no'}")
                print(f"provider    {status['provider']}")
                print(f"model       {status['model']}")
                if status.get("endpoint"):
                    print(f"endpoint    {status['endpoint']}")
                if status.get("key_origin"):
                    print(f"key         {status['key_origin']}"
                          f" {status.get('key_fingerprint') or ''}".rstrip())
                print(f"note        {status['reason']}")
                return 0 if status["configured"] else 1
            options = _llm_options(args.db)
            if options is None:
                print(f"no model configured: {status['reason']}")
                return 1
            started = time.monotonic()
            raw, error, _cached = run_resilient(
                "Reply with the single word: ready.", options, Path("out"))
            elapsed = int((time.monotonic() - started) * 1000)
            if raw:
                print(f"ok          {options.source} answered in {elapsed} ms: "
                      f"{str(raw).strip()[:80]}")
                return 0
            print(f"failed      {options.source}: {error or 'no response'}")
            return 1

        if args.command == "discover":
            _key = _resolved_key()
            _enabled = (not args.no_llm) and (bool(_key) or args.llm)
            if not _enabled:
                print("mode        STRUCTURE ONLY (no model: no concepts, "
                      "relationships, taxonomy, or prose rules; a schema "
                      "profile, not an ontology)")
            llm = LLMOptions(enabled=_enabled, source=args.llm_source,
                             model=args.llm_model, max_calls=args.llm_max_calls,
                             timeout=args.llm_timeout, api_key=_key)
            manifest = run_discover(store, args.out, llm=llm)
            if args.as_json:
                print(json.dumps(manifest["counts"], indent=2))
            else:
                c = manifest["counts"]
                print(f"discovered  {c['tables']} tables | {c['candidates']} candidates | "
                      f"{c['spans']} spans | {c['definitions']} definitions | "
                      f"{c['disagreements']} conflicts | {c['gaps']} gaps")
                if manifest.get("llm"):
                    s = manifest["llm"]
                    print(f"llm         {s['calls']} calls | "
                          f"{s['accepted']['definitions']} definitions | "
                          f"{s['accepted']['concepts']} concepts | "
                          f"{s['accepted']['relations']} relations | "
                          f"{s['rejected']} rejected | {len(s['errors'])} errors")
                print(f"register    {args.out}/register.yaml")
                p = manifest["provenance"]
                print(f"provenance  {'PASS' if p['ok'] else 'FAIL'} "
                      f"({p['with_span']}/{p['candidates']} cited)")
            if args.strict and not manifest["provenance"]["ok"]:
                print("provenance gate failed: candidates without evidence", file=sys.stderr)
                return 2
            return 0
        if args.command == "report":
            result = run_report(store, args.out)
            if args.as_json:
                print(json.dumps(result, indent=2))
            else:
                print(f"wrote {result['coverage']}")
                print(f"wrote {result['gap_report']}")
            return 0
        if args.command == "conflicts":
            rows = store.disagreements()
            if args.as_json:
                print(json.dumps([dict(r) for r in rows], indent=2))
            elif not rows:
                print("no open conflicts")
            else:
                for d in rows:
                    print(f"{d['disagreement_id'][:8]}  {d['term']}: {d['holder_a']} "
                          f"({d['at_a']}) vs {d['holder_b']} ({d['at_b']}) [{d['status']}]")
            return 0
        if args.command == "glossary":
            try:
                rows = read_glossary(args.file)
                result = reconcile(store, rows)
                imported = None
                if args.do_import:
                    imported = import_rows(store, rows, args.file)
                    result = reconcile(store, rows)
                out = Path(args.out) / "glossary-report.md"
                glossary_report(result, out)
            except (ValueError, OSError, RuntimeError) as exc:
                print(f"error: {exc}", file=sys.stderr)
                return 1
            print(f"matched {len(result['matched'])} | conflicting {len(result['conflicting'])} | "
                  f"new {len(result['new'])} | missing {len(result['missing'])}")
            if imported is not None:
                print(f"imported {len(imported['new'])} new | "
                      f"{len(imported['conflicting'])} conflicting claim(s) | "
                      f"{imported['disagreements_created']} conflict row(s)")
            print(f"wrote {out}")
            return 0
        if args.command == "user":
            action = args.user_action or "list"
            if action == "add":
                password = args.password or os.environ.get("LB_PASSWORD", "")
                try:
                    created = add_user(store, args.name, args.role, password)
                except ValueError as exc:
                    print(f"error: {exc}", file=sys.stderr)
                    return 1
                print(f"user added: {created['name']} ({created['role']})")
                return 0
            for u in list_users(store):
                print(f"{u['name']:<24} {u['role']:<10} {u['created_at']}")
            return 0
        if args.command == "align":
            action = args.align_action or "list"
            if action == "init":
                profile_id = ensure_profile(store, args.name, args.version,
                                            args.iri, args.authority)
                print(f"profile registered: {args.name}@{args.version} "
                      f"({profile_id[:8]})")
                return 0
            if action == "set":
                profile = find_profile(store, args.profile)
                if profile is None:
                    print(f"error: unknown profile {args.profile}", file=sys.stderr)
                    return 1
                try:
                    result = set_mapping(store, args.candidate,
                                         profile["profile_id"], args.target,
                                         args.match, args.actor, args.basis,
                                         args.status)
                except ValueError as exc:
                    print(f"error: {exc}", file=sys.stderr)
                    return 1
                print(f"{result['candidate']} -> {result['target_iri']} "
                      f"[{result['match_type']}/{result['status']}]")
                return 0
            if action == "export":
                profile = find_profile(store, args.profile)
                if profile is None:
                    print(f"error: unknown profile {args.profile}", file=sys.stderr)
                    return 1
                result = export_pack(store, profile["profile_id"], args.out)
                print(f"wrote {result['path']} | {result['mappings']} mapping(s) | "
                      f"{result['unresolved']} unresolved")
                return 0
            profile = find_profile(store, args.profile) if args.profile else None
            if args.profile and profile is None:
                print(f"error: unknown profile {args.profile}", file=sys.stderr)
                return 1
            pid = profile["profile_id"] if profile else None
            rows = mappings(store, pid)
            for m in rows:
                print(f"{m['candidate_label']} -> {m['target_iri']} "
                      f"[{m['match_type']}/{m['status']}]")
            if not rows:
                print("no mappings")
            if pid:
                cov = coverage(store, pid)
                print(f"{cov['mapped']}/{cov['classes']} classes mapped | "
                      f"{cov['asserted']} asserted | {len(cov['unmapped'])} unresolved")
            return 0
        if args.command == "export":
            selected = [f.strip() for f in args.formats.split(",") if f.strip()]
            try:
                manifest = run_export(store, args.out, selected,
                                      redact=getattr(args, "redact", False))
            except Exception as exc:
                print(f"export failed: {exc}", file=sys.stderr)
                return 1
            print(f"exported    {', '.join(selected)} -> {args.out}")
            print(f"loss report {manifest['loss_report']}")
            return 0
        if args.command == "review":
            action = ("accept" if args.accept else "reject" if args.reject
                      else "reset" if args.reset else None)
            if args.bulk:
                rows = store.candidates_filtered(
                    kind=args.kind or "", standing=args.standing or "",
                    q=args.q or "", limit=args.limit)
                if args.dry_run:
                    for r in rows:
                        print(f"{r['candidate_id'][:8]}  {r['kind']:<10} "
                              f"{r['standing']:<12} {r['label']}")
                    print(f"{len(rows)} candidate(s)")
                    return 0
                if not action or not args.actor:
                    parser.error("--bulk requires --accept/--reject/--reset and --actor")
                result = bulk_decide(store, [r["candidate_id"] for r in rows],
                                     action, args.actor, args.note)
                print(f"{result['action']}: {result['count']} candidate(s)")
                return 0
            if args.disagreement_id and action:
                if not args.actor:
                    parser.error("candidate decisions require --actor")
                result = decide_candidate(store, args.disagreement_id, action,
                                          args.actor, args.note)
                print(f"{result['label']}: {result['from']} -> {result['to']}")
                return 0
            if args.list or not args.disagreement_id:
                for d in store.disagreements():
                    print(f"{d['disagreement_id'][:8]}  {d['term']}: {d['holder_a']} "
                          f"({d['at_a']}) vs {d['holder_b']} ({d['at_b']}) "
                          f"[{d['status']}]")
                return 0
            if not args.ruling or not args.actor:
                parser.error("review requires --ruling and --actor")
            try:
                result = resolve(store, args.disagreement_id, args.ruling,
                                 args.actor, note=args.note,
                                 scope_a=args.scope_a, scope_b=args.scope_b,
                                 term_a=args.term_a, term_b=args.term_b)
            except ValueError as exc:
                print(f"error: {exc}", file=sys.stderr)
                return 1
            print(f"{result['ruling']}: {result['status']} "
                  f"(review event {result['review_event'][:8]})")
            return 0
        if args.command in ("diff", "ci"):
            try:
                result = compare(load_register(args.baseline),
                                 load_register(args.current),
                                 str(args.baseline), str(args.current))
            except (FileNotFoundError, ValueError) as exc:
                print(f"error: {exc}", file=sys.stderr)
                return 1
            md, _ = write_report(result, args.out)
            s = result["summary"]
            print(f"added {s['added']} | removed {s['removed']} | "
                  f"renamed {s['renamed']} | retyped {s['retyped']} | "
                  f"changed {s['changed']} | standing {s['standing_changed']}")
            print(f"drift {'yes' if result['drift'] else 'no'} | "
                  f"breaking {'yes' if result['breaking'] else 'no'} | wrote {md}")
            fail_on = args.fail_on
            failed = ((fail_on == "drift" and result["drift"])
                      or (fail_on == "breaking" and result["breaking"]))
            return 2 if failed else 0
        if args.command == "privacy":
            result = scan_corpus(store)
            path = write_pii_report(result, args.out)
            t = result["totals"]
            print(f"email {t['email']} | phone {t['phone']} | {len(result['sources'])} source(s)")
            print(f"wrote {path}")
            return 0
        if args.command == "validate":
            try:
                result = run_validate(args.shapes, args.data, args.out)
            except Exception as exc:
                print(f"validate failed: {exc}", file=sys.stderr)
                return 1
            print(f"conforms: {'yes' if result['conforms'] else 'no'} | "
                  f"wrote {Path(args.out) / 'conformance-report.md'}")
            return 0 if result["conforms"] else 3
        if args.command == "domains":
            rows = list_domains(store)
            if args.as_json:
                print(json.dumps([dict(r) for r in rows], indent=2))
            elif not rows:
                print("no domains inferred (need two independent signal classes)")
            else:
                for r in rows:
                    print(f"{r['name']:<14} {r['status']:<10} "
                          f"sources={r['sources']} tables={r['tables']}  {r['basis']}")
            return 0
        if args.command == "similar":
            pairs = similar_pairs(store, args.threshold, args.kind, args.limit)
            path = write_similarity_report(pairs, args.out, args.threshold)
            for p in pairs[:12]:
                print(f"{p['score']:.3f}  {p['kind']:<8} {p['a']}  <->  {p['b']}  "
                      f"[{p['assessment']}]")
            print(f"{len(pairs)} pair(s) | wrote {path}")
            return 0
        if args.command == "lexicon":
            stats = ground_lexicon(store, args.synapedia, args.namespace)
            report = lexicon_report(store, args.out)
            print(f"lexicon  {stats['terms']} terms | {stats['public']} public | "
                  f"{stats['private']} private | {stats['ghost']} ghost")
            print(f"wrote {args.out}/lexicon.md")
            return 0
        if args.command == "demo":
            folder = seed_demo(args.dir, force=args.force)
            rows = run_ingest(store, str(folder))
            run_discover(store, args.out)
            run_report(store, args.out)
            print(f"demo corpus  {folder}")
            print(f"registered   {len(rows)} file(s)")
            print(f"report       {args.out}/coverage.md")
            return 0
        if args.command == "bundle":
            target, count = build_bundle(args.analysis, args.out,
                                         Path(args.out) / args.name)
            print(f"bundle  {target}")
            print(f"files   {count}")
            return 0
        if args.command == "systems":
            count = propose_system_links(store, args.threshold)
            path = write_system_report(store, args.out)
            print(f"{count} cross-system link(s) proposed | wrote {path}")
            return 0
        if args.command == "profile":
            result = profile_database(store, args.source_db, args.out, args.max_values)
            added = ({} if args.no_candidates else
                     add_profile_candidates(store, result["source_id"]))
            print(f"profiled {result['tables']} tables | "
                  f"{result['columns']} columns")
            if added:
                print(f"added {added['keys']} key candidate(s) | "
                      f"{added['value_sets']} value set(s)")
            print(f"wrote {args.out}/profile.md")
            return 0
        if args.command == "reconcile":
            from .reconcile import propose as reconcile_corpus
            options = LLMOptions(enabled=True, source=args.source,
                                 model=args.model, timeout=args.timeout,
                                 max_tokens=8000, api_key=_resolved_key())
            print(f"reconciling via {args.source} "
                  f"({args.model or 'default model'}): cluster sweep, then "
                  f"batched adjudication of candidate pairs")
            stats = reconcile_corpus(store, options, args.out)
            print(f"{stats['accepted']} proposal(s) | {stats['pairs']} candidate pair(s) "
                  f"| {stats['unrelated']} unrelated | "
                  f"{stats['calls']} call(s) ({stats['sweep_calls']} sweep, "
                  f"{stats['batches']} adjudication) | "
                  f"{len(stats['errors'])} error(s)")
            for err in stats["errors"]:
                print(f"  error: {err}")
            print(f"wrote {Path(args.out) / 'reconciliation.md'}")
            return 0
        if args.command == "semantics":
            if args.llm:
                options = LLMOptions(enabled=True, source=args.source,
                                     model=args.model,
                                     max_calls=args.max_tables,
                                     timeout=args.timeout,
                                     api_key=_resolved_key())
                stats = annotate_all(store, options, args.out, args.max_tables)
                print(f"annotated {stats['accepted']} column(s) | "
                      f"{stats['rejected']} rejected | {stats['missing']} missing | "
                      f"{len(stats['errors'])} error(s)")
            rows = store.purposes()
            print(f"{len(rows)} purpose(s) stored")
            matches = propose_matches(store)
            path = write_column_matches(matches, args.out)
            for m in matches[:12]:
                print(f"{m['purpose']:<22} {m['a']}  <->  {m['b']}  [{m['context']}]")
            print(f"{len(matches)} match(es) | wrote {path}")
            return 0
        if args.command == "serve":
            import uvicorn

            from .web import create_app as web_app
            if args.demo and args.host not in ("127.0.0.1", "localhost", "::1"):
                print("--demo is loopback-only; use --host 127.0.0.1", file=sys.stderr)
                return 2
            url = f"http://{args.host}:{args.port}"
            print(f"serving {url}  (ctrl-c to stop)")
            uvicorn.run(web_app(store.path, args.dist, args.out, demo=args.demo),
                        host=args.host, port=args.port, log_level="warning")
            return 0
    finally:
        if store is not None:
            store.close()

    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

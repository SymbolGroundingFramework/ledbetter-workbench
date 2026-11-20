"""P0 pipeline: register → parse → classify → candidates → reports."""
from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from .changes import screen as screen_changes, write as write_changes
from .codex import parse_python
from .conflicts import detect
from .domains import infer_domains
from .emailx import iter_email_definitions
from .extract import build, classify
from .htmltext import html_to_markdown, looks_like_html
from .ingest import register
from .llm_extract import LLMOptions, extract_sources
from .model import Gap, Table
from .parsers import parse_dbt, parse_ddl
from . import etl
from .generic_code import extract_guards, parse_generic
from .office import docx_text, pdf_text
from .schemas import parse_schema
from .lineage import extract as extract_lineage, extract_columns
from .decisions import store_claims as store_decision_claims
from .procs import extract_procedures
from .prose import parse_markdown
from .provenance import audit
from .report import write_register, write_reports
from .store import Store, now
from .systems import propose_links, write_domain_docs
from .tabledomains import infer as infer_table_domains


def run_ingest(store: Store, folder: str) -> list[dict]:
    return register(folder, store)


def run_discover(store: Store, out_dir: str = "out",
                 llm: LLMOptions | None = None,
                 progress=None) -> dict:
    """Parse every registered source, store structure, build candidates.

    ``progress(done, total, name)`` is optional and exists so a long corpus can
    say which file it is on instead of showing a frozen percentage.
    """
    saved_mappings = [dict(r) for r in store.conn.execute("SELECT * FROM mapping")]
    store.clear_derived()
    tables: list[Table] = []
    lines_by_source: dict[str, list[str]] = {}
    source_for_table: dict[str, str] = {}
    system_for_source: dict[str, str] = {}
    department_for_source: dict[str, str] = {}
    context_for_source: dict[str, str] = {}
    gaps: list[Gap] = []

    sources = [s for s in store.sources() if s["status"] != "stale"]
    total = len(sources)
    for index, source in enumerate(sources, start=1):
        if progress:
            try:
                progress(index, total, source["display_name"])
            except Exception:  # noqa: BLE001 - progress must never break a run
                pass
        sid = source["source_id"]
        system_for_source[sid] = source["system"] or "default"
        department_for_source[sid] = source["department"] or ""
        context_for_source[sid] = source["context"] or ""
        path = Path(source["uri"])
        if not path.exists():
            store.set_source_status(sid, "failed")
            gaps.append(Gap("other", source["display_name"], "registered file no longer exists"))
            continue
        kind = source["kind"]

        suffix = path.suffix.lower()
        if suffix in (".dtsx", ".xml", ".json", ".ktr", ".kjb", ".item") \
                or kind in ("catalog", "other"):
            try:
                raw = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                raw = ""
            edges = etl.extract(raw, suffix)
            if edges:
                for edge in edges:
                    store.add_lineage(sid, source["display_name"], edge)
                store.set_source_status(sid, "parsed")
                continue

        if kind == "database":
            store.set_source_status(sid, "parsed")
            continue

        if kind == "email":
            count = 0
            for rec in iter_email_definitions(path):
                store.add_definition(rec, sid, rec.definition)
                store.add_steward(rec.holder, rec.role, sid, 1, rec.definition)
                count += 1
            if count == 0:
                gaps.append(Gap("other", source["display_name"],
                                "no definitional statements found in this mailbox"))
            store.set_source_status(sid, "parsed")
            continue

        try:
            size = path.stat().st_size
        except OSError:
            size = 0
        if size > 64 * 1024 * 1024:
            store.set_source_status(sid, "failed")
            gaps.append(Gap("other", source["display_name"],
                            f"file is {size // (1024 * 1024)} MB; over the 64 MB "
                            "single-file limit — split it or supply page-sized files"))
            continue

        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError as exc:
            store.set_source_status(sid, "failed")
            gaps.append(Gap("other", source["display_name"],
                            f"cannot read file: {exc}"))
            continue
        lines_by_source[sid] = text.splitlines()

        if kind == "document":
            suffix = path.suffix.lower()
            try:
                head = path.open("rb").read(8)
            except OSError:
                head = b""
            if suffix == ".dtsx" or (suffix == ".xml" and b"DTS:Executable" in head + path.read_bytes()[:4000]):
                # An SSIS package is a graph of connections and data flows, not
                # prose. Reading it as a document produced a false "no
                # definitions" gap, which is worse than an honest one.
                gaps.append(Gap("other", source["display_name"],
                                "SSIS package (.dtsx): structural parser not implemented; "
                                "connections, data flows, and column mappings are not extracted"))
                store.set_source_status(sid, "failed")
                continue
            if suffix == ".pdf" or head.startswith(b"%PDF"):
                extracted, error = pdf_text(path)
                if error:
                    gaps.append(Gap("other", source["display_name"], error))
                    store.set_source_status(sid, "failed")
                    continue
                text = extracted
                lines_by_source[sid] = text.splitlines()
            elif suffix == ".docx":
                extracted, error = docx_text(path)
                if error:
                    gaps.append(Gap("other", source["display_name"], error))
                    store.set_source_status(sid, "failed")
                    continue
                text = extracted
                lines_by_source[sid] = text.splitlines()
            if suffix in (".xlsx", ".pptx"):
                gaps.append(Gap("other", source["display_name"],
                                "Office container (XLSX/PPTX) is not parsed as prose; "
                                "export as CSV/Markdown"))
                store.set_source_status(sid, "failed")
                continue
            if head.startswith(b"PK\x03\x04") and suffix != ".docx":
                gaps.append(Gap("other", source["display_name"],
                                "ZIP container with no text extractor"))
                store.set_source_status(sid, "failed")
                continue
            if head.startswith(b"\xd0\xcf\x11\xe0"):
                gaps.append(Gap("other", source["display_name"],
                                "legacy binary Office file is not supported; export as Markdown/CSV"))
                store.set_source_status(sid, "failed")
                continue
            if suffix in (".html", ".htm") or looks_like_html(text):
                text = html_to_markdown(text)
                lines_by_source[sid] = text.splitlines()
            # decisions and rationale from tickets/emails/documents
            try:
                store_decision_claims(store, text, source["display_name"])
            except Exception:  # noqa: BLE001 - decisions are a bonus
                pass
            records = parse_markdown(text)
            for rec in records:
                quoted = (lines_by_source[sid][rec.line - 1].strip()
                          if 0 < rec.line <= len(lines_by_source[sid]) else rec.definition)
                store.add_definition(rec, sid, quoted)
                store.add_steward(rec.holder, rec.role, sid, rec.line, quoted)
            if not records:
                gaps.append(Gap("other", source["display_name"],
                                "no definitional statements found in this document"))
            store.set_source_status(sid, "parsed")
            continue

        if kind == "email":
            records = list(iter_email_definitions(path))
            for rec in records:
                store.add_definition(rec, sid, rec.definition)
                store.add_steward(rec.holder, rec.role, sid, 1, rec.definition)
            if not records:
                gaps.append(Gap("other", source["display_name"],
                                "no definitional statements found in this mailbox"))
            store.set_source_status(sid, "parsed")
            continue

        if kind == "code":
            if path.suffix.lower() == ".py":
                records, code_gaps = parse_python(text, source["display_name"])
            else:
                records, code_gaps = parse_generic(
                    text, source["display_name"], path.suffix.lower())
            # business-logic guards from method bodies -> conditional rule candidates
            try:
                for guard in extract_guards(text, source["display_name"],
                                            path.suffix.lower()):
                    store.conn.execute(
                        """INSERT OR IGNORE INTO rule
                           (rule_id, statement, kind, subject, expression,
                            evidence, status, source, version, created_at)
                           VALUES (?,?,?,?,?,?,?,?,?,?)""",
                        (uid("rule", source["display_name"], str(guard["line"])),
                         f"In {source['display_name']}: {guard['text'][:160]}",
                         "conditional", "", guard["text"][:240],
                         f"{source['display_name']}:{guard['line']}",
                         "proposed", f"code:{guard['lang']}", 1, now()))
                store.conn.commit()
            except Exception:  # noqa: BLE001 - guard extraction is a bonus
                pass
            gaps.extend(code_gaps)
            existing_classes = {(r["system"], r["department"], r["context"] or "", r["label"].lower()):
                                r["candidate_id"]
                                for r in store.candidates() if r["kind"] == "class"}
            system = source["system"] or "default"
            department = source["department"] or ""
            for cand in records:
                cand.system = system
                cand.department = department
                key = (system, department, cand.context or "", cand.label.lower())
                if cand.kind == "class" and key in existing_classes:
                    store.add_evidence(existing_classes[key], sid,
                                       cand.selector_kind, cand.selector, cand.quoted)
                    continue
                candidate_id = store.add_candidate(cand, sid)
                if cand.kind == "class":
                    existing_classes[key] = candidate_id
            if not records:
                gaps.append(Gap("other", source["display_name"],
                                "code file parsed but produced no classes"))
            store.set_source_status(sid, "parsed")
            continue

        if kind == "catalog":
            try:
                raw = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                raw = ""
            records = parse_schema(raw, source["display_name"])
            if records:
                system = source["system"] or "default"
                department = source["department"] or ""
                context = source["context"] or ""
                for cand in records:
                    cand.system = system
                    cand.department = department
                    cand.context = context
                    store.add_candidate(cand, sid)
                store.set_source_status(sid, "parsed")
                continue
            gaps.append(Gap("other", source["display_name"],
                            "catalog file is not a recognized schema "
                            "(OpenAPI or Avro); no classes extracted"))
            store.set_source_status(sid, "failed")
            continue

        if kind not in ("ddl", "yaml"):
            gaps.append(Gap("other", source["display_name"],
                            f"no P0/P1 extractor for kind '{kind}'"))
            continue

        if kind == "ddl":
            try:
                for edge in extract_lineage(text):
                    store.add_lineage(sid, source["display_name"], edge)
                for edge in extract_columns(text):
                    store.add_column_lineage(sid, source["display_name"], edge)
            except Exception as exc:  # noqa: BLE001 - lineage is a bonus, not a gate
                gaps.append(Gap("other", source["display_name"],
                                f"lineage extraction failed: {type(exc).__name__}"))
            try:
                proc_stats = extract_procedures(store, sid,
                                                source["display_name"], text)
                if proc_stats["procedures"]:
                    store.set_source_status(sid, "parsed")
            except Exception as exc:  # noqa: BLE001 - a proc parse fault is a gap
                gaps.append(Gap("other", source["display_name"],
                                f"procedure extraction failed: {type(exc).__name__}"))
        try:
            parsed, parse_gaps = (parse_ddl(text, source["display_name"]) if kind == "ddl"
                                  else parse_dbt(text, source["display_name"]))
        except Exception as exc:  # a parser bug must be a gap, not a crash
            store.set_source_status(sid, "failed")
            gaps.append(Gap("other", source["display_name"],
                            f"parser error: {exc.__class__.__name__}: {exc}"))
            continue

        gaps.extend(parse_gaps)
        if not parsed and not parse_gaps:
            gaps.append(Gap("other", source["display_name"],
                            "parsed but produced no tables/models"))
        for table in parsed:
            if table.name in source_for_table:
                gaps.append(Gap("other", table.name,
                                f"duplicate table name in {source['display_name']}; both kept"))
            source_for_table[table.name] = sid
            table.role = classify(table)
            table.source_id = sid
            store.add_table(sid, table)
            tables.append(table)
        store.set_source_status(sid, "parsed")

    candidates, build_gaps = build(tables, lines_by_source, source_for_table)
    gaps.extend(build_gaps)
    existing = {(r["kind"], r["label"].lower(), r["system"], r["department"],
                 r["context"] or ""): r["candidate_id"] for r in store.candidates()}
    for cand in candidates:
        sid = cand.source_id or source_for_table.get(cand.anchor.split(".")[0])
        if not sid:
            continue
        system = system_for_source.get(sid, "default")
        department = department_for_source.get(sid, "")
        context = context_for_source.get(sid, "")
        cand.system = system
        cand.department = department
        cand.context = context
        key = (cand.kind, cand.label.lower(), system, department, context)
        if key in existing:
            candidate_id = existing[key]
            store.add_evidence(candidate_id, sid, cand.selector_kind,
                               cand.selector, cand.quoted)
            if cand.kind == "class":
                store.update_candidate_meta(candidate_id, cand.role_code,
                                            cand.definition, cand.extractor)
            continue
        candidate_id = store.add_candidate(cand, sid)
        existing[key] = candidate_id
    for gap in gaps:
        subject_table = gap.subject.split(".")[0]
        store.add_gap(gap, source_for_table.get(subject_table))

    llm_stats = None
    if llm is not None and llm.enabled:
        # The model is an optional advisor.  Any failure here degrades to a gap
        # so a run that produced a full deterministic register still completes.
        try:
            llm_stats = extract_sources(store, out_dir, llm, store.sources(),
                                        progress=progress)
        except Exception as exc:  # noqa: BLE001 - LLM faults never fail a run
            llm_stats = {"enabled": True, "error": f"{type(exc).__name__}: {exc}",
                         "calls": 0, "accepted": {}, "rejected": 0, "errors": []}
            store.add_gap(Gap("other", "LLM extraction",
                              f"LLM extraction skipped: {type(exc).__name__}: {exc}"))

    # Rediscovery rebuilds candidate rows; carry reviewer alignment work across
    # when the candidate still exists, and report what could not be carried.
    mappings_restored, mappings_dropped = _restore_mappings(store, saved_mappings)
    for target in mappings_dropped:
        store.add_gap(Gap("other", target,
                          "alignment mapping dropped: candidate no longer exists"))

    if llm is not None and llm.enabled:
        try:
            table_domains = infer_table_domains(store, llm, out_dir,
                                                max_tables=llm.table_domain_calls)
        except Exception as exc:  # noqa: BLE001
            gaps.append(Gap("other", "table domains",
                            f"table-domain inference skipped: {type(exc).__name__}"))
    conflicts_created = detect(store)
    domains_created = infer_domains(store)
    links_created = propose_links(store)

    # White-paper gate: plausibility is cheap, evidence is not.  Any candidate
    # that cannot produce a source, a locator, and a quote becomes a gap.
    prov = audit(store)
    for miss in prov["missing"]:
        store.add_gap(Gap("no_evidence", miss["candidate"], miss["reason"]))

    write_register(store, out_dir)
    write_domain_docs(store, out_dir)
    # What moved since the last run, before this run's snapshot is written.
    changes = screen_changes(store, out_dir)
    write_changes(out_dir, changes)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    manifest = {
        "run_id": run_id,
        "started_at": now(),
        "sources": [dict(s) for s in store.sources()],
        "counts": store.counts(),
        "tables_by_role": _roles(store),
        "conflicts_created": conflicts_created,
        "domains_created": domains_created,
        "mappings_restored": mappings_restored,
        "mappings_dropped": len(mappings_dropped),
        "llm": llm_stats,
        "provenance": prov,
        "gaps": len(gaps),
        "changes": changes,
    }
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "run.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Keep every run so `lb diff` has a real baseline, not a remembered one.
    runs = out / "runs" / run_id
    runs.mkdir(parents=True, exist_ok=True)
    for name in ("register.yaml", "register.json", "run.json"):
        shutil.copy2(out / name, runs / name)
    (out / "runs" / "latest.json").write_text(
        json.dumps({"run_id": run_id, "path": str(runs)}), encoding="utf-8")
    return manifest


def run_report(store: Store, out_dir: str = "out") -> dict:
    coverage, gap_report = write_reports(store, out_dir)
    return {"coverage": str(coverage), "gap_report": str(gap_report), "counts": store.counts()}


def _roles(store: Store) -> dict[str, int]:
    roles: dict[str, int] = {}
    for row in store.tables():
        roles[row["role"]] = roles.get(row["role"], 0) + 1
    return roles


def _restore_mappings(store: Store, rows: list[dict]) -> tuple[int, list[str]]:
    restored, dropped = 0, []
    for m in rows:
        exists = store.conn.execute(
            "SELECT 1 FROM type_candidate WHERE candidate_id=?",
            (m["candidate_id"],)).fetchone()
        if not exists:
            dropped.append(m["target_iri"])
            continue
        evidence = m["evidence_span"]
        if evidence and not store.conn.execute(
                "SELECT 1 FROM artifact_span WHERE span_id=?", (evidence,)).fetchone():
            evidence = None
        store.conn.execute(
            """INSERT OR REPLACE INTO mapping
               (mapping_id, candidate_id, profile_id, target_iri, match_type,
                assessment_basis, evidence_span, reviewer, status,
                effective_date, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (m["mapping_id"], m["candidate_id"], m["profile_id"],
             m["target_iri"], m["match_type"], m["assessment_basis"], evidence,
             m["reviewer"], m["status"], m["effective_date"], m["created_at"]))
        restored += 1
    store.conn.commit()
    return restored, dropped

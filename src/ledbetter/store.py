"""SQLite store for the Workbench. One home: `studio.db` (DECISIONS D3)."""
from __future__ import annotations

import json
import sqlite3
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .model import Candidate, Definition, Gap

if getattr(sys, "frozen", False):
    SCHEMA_PATH = Path(sys._MEIPASS) / "schema.sql"
else:
    SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
NS = uuid.UUID("6f1c0d9e-3f7a-5b2e-9d1c-0a4b8e7f2c11")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def uid(*parts: str) -> str:
    return str(uuid.uuid5(NS, "|".join(parts)))


class Store:
    # Everything derived from the corpus.  Users and job history survive a
    # "start clean" because they are workspace state, not analysis output.
    CORPUS_TABLES = (
        "candidate_evidence", "artifact_span", "type_candidate", "source_table",
        "definition_claim", "disagreement", "domain_membership", "domain",
        "gap_item", "column_purpose", "column_type", "competency_question",
        "conformance_result", "data_profile", "drift_event", "lexicon_entry",
        "sense", "term_link", "mapping", "profile", "projection_run",
        "review_event", "steward_candidate", "system_link", "source",
    )

    def __init__(self, path: str | Path = "studio.db", reset: bool = False):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if reset and self.path.exists():
            self.path.unlink()
        # A background analysis writes while a reviewer decides. Five seconds
        # (SQLite's default) turns a slow shard into a 500; wait instead.
        self.conn = sqlite3.connect(self.path, timeout=30)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute("PRAGMA busy_timeout = 30000")
        if not self._has_schema():
            if not SCHEMA_PATH.exists():
                raise FileNotFoundError(f"schema.sql not found at {SCHEMA_PATH}")
            self.conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
            self.conn.commit()
        self._migrate()

    def clear_corpus(self) -> None:
        """Empty the register in place, keeping users and job history.

        Deleting the database file fails on Windows whenever another
        connection holds it open, which is normal for a running server.
        """
        self.conn.execute("PRAGMA foreign_keys = OFF")
        try:
            for table in self.CORPUS_TABLES:
                try:
                    self.conn.execute(f"DELETE FROM {table}")
                except sqlite3.OperationalError:
                    continue
            self.conn.commit()
        finally:
            self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute("PRAGMA busy_timeout = 30000")

    def _migrate(self) -> None:
        """Additive migrations for stores created before a schema change."""
        for table in ("source", "source_table", "type_candidate"):
            cols = {r[1] for r in self.conn.execute(f"PRAGMA table_info({table})")}
            if "context" not in cols and table in ("source", "type_candidate"):
                self.conn.execute(
                    f"ALTER TABLE {table} ADD COLUMN context TEXT NOT NULL DEFAULT ''")
            if "system" not in cols:
                self.conn.execute(
                    f"ALTER TABLE {table} ADD COLUMN system TEXT NOT NULL DEFAULT 'default'")
            if "department" not in cols:
                self.conn.execute(
                    f"ALTER TABLE {table} ADD COLUMN department TEXT NOT NULL DEFAULT ''")
        claim_cols = {r[1] for r in self.conn.execute(
            "PRAGMA table_info(definition_claim)")}
        for name, ddl in (
                ("assertion_mode", "TEXT NOT NULL DEFAULT 'stated'"),
                ("polarity", "TEXT NOT NULL DEFAULT 'positive'"),
                ("conditions", "TEXT NOT NULL DEFAULT ''"),
                ("exceptions", "TEXT NOT NULL DEFAULT ''")):
            if name not in claim_cols:
                self.conn.execute(
                    f"ALTER TABLE definition_claim ADD COLUMN {name} {ddl}")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS table_match (
                   match_id TEXT PRIMARY KEY,
                   a_key TEXT NOT NULL, b_key TEXT NOT NULL,
                   a_table TEXT NOT NULL, b_table TEXT NOT NULL,
                   a_unit TEXT NOT NULL DEFAULT '', b_unit TEXT NOT NULL DEFAULT '',
                   department TEXT NOT NULL DEFAULT '',
                   score REAL, coverage REAL, relationship TEXT, confidence REAL,
                   rationale TEXT,
                   conditions TEXT NOT NULL DEFAULT '[]',
                   purpose TEXT NOT NULL DEFAULT '',
                   differences TEXT NOT NULL DEFAULT '[]',
                   status TEXT NOT NULL DEFAULT 'proposed',
                   method TEXT NOT NULL, created_at TEXT NOT NULL)""")
        proposal_cols = {r[1] for r in self.conn.execute(
            "PRAGMA table_info(reconcile_proposal)")}
        for column in ("context_a", "context_b"):
            if column not in proposal_cols:
                self.conn.execute(
                    f"ALTER TABLE reconcile_proposal ADD COLUMN {column} "
                    "TEXT NOT NULL DEFAULT ''")
        concept_cols = {r[1] for r in self.conn.execute("PRAGMA table_info(concept)")}
        candidate_cols = {r[1] for r in self.conn.execute(
            "PRAGMA table_info(type_candidate)")}
        event_cols = {r[1] for r in self.conn.execute(
            "PRAGMA table_info(review_event)")}
        if event_cols and "retired_at" not in event_cols:
            self.conn.execute(
                "ALTER TABLE review_event ADD COLUMN retired_at TEXT")
        review_sql = self.conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='review_event'"
        ).fetchone()
        if review_sql and "concept" not in (review_sql[0] or ""):
            # Older stores cannot record axiom review events; rebuild the CHECK,
            # then relabel the fallback rows the axiom registry wrote.
            self.conn.executescript("""
                ALTER TABLE review_event RENAME TO review_event_old;
                CREATE TABLE review_event (
                    event_id         TEXT PRIMARY KEY,
                    subject_kind     TEXT NOT NULL CHECK (subject_kind IN
                        ('candidate','concept','predicate','rule','mapping',
                         'disagreement','axiom')),
                    subject_id       TEXT NOT NULL,
                    action           TEXT NOT NULL CHECK (action IN
                        ('accept','reject','defer','edit','split','merge',
                         'retire','adjudicate')),
                    actor            TEXT NOT NULL,
                    at               TEXT NOT NULL,
                    scope            TEXT,
                    note             TEXT,
                    retired_at       TEXT
                );
                INSERT INTO review_event
                    (event_id, subject_kind, subject_id, action, actor, at,
                     scope, note, retired_at)
                SELECT event_id, subject_kind, subject_id, action, actor, at,
                       scope, note, retired_at FROM review_event_old;
                DROP TABLE review_event_old;
            """)
        if event_cols:
            self.conn.execute(
                """UPDATE review_event SET retired_at=COALESCE(retired_at, datetime('now'))
                   WHERE retired_at IS NULL AND (
                     (subject_kind='candidate' AND NOT EXISTS
                        (SELECT 1 FROM type_candidate c
                          WHERE c.candidate_id=review_event.subject_id))
                     OR (subject_kind='mapping' AND NOT EXISTS
                        (SELECT 1 FROM mapping m
                          WHERE m.mapping_id=review_event.subject_id)))""")
        for kind, table, key in (("concept", "concept", "concept_id"),
                                 ("predicate", "predicate", "predicate_id"),
                                 ("rule", "rule", "rule_id"),
                                 ("axiom", "axiom", "axiom_id")):
            if not self.conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                    (table,)).fetchone():
                continue
            self.conn.execute(
                f"""UPDATE review_event SET subject_kind=?
                    WHERE subject_kind='candidate'
                      AND subject_id IN (SELECT {key} FROM {table})""",
                (kind,))
        if "kind_hint" not in candidate_cols:
            self.conn.execute(
                "ALTER TABLE type_candidate ADD COLUMN kind_hint TEXT NOT NULL DEFAULT ''")
        if "kind" not in concept_cols:
            self.conn.execute(
                "ALTER TABLE concept ADD COLUMN kind TEXT NOT NULL DEFAULT ''")
        if "kind_basis" not in concept_cols:
            self.conn.execute(
                "ALTER TABLE concept ADD COLUMN kind_basis TEXT NOT NULL DEFAULT ''")
        if "curated" not in concept_cols:
            self.conn.execute(
                "ALTER TABLE concept ADD COLUMN curated INTEGER NOT NULL DEFAULT 0")
        for table in ("predicate", "rule"):
            cols = {r[1] for r in self.conn.execute(f"PRAGMA table_info({table})")}
            for column, ddl in (("version", "INTEGER NOT NULL DEFAULT 1"),
                                ("supersedes", "TEXT")):
                if column not in cols:
                    self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
        for table, cols in (("reconcile_proposal", proposal_cols),
                            ("table_match",
                             {r[1] for r in self.conn.execute(
                                 "PRAGMA table_info(table_match)")})):
            for column, ddl in (("provisional", "INTEGER NOT NULL DEFAULT 0"),
                                ("policy_decision", "TEXT NOT NULL DEFAULT ''"),
                                ("decision_policy", "TEXT NOT NULL DEFAULT ''")):
                if column not in cols:
                    self.conn.execute(
                        f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
        if "conditions" not in proposal_cols:
            self.conn.execute(
                "ALTER TABLE reconcile_proposal ADD COLUMN conditions TEXT NOT NULL DEFAULT ''")
        match_cols = {r[1] for r in self.conn.execute("PRAGMA table_info(table_match)")}
        for name in ("conditions", "differences", "purpose"):
            if name not in match_cols:
                self.conn.execute(
                    f"ALTER TABLE table_match ADD COLUMN {name} TEXT NOT NULL DEFAULT '[]'")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS concept (
                   concept_id TEXT PRIMARY KEY,
                   label TEXT NOT NULL,
                   definition TEXT,
                   domain TEXT NOT NULL DEFAULT '',
                   status TEXT NOT NULL DEFAULT 'proposed',
                   source TEXT NOT NULL DEFAULT '',
                   version INTEGER NOT NULL DEFAULT 1,
                   supersedes TEXT,
                   created_at TEXT NOT NULL,
                   updated_at TEXT NOT NULL)""")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS predicate (
                   predicate_id TEXT PRIMARY KEY,
                   label TEXT NOT NULL,
                   subject TEXT NOT NULL,
                   object TEXT NOT NULL,
                   evidence TEXT,
                   status TEXT NOT NULL DEFAULT 'proposed',
                   source TEXT NOT NULL DEFAULT '',
                   created_at TEXT NOT NULL)""")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS instance (
                   instance_id TEXT PRIMARY KEY,
                   concept TEXT NOT NULL,
                   label TEXT NOT NULL,
                   source TEXT NOT NULL DEFAULT '',
                   row_ref TEXT NOT NULL DEFAULT '',
                   created_at TEXT NOT NULL)""")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS instance_edge (
                   edge_id TEXT PRIMARY KEY,
                   subject_id TEXT NOT NULL,
                   predicate TEXT NOT NULL,
                   object_id TEXT NOT NULL,
                   evidence TEXT NOT NULL DEFAULT '',
                   created_at TEXT NOT NULL)""")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS rule (
                   rule_id TEXT PRIMARY KEY,
                   statement TEXT NOT NULL,
                   kind TEXT NOT NULL DEFAULT 'invariant',
                   subject TEXT,
                   expression TEXT,
                   evidence TEXT,
                   status TEXT NOT NULL DEFAULT 'proposed',
                   source TEXT NOT NULL DEFAULT '',
                   created_at TEXT NOT NULL)""")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS rollup_proposal (
                   rollup_id TEXT PRIMARY KEY,
                   domain TEXT NOT NULL,
                   parent_unit TEXT NOT NULL,
                   label TEXT NOT NULL,
                   members TEXT NOT NULL DEFAULT '[]',
                   confidence REAL,
                   rationale TEXT,
                   status TEXT NOT NULL DEFAULT 'proposed',
                   method TEXT NOT NULL,
                   created_at TEXT NOT NULL)""")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS org_unit (
                   unit_id TEXT PRIMARY KEY,
                   name TEXT NOT NULL UNIQUE,
                   parent_id TEXT REFERENCES org_unit(unit_id),
                   kind TEXT NOT NULL DEFAULT 'subsidiary',
                   ownership_pct REAL,
                   valid_from TEXT, valid_to TEXT, notes TEXT,
                   created_at TEXT NOT NULL)""")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS data_lineage_column (
                   edge_id TEXT PRIMARY KEY,
                   source_id TEXT REFERENCES source(source_id),
                   source_file TEXT NOT NULL,
                   source_table TEXT NOT NULL,
                   source_column TEXT NOT NULL,
                   target_table TEXT NOT NULL,
                   target_column TEXT NOT NULL,
                   kind TEXT NOT NULL,
                   statement TEXT,
                   created_at TEXT NOT NULL)""")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS table_domain (
                   source_id TEXT NOT NULL,
                   table_name TEXT NOT NULL,
                   domain TEXT NOT NULL,
                   confidence REAL,
                   reason TEXT,
                   method TEXT NOT NULL,
                   created_at TEXT NOT NULL,
                   PRIMARY KEY (source_id, table_name, domain))""")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS data_lineage (
                   edge_id TEXT PRIMARY KEY,
                   source_id TEXT REFERENCES source(source_id),
                   source_file TEXT NOT NULL,
                   source_table TEXT NOT NULL,
                   target_table TEXT NOT NULL,
                   kind TEXT NOT NULL,
                   statement TEXT,
                   created_at TEXT NOT NULL)""")
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_lineage_target ON data_lineage(target_table)")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS system_link (
                   link_id TEXT PRIMARY KEY,
                   system_a TEXT NOT NULL,
                   system_b TEXT NOT NULL,
                   department_a TEXT NOT NULL DEFAULT '',
                   department_b TEXT NOT NULL DEFAULT '',
                   label_a TEXT NOT NULL,
                   label_b TEXT NOT NULL,
                   relation TEXT NOT NULL DEFAULT 'closeMatch',
                   confidence REAL,
                   method TEXT NOT NULL,
                   status TEXT NOT NULL DEFAULT 'proposed',
                   evidence TEXT,
                   created_at TEXT NOT NULL)""")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS analysis_job (
                   job_id TEXT PRIMARY KEY,
                   folder TEXT NOT NULL,
                   out_dir TEXT NOT NULL,
                   dist_dir TEXT NOT NULL DEFAULT '',
                   mode TEXT NOT NULL DEFAULT 'quick',
                   status TEXT NOT NULL DEFAULT 'queued',
                   stage TEXT NOT NULL DEFAULT 'queued',
                   progress INTEGER NOT NULL DEFAULT 0,
                   files INTEGER NOT NULL DEFAULT 0,
                   message TEXT,
                   error TEXT,
                   cancel_requested INTEGER NOT NULL DEFAULT 0,
                   created_at TEXT NOT NULL,
                   started_at TEXT,
                   finished_at TEXT)""")
        link_cols = {r[1] for r in self.conn.execute("PRAGMA table_info(system_link)")}
        for col in ("department_a", "department_b"):
            if col not in link_cols:
                self.conn.execute(
                    f"ALTER TABLE system_link ADD COLUMN {col} TEXT NOT NULL DEFAULT ''")
        job_cols = {r[1] for r in self.conn.execute("PRAGMA table_info(analysis_job)")}
        if "dist_dir" not in job_cols:
            self.conn.execute(
                "ALTER TABLE analysis_job ADD COLUMN dist_dir TEXT NOT NULL DEFAULT ''")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS reconcile_proposal (
                   proposal_id TEXT PRIMARY KEY,
                   term_a TEXT NOT NULL,
                   term_b TEXT NOT NULL,
                   file_a TEXT NOT NULL DEFAULT '',
                   file_b TEXT NOT NULL DEFAULT '',
                   relation TEXT NOT NULL DEFAULT 'sameConcept',
                   confidence REAL,
                   method TEXT NOT NULL DEFAULT 'llm-reconcile',
                   status TEXT NOT NULL DEFAULT 'proposed',
                   why TEXT,
                   quote_a TEXT,
                   quote_b TEXT,
                   created_at TEXT NOT NULL)""")
        self.conn.commit()

    def _has_schema(self) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='source'"
        ).fetchone()
        return row is not None

    def close(self) -> None:
        self.conn.close()

    # -- ingest ---------------------------------------------------------
    def add_source(self, kind: str, uri: str, display_name: str, sha256: str,
                   byte_size: int, captured_at: str, system: str = "default",
                   department: str = "", context: str = "") -> str:
        source_id = uid("source", sha256, uri)
        # The URI is mutable; a changed file must supersede its prior snapshot.
        self.conn.execute(
            "UPDATE source SET status='stale' WHERE uri=? AND sha256<>?",
            (uri, sha256))
        self.conn.execute(
            """INSERT OR IGNORE INTO source
               (source_id, kind, uri, display_name, sha256, byte_size, captured_at,
                system, department, context, status)
               VALUES (?,?,?,?,?,?,?,?,?,?, 'registered')""",
            (source_id, kind, uri, display_name, sha256, byte_size, captured_at,
             system, department, context),
        )
        self.conn.execute(
            "UPDATE source SET kind=?, system=?, department=?, context=? WHERE source_id=?",
            (kind, system, department, context, source_id))
        self.conn.commit()
        return source_id

    def set_source_status(self, source_id: str, status: str) -> None:
        self.conn.execute("UPDATE source SET status=? WHERE source_id=?", (status, source_id))
        self.conn.commit()

    def sources(self, include_stale: bool = False) -> list[sqlite3.Row]:
        """Registered files. A superseded snapshot is stale, not a source."""
        if include_stale:
            return self.conn.execute(
                "SELECT * FROM source ORDER BY uri").fetchall()
        return self.conn.execute(
            "SELECT * FROM source WHERE status<>'stale' ORDER BY uri").fetchall()

    def source(self, source_id: str) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM source WHERE source_id=?", (source_id,)).fetchone()

    # -- spans, candidates, evidence ------------------------------------
    def add_span(self, source_id: str, selector_kind: str, selector: str,
                 quoted: str | None) -> str:
        span_id = uid("span", source_id, selector_kind, selector)
        self.conn.execute(
            """INSERT OR IGNORE INTO artifact_span
               (span_id, source_id, selector_kind, selector, quoted_text, created_at)
               VALUES (?,?,?,?,?,?)""",
            (span_id, source_id, selector_kind, selector, quoted, now()),
        )
        return span_id

    def add_candidate(self, cand: Candidate, source_id: str) -> str:
        row = self.conn.execute(
            "SELECT system, department, context FROM source WHERE source_id=?",
            (source_id,)).fetchone()
        system = getattr(cand, "system", None) or (row["system"] if row else "default") or "default"
        department = getattr(cand, "department", None) or (row["department"] if row else "") or ""
        context = getattr(cand, "context", None) or (row["context"] if row else "") or ""
        candidate_id = uid("candidate", system, department, context, cand.kind,
                           cand.label, cand.anchor, source_id)
        self.conn.execute(
            """INSERT OR IGNORE INTO type_candidate
               (candidate_id, kind, label, normalized_label, system, department,
                context, definition, role_code, standing, extractor, confidence,
                created_at, updated_at, kind_hint)
               VALUES (?,?,?,?,?,?,?,?,?, 'candidate', ?, ?, ?, ?, ?)""",
            (candidate_id, cand.kind, cand.label, cand.label.strip().lower(), system,
             department, context, cand.definition, cand.role_code, cand.extractor,
             cand.confidence, now(), now(), cand.kind_hint or ""),
        )
        span_id = self.add_span(source_id, cand.selector_kind,
                                cand.selector or cand.anchor, cand.quoted)
        self.conn.execute(
            """INSERT OR IGNORE INTO candidate_evidence
               (candidate_id, span_id, evidence_kind, note)
               VALUES (?,?,?,?)""",
            (candidate_id, span_id, cand.evidence_kind, cand.definition),
        )
        if cand.kind == "property" and cand.data_type:
            self.conn.execute(
                "INSERT OR REPLACE INTO column_type (candidate_id, data_type) "
                "VALUES (?,?)", (candidate_id, cand.data_type))
        self.conn.commit()
        return candidate_id

    def add_evidence(self, candidate_id: str, source_id: str,
                     selector_kind: str, selector: str,
                     quoted: str | None, evidence_kind: str = "structural") -> None:
        span_id = self.add_span(source_id, selector_kind, selector, quoted)
        self.conn.execute(
            """INSERT OR IGNORE INTO candidate_evidence
               (candidate_id, span_id, evidence_kind, note)
               VALUES (?,?,?,?)""",
            (candidate_id, span_id, evidence_kind, None))
        self.conn.commit()

    def add_purpose(self, table_name: str, column_name: str, purpose: str,
                    model: str, prompt_version: str) -> None:
        self.conn.execute(
            """INSERT OR REPLACE INTO column_purpose
               (table_name, column_name, purpose, model, prompt_version, created_at)
               VALUES (?,?,?,?,?,?)""",
            (table_name, column_name, purpose, model, prompt_version, now()))
        self.conn.commit()

    def purposes(self):
        return self.conn.execute(
            "SELECT * FROM column_purpose ORDER BY table_name, column_name"
        ).fetchall()

    def add_table(self, source_id: str, table) -> None:
        row = self.conn.execute(
            "SELECT system, department FROM source WHERE source_id=?", (source_id,)).fetchone()
        system = (row["system"] if row else "default") or "default"
        department = (row["department"] if row else "") or ""
        self.conn.execute(
            """INSERT OR REPLACE INTO source_table
               (source_id, table_name, system, department, role, line, column_count, pk_json, comment)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (source_id, table.name, system, department, table.role or "entity", table.line,
             len(table.columns), json.dumps(table.pk), table.comment),
        )
        self.conn.commit()

    def add_gap(self, gap: Gap, source_id: str | None = None) -> str:
        gap_id = uid("gap", gap.kind, gap.subject, gap.reason)
        span_id = None
        if source_id and gap.selector:
            kind = "line_range" if str(gap.selector).isdigit() else "table_column"
            span_id = self.add_span(source_id, kind, gap.selector, None)
        self.conn.execute(
            """INSERT OR IGNORE INTO gap_item
               (gap_id, kind, subject, reason, evidence_span, created_at)
               VALUES (?,?,?,?,?,?)""",
            (gap_id, gap.kind, gap.subject, gap.reason, span_id, now()),
        )
        self.conn.commit()
        return gap_id

    def add_definition(self, rec: Definition, source_id: str,
                       quoted: str | None = None) -> str:
        cand = Candidate(
            kind="definition",
            label=f"{rec.term} definition [{rec.holder}]",
            anchor=f"{rec.term}:{rec.holder}",
            line=rec.line,
            selector_kind=rec.selector_kind,
            selector=rec.selector or str(rec.line),
            quoted=quoted,
            definition=rec.definition,
            evidence_kind="definitional",
            extractor=rec.extractor,
        )
        candidate_id = self.add_candidate(cand, source_id)
        span_id = self.add_span(source_id, cand.selector_kind, cand.selector, quoted)
        claim_id = uid("claim", rec.term.lower().strip(), rec.definition,
                       rec.holder, source_id)
        self.conn.execute(
            """INSERT OR IGNORE INTO definition_claim
               (claim_id, candidate_id, term, definition, holder, asserted_at,
                span_id, standing, scope, assertion_mode, polarity, conditions,
                exceptions)
               VALUES (?,?,?,?,?,?,?, 'asserted', 'global', ?,?,?,?)""",
            (claim_id, candidate_id, rec.term, rec.definition, rec.holder,
             rec.asserted_at, span_id, rec.assertion_mode, rec.polarity,
             rec.conditions, rec.exceptions),
        )
        self.conn.commit()
        return claim_id

    def add_steward(self, person: str, role: str | None, source_id: str,
                    line: int, quoted: str | None = None) -> None:
        person = person.strip()
        if not person or person == "unattributed":
            return
        steward_id = uid("steward", person)
        span_id = self.add_span(source_id, "line_range", str(line), quoted)
        self.conn.execute(
            """INSERT INTO steward_candidate
               (steward_id, person, evidence_span, answered_terms, status)
               VALUES (?,?,?,1,'candidate')
               ON CONFLICT(steward_id) DO UPDATE
                 SET answered_terms = answered_terms + 1""",
            (steward_id, person, span_id),
        )
        self.conn.commit()

    def add_disagreement(self, term: str, claim_a: str, claim_b: str,
                         severity: str = "material") -> str:
        disagreement_id = uid("disagreement", term.lower().strip(), claim_a, claim_b)
        self.conn.execute(
            """INSERT OR IGNORE INTO disagreement
               (disagreement_id, term, claim_a, claim_b, severity, status, created_at)
               VALUES (?,?,?,?,?, 'open', ?)""",
            (disagreement_id, term, claim_a, claim_b, severity, now()),
        )
        self.conn.commit()
        return disagreement_id

    def mark_claims_disputed(self, claim_ids: list[str]) -> None:
        for claim_id in claim_ids:
            self.conn.execute(
                "UPDATE definition_claim SET standing='disputed' WHERE claim_id=?",
                (claim_id,),
            )
        self.conn.commit()

    def definition_claims(self):
        return self.conn.execute(
            "SELECT * FROM definition_claim ORDER BY term, holder"
        ).fetchall()

    def disagreements(self):
        return self.conn.execute(
            """SELECT d.*, a.holder AS holder_a, a.asserted_at AS at_a,
                      b.holder AS holder_b, b.asserted_at AS at_b
               FROM disagreement d
               JOIN definition_claim a ON a.claim_id=d.claim_a
               JOIN definition_claim b ON b.claim_id=d.claim_b
               ORDER BY d.term"""
        ).fetchall()

    def stewards(self):
        return self.conn.execute(
            "SELECT * FROM steward_candidate ORDER BY answered_terms DESC, person"
        ).fetchall()

    def claim(self, claim_id: str):
        return self.conn.execute(
            "SELECT * FROM definition_claim WHERE claim_id=?", (claim_id,)).fetchone()

    def disagreement(self, disagreement_id: str):
        row = self.conn.execute(
            "SELECT * FROM disagreement WHERE disagreement_id=?",
            (disagreement_id,)).fetchone()
        if row or len(disagreement_id) < 8:
            return row
        rows = self.conn.execute(
            "SELECT * FROM disagreement WHERE disagreement_id LIKE ?",
            (disagreement_id + "%",)).fetchall()
        return rows[0] if len(rows) == 1 else None

    def update_claim(self, claim_id: str, **fields) -> None:
        allowed = {"standing", "valid_from", "valid_until", "supersedes",
                   "scope", "domain_id", "term"}
        cols = [k for k in fields if k in allowed]
        if not cols:
            return
        sql = "UPDATE definition_claim SET " + ", ".join(f"{c}=?" for c in cols) \
            + " WHERE claim_id=?"
        self.conn.execute(sql, [fields[c] for c in cols] + [claim_id])
        self.conn.commit()

    def update_disagreement(self, disagreement_id: str, **fields) -> None:
        allowed = {"status", "adjudication", "ruling"}
        cols = [k for k in fields if k in allowed]
        if not cols:
            return
        sql = "UPDATE disagreement SET " + ", ".join(f"{c}=?" for c in cols) \
            + " WHERE disagreement_id=?"
        self.conn.execute(sql, [fields[c] for c in cols] + [disagreement_id])
        self.conn.commit()

    def add_review_event(self, subject_kind: str, subject_id: str, action: str,
                         actor: str, scope: str | None = None,
                         note: str | None = None, before: dict | None = None,
                         after: dict | None = None) -> str:
        event_id = str(uuid.uuid4())
        self.conn.execute(
            """INSERT INTO review_event
               (event_id, subject_kind, subject_id, action, actor, at, scope,
                note, before_json, after_json)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (event_id, subject_kind, subject_id, action, actor, now(), scope,
             note, json.dumps(before or {}), json.dumps(after or {})),
        )
        self.conn.commit()
        return event_id

    def add_domain(self, name: str, owner: str, basis: str = "") -> str:
        domain_id = uid("domain", name.lower().strip())
        self.conn.execute(
            """INSERT OR IGNORE INTO domain
               (domain_id, name, status, basis, owner, created_at, declared_at)
               VALUES (?,?, 'declared', ?, ?, ?, ?)""",
            (domain_id, name, basis, owner, now(), now()),
        )
        self.conn.commit()
        return domain_id

    def rename_candidate(self, candidate_id: str, label: str) -> None:
        self.conn.execute(
            "UPDATE type_candidate SET label=?, normalized_label=? WHERE candidate_id=?",
            (label, label.strip().lower(), candidate_id),
        )
        self.conn.commit()

    def update_candidate_meta(self, candidate_id: str, role_code: str | None = None,
                              definition: str | None = None,
                              extractor: str | None = None) -> None:
        fields = {}
        if role_code is not None:
            fields["role_code"] = role_code
        if definition is not None:
            fields["definition"] = definition
        if extractor is not None:
            fields["extractor"] = extractor
        if not fields:
            return
        sql = "UPDATE type_candidate SET " + ", ".join(f"{k}=?" for k in fields) \
            + " WHERE candidate_id=?"
        self.conn.execute(sql, list(fields.values()) + [candidate_id])
        self.conn.commit()

    def clear_derived(self) -> None:
        """Drop parsed structure and candidates; sources stay registered."""
        self.conn.executescript(
            """DELETE FROM mapping;
               DELETE FROM column_type;
               DELETE FROM data_profile;
               DELETE FROM system_link;
               DELETE FROM domain_membership
                 WHERE member_kind='candidate'
                    OR domain_id IN (SELECT domain_id FROM domain
                                     WHERE status='inferred');
               DELETE FROM disagreement;
               DELETE FROM definition_claim;
               DELETE FROM steward_candidate;
               DELETE FROM candidate_evidence;
               DELETE FROM type_candidate;
               DELETE FROM gap_item;
               DELETE FROM artifact_span;
               DELETE FROM table_match;
               DELETE FROM table_domain;
               DELETE FROM rollup_proposal;
               DELETE FROM data_lineage_column;
               DELETE FROM data_lineage;
               DELETE FROM source_table;"""
        )
        self.conn.execute(
            """UPDATE review_event SET retired_at=datetime('now')
               WHERE retired_at IS NULL AND (
                 (subject_kind='candidate' AND NOT EXISTS
                    (SELECT 1 FROM type_candidate c
                      WHERE c.candidate_id=review_event.subject_id))
                 OR (subject_kind='mapping' AND NOT EXISTS
                    (SELECT 1 FROM mapping m
                      WHERE m.mapping_id=review_event.subject_id)))""")
        self.conn.commit()

    # -- queries --------------------------------------------------------
    def tables(self):
        return self.conn.execute(
            """SELECT st.*, s.display_name, s.uri
               FROM source_table st JOIN source s USING (source_id)
               ORDER BY s.uri, st.table_name"""
        ).fetchall()

    def candidates(self):
        return self.conn.execute(
            """SELECT c.*, COUNT(e.span_id) AS evidence_count
               FROM type_candidate c
               LEFT JOIN candidate_evidence e USING (candidate_id)
               GROUP BY c.candidate_id
               ORDER BY c.kind, c.label"""
        ).fetchall()

    def candidates_filtered(self, kind: str = "", standing: str = "",
                            q: str = "", limit: int = 500):
        sql = """SELECT c.*, COUNT(e.span_id) AS evidence_count
                 FROM type_candidate c
                 LEFT JOIN candidate_evidence e USING (candidate_id)
                 WHERE 1=1"""
        params: list = []
        if kind:
            sql += " AND c.kind=?"
            params.append(kind)
        if standing:
            sql += " AND c.standing=?"
            params.append(standing)
        if q:
            sql += " AND c.label LIKE ?"
            params.append(f"%{q}%")
        sql += " GROUP BY c.candidate_id ORDER BY c.kind, c.label LIMIT ?"
        params.append(limit)
        return self.conn.execute(sql, params).fetchall()

    def review_events(self, limit: int = 20):
        return self.conn.execute(
            """SELECT * FROM review_event ORDER BY at DESC, rowid DESC LIMIT ?""",
            (limit,)).fetchall()

    def gaps(self):
        return self.conn.execute("SELECT * FROM gap_item ORDER BY kind, subject").fetchall()

    def add_profile(self, source_id: str, table_name: str, column_name: str,
                    row_count: int, null_count: int, distinct_count: int,
                    min_value=None, max_value=None, sample_values=None,
                    candidate_key: bool = False, value_set=None) -> None:
        self.conn.execute(
            """INSERT OR REPLACE INTO data_profile
               (source_id, table_name, column_name, row_count, null_count,
                distinct_count, min_value, max_value, sample_values,
                candidate_key, value_set, profiled_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (source_id, table_name, column_name, row_count, null_count,
             distinct_count, min_value, max_value, sample_values,
             1 if candidate_key else 0, value_set, now()))
        self.conn.commit()

    def profiles(self):
        return self.conn.execute(
            "SELECT * FROM data_profile ORDER BY table_name, column_name"
        ).fetchall()

    def data_type_for(self, candidate_id: str) -> str | None:
        row = self.conn.execute(
            "SELECT data_type FROM column_type WHERE candidate_id=?",
            (candidate_id,)).fetchone()
        return row[0] if row else None

    def provenance_for(self, candidate_id: str) -> dict | None:
        """First cited span for a candidate: source, locator, exact quote."""
        row = self.conn.execute(
            """SELECT src.display_name AS source, src.uri AS uri, src.kind AS kind,
                      s.selector_kind, s.selector, s.quoted_text AS quote
               FROM candidate_evidence e
               JOIN artifact_span s USING (span_id)
               JOIN source src ON src.source_id = s.source_id
               WHERE e.candidate_id = ?
               ORDER BY src.uri, s.selector LIMIT 1""",
            (candidate_id,),
        ).fetchone()
        return dict(row) if row else None

    def counts(self) -> dict:
        one = lambda sql: self.conn.execute(sql).fetchone()[0]
        return {
            "sources": one("SELECT COUNT(*) FROM source WHERE status<>'stale'"),
            "tables": one("SELECT COUNT(*) FROM source_table"),
            "candidates": one("SELECT COUNT(*) FROM type_candidate"),
            "spans": one("SELECT COUNT(*) FROM artifact_span"),
            "gaps": one("SELECT COUNT(*) FROM gap_item"),
            "definitions": one("SELECT COUNT(*) FROM definition_claim"),
            "disagreements": one("SELECT COUNT(*) FROM disagreement"),
            "stewards": one("SELECT COUNT(*) FROM steward_candidate"),
        }


    def add_lineage(self, source_id: str, source_file: str, edge: dict) -> str:
        """One explicit data-movement edge from SQL. Not a semantic claim."""
        edge_id = uid("lineage", source_file, edge["source"], edge["target"], edge["kind"])
        self.conn.execute(
            """INSERT OR IGNORE INTO data_lineage
               (edge_id, source_id, source_file, source_table, target_table, kind,
                statement, created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (edge_id, source_id, source_file, edge["source"], edge["target"],
             edge["kind"], edge.get("sql", ""), now()))
        self.conn.commit()
        return edge_id


    def set_table_domains(self, source_id: str, table_name: str,
                          domains: list[dict], method: str) -> None:
        self.conn.execute(
            "DELETE FROM table_domain WHERE source_id=? AND table_name=?",
            (source_id, table_name))
        for item in domains:
            name = str(item.get("name") or "").strip()
            if not name:
                continue
            self.conn.execute(
                """INSERT OR REPLACE INTO table_domain
                   (source_id, table_name, domain, confidence, reason, method,
                    created_at)
                   VALUES (?,?,?,?,?,?,?)""",
                (source_id, table_name, name,
                 float(item.get("confidence") or 0.0),
                 str(item.get("reason") or "")[:300], method, now()))
        self.conn.commit()

    def table_domains(self):
        return self.conn.execute(
            "SELECT * FROM table_domain ORDER BY table_name, domain").fetchall()


    def add_table_match(self, row: dict) -> str:
        key_a, key_b = sorted((row["a_key"], row["b_key"]))
        purpose = str(row.get("purpose") or "").strip()
        match_id = uid("table-match", key_a, key_b, purpose)
        existing = self.conn.execute(
            "SELECT status FROM table_match WHERE match_id=?", (match_id,)).fetchone()
        if existing and existing["status"] != "proposed":
            return match_id
        self.conn.execute(
            """INSERT OR REPLACE INTO table_match
               (match_id, a_key, b_key, a_table, b_table, a_unit, b_unit,
                department, score, coverage, relationship, confidence, rationale,
                conditions, differences, purpose, status, method, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'proposed',?,?)""",
            (match_id, key_a, key_b, row["a_table"], row["b_table"],
             row.get("a_unit", ""), row.get("b_unit", ""),
             row.get("department", ""), row.get("score"), row.get("coverage"),
             row.get("relationship"), row.get("confidence"), row.get("rationale"),
             row.get("conditions", "[]"), row.get("differences", "[]"),
             purpose, row.get("method", ""), now()))
        self.conn.commit()
        return match_id

    def table_matches(self):
        return self.conn.execute(
            "SELECT * FROM table_match ORDER BY department, a_table").fetchall()


    def add_column_lineage(self, source_id: str, source_file: str,
                           edge: dict) -> str:
        edge_id = uid("column-lineage", source_file, edge["source_table"],
                      edge["source_column"], edge["target_table"],
                      edge["target_column"])
        self.conn.execute(
            """INSERT OR IGNORE INTO data_lineage_column
               (edge_id, source_id, source_file, source_table, source_column,
                target_table, target_column, kind, statement, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (edge_id, source_id, source_file, edge["source_table"],
             edge["source_column"], edge["target_table"], edge["target_column"],
             edge["kind"], edge.get("sql", ""), now()))
        self.conn.commit()
        return edge_id

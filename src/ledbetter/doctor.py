"""Self-audit: invariants the register must satisfy, checked on demand.

These are the checks that caught real defects (dangling edges, mislabelled review
events, unresolved endpoints, a leaked credential). Running them is cheap; not
running them is how a register drifts.
"""
from __future__ import annotations

from pathlib import Path

from .store import Store


def run(store: Store) -> list[dict]:
    checks: list[dict] = []

    def add(level: str, code: str, message: str) -> None:
        checks.append({"level": level, "code": code, "message": message})

    def count(sql: str) -> int:
        return store.conn.execute(sql).fetchone()[0]

    def has(table: str) -> bool:
        return bool(store.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (table,)).fetchone())

    # edges must point at instances that exist
    dangling = count("""SELECT COUNT(*) FROM instance_edge e
        WHERE NOT EXISTS (SELECT 1 FROM instance i WHERE i.instance_id=e.subject_id)
           OR NOT EXISTS (SELECT 1 FROM instance i WHERE i.instance_id=e.object_id)""")
    if dangling:
        add("error", "dangling_edges", f"{dangling} instance edge(s) point at missing instances")

    # review events must name the entity they decided, and it must exist
    for kind, table, key in (("concept", "concept", "concept_id"),
                             ("predicate", "predicate", "predicate_id"),
                             ("rule", "rule", "rule_id"),
                             ("axiom", "axiom", "axiom_id"),
                             ("candidate", "type_candidate", "candidate_id"),
                             ("mapping", "mapping", "mapping_id")):
        if not has(table):
            continue
        orphans = count(
            f"""SELECT COUNT(*) FROM review_event r WHERE r.subject_kind='{kind}'
                AND r.retired_at IS NULL
                AND NOT EXISTS (SELECT 1 FROM {table} t WHERE t.{key}=r.subject_id)""")
        if orphans:
            add("error", f"orphan_events_{kind}",
                f"{orphans} review event(s) reference a missing {kind}")

    # predicates must connect register terms
    unresolved = count("""SELECT COUNT(*) FROM predicate p
        WHERE NOT EXISTS (SELECT 1 FROM concept c WHERE lower(c.label)=lower(p.subject))
           OR NOT EXISTS (SELECT 1 FROM concept c WHERE lower(c.label)=lower(p.object))""")
    if unresolved:
        add("warn", "unresolved_endpoints",
            f"{unresolved} predicate(s) name an endpoint that is not a concept")

    # two concepts that differ only by case are one concept, not two
    duplicates = store.conn.execute(
        """SELECT lower(label) low, COUNT(*) n FROM concept
           WHERE status <> 'deprecated' GROUP BY low HAVING n > 1""").fetchall()
    if duplicates:
        add("warn", "case_duplicate_concepts",
            f"{len(duplicates)} label(s) appear more than once ignoring case; "
            "SKOS can hold only one preferred label")

    # every individual must be typed by a concept the register knows
    if has("instance"):
        untyped = count("""SELECT COUNT(*) FROM instance i WHERE NOT EXISTS
            (SELECT 1 FROM concept c WHERE lower(c.label)=lower(i.concept))""")
        if untyped:
            add("warn", "individuals_untyped",
                f"{untyped} individual(s) name a type that is not a concept")

    # every candidate must carry evidence, and every span must exist
    no_evidence = count("""SELECT COUNT(*) FROM type_candidate c WHERE NOT EXISTS
        (SELECT 1 FROM candidate_evidence e WHERE e.candidate_id=c.candidate_id)""")
    if no_evidence:
        add("error", "candidates_without_evidence",
            f"{no_evidence} candidate(s) have no evidence row")
    lost_spans = count("""SELECT COUNT(*) FROM candidate_evidence e WHERE NOT EXISTS
        (SELECT 1 FROM artifact_span a WHERE a.span_id=e.span_id)""")
    if lost_spans:
        add("error", "evidence_without_span",
            f"{lost_spans} evidence row(s) reference a missing span")

    # controlled vocabularies
    bad_kind = count("SELECT COUNT(*) FROM concept WHERE kind NOT IN "
                     "('','entity','event','role','value')")
    if bad_kind:
        add("error", "invalid_concept_kind", f"{bad_kind} concept(s) have an unknown kind")

    # a credential must never be persisted, in the database or the settings file
    leaked = 0
    for table in ("app_user",):
        if store.conn.execute("SELECT 1 FROM sqlite_master WHERE name=?", (table,)).fetchone():
            for row in store.conn.execute(f"SELECT * FROM {table}"):
                if any("sk-or-v1-" in str(value) for value in tuple(row)):
                    leaked += 1
    db_path = getattr(store, "path", None)
    if db_path is not None:
        from .settings import path_for
        settings_path = path_for(db_path)
        try:
            if "sk-or-v1-" in settings_path.read_text(encoding="utf-8"):
                leaked += 1
        except OSError:
            pass
    if leaked:
        add("error", "credential_in_store",
            "a model API key is persisted; it belongs in the environment only")

    # the packaged schema must match the source of truth
    root = Path(__file__).resolve().parents[2] / "schema.sql"
    packaged = Path(__file__).with_name("schema.sql")
    if root.exists() and packaged.exists() and root.read_bytes() != packaged.read_bytes():
        add("error", "schema_drift", "schema.sql and the packaged copy differ")

    retired = store.conn.execute(
        "SELECT COUNT(*) FROM review_event WHERE retired_at IS NOT NULL").fetchone()[0]
    if retired:
        add("info", "retired_events",
            f"{retired} review event(s) describe entities cleared by re-analysis "
            "(kept as history, marked retired)")

    if not checks:
        add("ok", "clean", "no invariant violations found")
    return checks


def fix(store: Store) -> list[str]:
    """Repair what can be repaired without guessing.

    Today: predicate endpoints that differ only by case, spacing, or plurality
    from a concept are rewritten to the concept's label. Anything genuinely
    unknown is left alone, because inventing an endpoint is worse than reporting it.
    """
    from .ontology import _resolve_concept

    changed: list[str] = []
    for row in store.conn.execute(
            """SELECT predicate_id, label, subject, object FROM predicate p
               WHERE NOT EXISTS (SELECT 1 FROM concept c
                                 WHERE lower(c.label)=lower(p.subject))
                  OR NOT EXISTS (SELECT 1 FROM concept c
                                 WHERE lower(c.label)=lower(p.object))""").fetchall():
        subject = _resolve_concept(store, row["subject"])
        obj = _resolve_concept(store, row["object"])
        if (subject, obj) == (row["subject"], row["object"]):
            continue
        store.conn.execute(
            "UPDATE predicate SET subject=?, object=? WHERE predicate_id=?",
            (subject, obj, row["predicate_id"]))
        changed.append(f"{row['label']}: {row['subject']} -> {row['object']} "
                       f"became {subject} -> {obj}")
    store.conn.commit()
    return changed

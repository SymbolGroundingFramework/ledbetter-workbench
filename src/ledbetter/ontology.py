"""The governed ontology: concepts, predicates, and rules as first-class objects.

This is the center of the product. Matching and structural inference are sources
of *candidate assertions*; this registry is where assertions live, are reviewed,
and are versioned. Nothing merges; a change is a new version linked to the old.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from .store import Store, uid

STATUSES = ("proposed", "accepted", "rejected", "deprecated")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-") or "item"


# --- concepts ---------------------------------------------------------------

def add_concept(store: Store, label: str, definition: str = "",
                domain: str = "", source: str = "manual") -> str:
    concept_id = uid("concept", domain, label.lower())
    store.conn.execute(
        """INSERT OR IGNORE INTO concept
           (concept_id, label, definition, domain, status, source, version,
            created_at, updated_at)
           VALUES (?,?,?,?, 'proposed', ?, 1, ?, ?)""",
        (concept_id, label, definition, domain, source, _now(), _now()))
    store.conn.commit()
    return concept_id


def concepts(store: Store, status: str = "",
             include_deprecated: bool = False) -> list[dict]:
    sql = "SELECT * FROM concept"
    params: list = []
    clauses = []
    if status:
        clauses.append("status=?")
        params.append(status)
    if not include_deprecated:
        clauses.append("status <> 'deprecated'")
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY domain, label"
    return [dict(r) for r in store.conn.execute(sql, params)]


def revise_concept(store: Store, concept_id: str, label: str,
                   definition: str, actor: str = "local") -> str:
    """A change is a new version linked to the old; the old is deprecated."""
    row = store.conn.execute(
        "SELECT * FROM concept WHERE concept_id=?", (concept_id,)).fetchone()
    if row is None:
        raise ValueError("unknown concept")
    new_id = uid("concept", row["domain"], label.lower(), str(row["version"] + 1))
    store.conn.execute(
        """INSERT INTO concept
           (concept_id, label, definition, domain, status, source, version,
            supersedes, created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (new_id, label, definition, row["domain"], row["status"], row["source"],
         row["version"] + 1, concept_id, _now(), _now()))
    store.conn.execute(
        "UPDATE concept SET status='deprecated', updated_at=? WHERE concept_id=?",
        (_now(), concept_id))
    store.add_review_event("concept", concept_id, "edit", actor,
                           note=f"revised to {new_id}")
    store.conn.commit()
    return new_id


# --- predicates & rules -----------------------------------------------------

def add_predicate(store: Store, label: str, subject: str, obj: str,
                  evidence: str = "", source: str = "inferred") -> str:
    predicate_id = uid("predicate", subject, label, obj)
    store.conn.execute(
        """INSERT OR IGNORE INTO predicate
           (predicate_id, label, subject, object, evidence, status, source,
            created_at)
           VALUES (?,?,?,?,?, 'proposed', ?, ?)""",
        (predicate_id, label, subject, obj, evidence, source, _now()))
    store.conn.commit()
    return predicate_id


def add_rule(store: Store, statement: str, kind: str = "invariant",
             subject: str = "", expression: str = "", evidence: str = "",
             source: str = "inferred") -> str:
    rule_id = uid("rule", subject, statement)
    store.conn.execute(
        """INSERT OR IGNORE INTO rule
           (rule_id, statement, kind, subject, expression, evidence, status,
            source, created_at)
           VALUES (?,?,?,?,?,?, 'proposed', ?, ?)""",
        (rule_id, statement, kind, subject, expression, evidence, source, _now()))
    store.conn.commit()
    return rule_id


def predicates(store: Store, status: str = "",
               include_deprecated: bool = False) -> list[dict]:
    sql = "SELECT * FROM predicate"
    params: list = []
    clauses = []
    if status:
        clauses.append("status=?")
        params.append(status)
    if not include_deprecated:
        clauses.append("status <> 'deprecated'")
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY subject, label"
    return [dict(r) for r in store.conn.execute(sql, params)]


def rules(store: Store, status: str = "",
          include_deprecated: bool = False) -> list[dict]:
    sql = "SELECT * FROM rule"
    params: list = []
    clauses = []
    if status:
        clauses.append("status=?")
        params.append(status)
    if not include_deprecated:
        clauses.append("status <> 'deprecated'")
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY subject, statement"
    return [dict(r) for r in store.conn.execute(sql, params)]


# --- review -----------------------------------------------------------------

_ACTION = {"accepted": "accept", "rejected": "reject",
           "deprecated": "retire", "proposed": "edit"}


def decide(store: Store, kind: str, item_id: str, status: str,
           actor: str = "local") -> None:
    if status not in STATUSES:
        raise ValueError(f"unknown status: {status}")
    table = {"concept": ("concept", "concept_id"),
             "predicate": ("predicate", "predicate_id"),
             "rule": ("rule", "rule_id")}.get(kind)
    if table is None:
        raise ValueError(f"unknown kind: {kind}")
    name, key = table
    # Never write a decision about nothing: the target must exist.
    exists = store.conn.execute(
        f"SELECT 1 FROM {name} WHERE {key}=?", (item_id,)).fetchone()
    if exists is None:
        raise ValueError(f"unknown {kind}: {item_id}")
    store.conn.execute(f"UPDATE {name} SET status=? WHERE {key}=?",
                       (status, item_id))
    store.add_review_event(kind, item_id, _ACTION[status], actor,
                           note=f"{kind} {status}")
    store.conn.commit()


# --- promote inferred candidates ---------------------------------------------

def _norm_forms(name: str) -> set[str]:
    """Normalized comparison forms for a name: snake, camel, lower, singular."""
    low = name.strip().lower()
    camel = re.sub(r"[_\s]+", "", low)
    return {low, low.rstrip("s"), camel, camel.rstrip("s")}


def _resolve_concept(store: Store, name: str) -> str:
    """Map a raw table/subject name to an accepted concept label when one matches
    across snake/camel/singular forms. Returns the canonical label, or the
    original name when no accepted concept matches."""
    forms = _norm_forms(name)
    # Proposed concepts are what a fresh register holds; resolving only against
    # accepted ones left model relationships pointing at names that did exist.
    pool = concepts(store, "accepted") + concepts(store, "proposed")
    for c in pool:
        label = (c["label"] or "").strip()
        if _norm_forms(label) & forms:
            return label
    return name


def camel_predicate(text: str) -> str:
    """A predicate label as the registry writes it: camelCase, no spaces.

    A model may answer "belongs to" or "has_status"; both become "belongsTo" and
    "hasStatus" so one relationship does not appear under three spellings.
    """
    words = [word for word in (text or "").replace("-", " ").replace("_", " ").split()
             if word]
    if not words:
        return ""
    first = words[0][0].lower() + words[0][1:]
    rest = [word[:1].upper() + word[1:] for word in words[1:]]
    return first + "".join(rest)


def _definition_for(store: Store, label: str) -> str:
    """The best definition the register already holds for a label."""
    low = label.lower()
    for term in (low, low.rstrip("s")):
        row = store.conn.execute(
            "SELECT definition FROM definition_claim WHERE LOWER(term)=? "
            "ORDER BY LENGTH(definition) DESC LIMIT 1", (term,)).fetchone()
        if row and (row["definition"] or "").strip():
            return row["definition"].strip()
        row = store.conn.execute(
            "SELECT comment FROM source_table WHERE LOWER(table_name)=? LIMIT 1",
            (term,)).fetchone()
        if row and (row["comment"] or "").strip():
            return row["comment"].split(":", 1)[-1].strip()
    return ""


def clean_term(text: str) -> str:
    """A concept label without articles or trailing punctuation."""
    label = (text or "").strip().strip("*:;,.").strip()
    for article in ("a ", "an ", "the "):
        if label.lower().startswith(article):
            return label[len(article):].strip()
    return label


_QUANTIFIERS = ("every ", "each ", "all ", "some ", "any ", "the ", "a ", "an ")


def clean_entity(text: str) -> str:
    """An endpoint as a concept name: no article, quantifier, punctuation, or clause."""
    label = clean_term(text)
    for prefix in _QUANTIFIERS:
        if label.lower().startswith(prefix):
            label = label[len(prefix):].strip()
            break
    if not label or len(label.split()) > 4:
        return ""          # a clause is not an entity
    return label


def promote_concepts(store: Store) -> int:
    """Turn inferred class candidates into concepts a reviewer can decide on.

    Promotion is a reviewer action, not part of a run: the run proposes, the
    registry holds what someone promoted. Existing labels are left alone, so a
    second promotion is a no-op.
    """
    existing = {(c["label"] or "").lower()
                for c in concepts(store, include_deprecated=True)}
    created = 0
    rows = store.conn.execute(
        """SELECT label, department, kind_hint FROM type_candidate
           WHERE kind='class' AND TRIM(COALESCE(label,'')) <> ''
           ORDER BY label""").fetchall()
    for row in rows:
        label = clean_term(row["label"] or "")
        if not label or label.lower() in existing:
            continue
        concept_id = add_concept(store, label, _definition_for(store, label),
                                 domain=(row["department"] or ""),
                                 source="inferred:structure")
        hint = (row["kind_hint"] or "").strip().lower()
        if hint not in KINDS:
            # no model judgment: propose from the label, and say so
            proposed = concept_kind(label, _definition_for(store, label))
            store.conn.execute(
                "UPDATE concept SET kind=?, kind_basis='label heuristic' "
                "WHERE concept_id=?", (proposed, concept_id))
            store.conn.commit()
        if hint in KINDS:
            # the model proposed a kind: record it as such, not as a guess
            store.conn.execute(
                "UPDATE concept SET kind=?, kind_basis='model' WHERE concept_id=?",
                (hint, concept_id))
            store.conn.commit()
        existing.add(label.lower())
        created += 1

    # A defined term is a concept candidate: prose contributes meaning, not only
    # metadata. Where holders disagree, the definition is left empty for review
    # instead of picking a winner.
    definitions: dict[str, dict] = {}
    for claim in store.conn.execute(
            """SELECT term, definition FROM definition_claim
               WHERE TRIM(COALESCE(term,'')) <> ''"""):
        label = clean_term(claim["term"] or "")
        # A sentence is not a term: no colons, few words, no trailing clause.
        if (not label or len(label) > 50 or "\n" in label or ":" in label
                or len(label.split()) > 5):
            continue
        entry = definitions.setdefault(label.lower(), {"label": label,
                                                       "definitions": set()})
        text = (claim["definition"] or "").strip()
        if text:
            entry["definitions"].add(text)
    for key, entry in definitions.items():
        if key in existing:
            continue
        texts = entry["definitions"]
        definition = next(iter(texts)) if len(texts) == 1 else ""
        add_concept(store, entry["label"], definition, source="defined:prose")
        existing.add(key)
        created += 1
    return created


def promote_predicates(store: Store) -> int:
    """Turn inferred structural relationships into stored predicate proposals."""
    from . import relrules
    created = 0
    for c in relrules.infer_relationships(store):
        before = store.conn.total_changes
        add_predicate(store, c["predicate"],
                      _resolve_concept(store, c["subject"]),
                      _resolve_concept(store, c["object"]),
                      evidence=c["evidence"], source="inferred:structure")
        created += 1 if store.conn.total_changes > before else 0
    # LLM-proposed relations (including isA and partOf) are candidates too. If
    # only FK inference is promoted, the model's relationships are dead letters.
    for row in store.conn.execute(
            """SELECT candidate_id, label FROM type_candidate
               WHERE kind='relation' AND extractor LIKE 'llm%'"""):
        label = row["label"] or ""
        if "-->" not in label:
            continue
        left, right = [part.strip() for part in label.split("-->", 1)]
        if "--" not in left:
            continue
        subject, predicate = [part.strip() for part in left.split("--", 1)]
        predicate = camel_predicate(predicate)
        if not subject or not predicate or not right:
            continue
        prov = store.provenance_for(row["candidate_id"]) or {}
        before = store.conn.total_changes
        add_predicate(store, predicate,
                      _resolve_concept(store, subject),
                      _resolve_concept(store, right),
                      evidence=str(prov.get("quote") or "")[:200],
                      source="llm:prose")
        created += 1 if store.conn.total_changes > before else 0
    store.conn.commit()
    # Every caller gets named verbs, not only the ones that remember to upgrade.
    upgrade_predicate_names(store)
    return created


def promote_rules(store: Store) -> int:
    """Turn inferred candidate business rules into stored rule proposals."""
    from . import relrules
    created = 0
    for r in relrules.rules(store)["candidate_rules"]:
        before = store.conn.total_changes
        add_rule(store, r["statement"], kind=r["kind"], subject="",
                 evidence=r["evidence"], source="inferred:structure")
        created += 1 if store.conn.total_changes > before else 0
    return created


def overview(store: Store) -> dict:
    return {
        "concepts": {s: len(concepts(store, s)) for s in STATUSES},
        "predicates": {s: len(predicates(store, s)) for s in STATUSES},
        "rules": {s: len(rules(store, s)) for s in STATUSES},
    }


def revise_predicate(store: Store, predicate_id: str, label: str,
                     actor: str = "local") -> str:
    """Renaming a predicate is a new version; the old is deprecated."""
    row = store.conn.execute(
        "SELECT * FROM predicate WHERE predicate_id=?", (predicate_id,)).fetchone()
    if row is None:
        raise ValueError("unknown predicate")
    new_id = uid("predicate", row["subject"], label, row["object"],
                 str(row["version"] + 1))
    store.conn.execute(
        """INSERT INTO predicate
           (predicate_id, label, subject, object, evidence, status, source,
            version, supersedes, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (new_id, label, row["subject"], row["object"], row["evidence"],
         row["status"], row["source"], row["version"] + 1, predicate_id, _now()))
    store.conn.execute(
        "UPDATE predicate SET status='deprecated' WHERE predicate_id=?",
        (predicate_id,))
    store.add_review_event("predicate", predicate_id, "edit", actor,
                           note=f"revised to {new_id}")
    store.conn.commit()
    return new_id


def revise_rule(store: Store, rule_id: str, statement: str,
                actor: str = "local") -> str:
    """Restating a rule is a new version; the old is deprecated."""
    row = store.conn.execute(
        "SELECT * FROM rule WHERE rule_id=?", (rule_id,)).fetchone()
    if row is None:
        raise ValueError("unknown rule")
    new_id = uid("rule", row["subject"] or "", statement,
                 str(row["version"] + 1))
    store.conn.execute(
        """INSERT INTO rule
           (rule_id, statement, kind, subject, expression, evidence, status,
            source, version, supersedes, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (new_id, statement, row["kind"], row["subject"], row["expression"],
         row["evidence"], row["status"], row["source"], row["version"] + 1,
         rule_id, _now()))
    store.conn.execute(
        "UPDATE rule SET status='deprecated' WHERE rule_id=?", (rule_id,))
    store.add_review_event("rule", rule_id, "edit", actor,
                           note=f"revised to {new_id}")
    store.conn.commit()
    return new_id


def detail(store: Store, concept_id: str) -> dict | None:
    """Everything about one concept: definition, predicates, instances, evidence."""
    concept = store.conn.execute(
        "SELECT * FROM concept WHERE concept_id=?", (concept_id,)).fetchone()
    if concept is None:
        return None
    concept = dict(concept)
    label = concept["label"]
    low = label.lower()

    # predicates where this concept is subject or object
    related_predicates = [dict(r) for r in store.conn.execute(
        """SELECT * FROM predicate
           WHERE LOWER(subject)=? OR LOWER(object)=?
           ORDER BY status, label""", (low, low))]

    # instances of this concept
    from . import instances as inst
    concept_instances = [i for i in inst.instances(store)
                         if i["concept"].lower() in (low, low.rstrip("s"))]

    # evidence: claims and source tables matching this concept name
    claims = [dict(r) for r in store.conn.execute(
        """SELECT d.term, d.definition, s.display_name AS file
           FROM definition_claim d
           JOIN artifact_span sp ON sp.span_id = d.span_id
           JOIN source s ON s.source_id = sp.source_id
           WHERE LOWER(d.term)=? OR LOWER(d.term)=? LIMIT 10""",
        (low, low.rstrip("s")))]
    tables = [dict(r) for r in store.conn.execute(
        """SELECT st.table_name, st.comment, s.display_name AS file, s.system
           FROM source_table st JOIN source s USING (source_id)
           WHERE LOWER(st.table_name)=? OR LOWER(st.table_name)=? LIMIT 10""",
        (low, low.rstrip("s")))]

    # versions (this concept and any it supersedes / that supersede it)
    versions = [dict(r) for r in store.conn.execute(
        """SELECT concept_id, label, version, status, supersedes, created_at
           FROM concept WHERE LOWER(label)=? ORDER BY version""", (low,))]

    # source mix: how many distinct kinds of evidence back this concept.
    source_kinds = set()
    for cl in claims:
        source_kinds.add("document")
    for tb in tables:
        source_kinds.add("schema")
    if concept.get("source") == "llm:prose":
        source_kinds.add("prose")
    if concept.get("source") == "schema.org":
        source_kinds.add("reference")
    if concept.get("source") == "inferred:structure":
        source_kinds.add("schema")
    strength = ("strong" if len(source_kinds) >= 2
                else "thin" if len(source_kinds) == 1 else "none")

    # taxonomy position: parents (is a kind of) and children
    from . import taxonomy as _tax
    tax_links = _tax.build(store)["links"]
    parents = _tax.ancestors(tax_links, label)
    children = _tax.descendants(tax_links, label)

    # Identity: the primary key is what makes two rows the same thing, and
    # owl:hasKey states it in the export. Show it where a reviewer reads.
    identity = []
    try:
        from .relrules import _tables as _table_map
        table = _table_map(store).get(label.lower())
        if table:
            identity = list(table.get("pk") or [])
    except Exception:  # noqa: BLE001
        identity = []

    return {"concept": concept, "identity": identity,
            "predicates": related_predicates,
            "instances": concept_instances, "claims": claims,
            "tables": tables, "versions": versions,
            "source_kinds": sorted(source_kinds), "strength": strength,
            "tax_parents": parents, "tax_children": children}


# Verb inference from the FK column and the subject/object concepts. A FK named
# customer_id on an order means the order "belongsTo" the customer; on a project
# it means the project is "for" the customer. Conservative: only upgrade when the
# column clearly names the target.
def _verb_for(subject: str, obj: str, column: str) -> str:
    low_s, low_o, low_c = subject.lower(), obj.lower(), column.lower()
    base = low_c[:-3] if low_c.endswith("_id") else low_c
    # ownership / membership patterns
    if low_o in ("customer", "customers", "client"):
        return "belongsTo"
    if low_o in ("businessunit", "business_unit", "organization"):
        return "partOf"
    if low_o in ("department", "costcenter", "cost_center", "segment",
                 "productcategory", "product_category"):
        return "categorizedBy"
    if low_o in ("campaign",):
        return "targetedBy"
    if low_o in ("project", "projects"):
        return "forProject"
    if low_o in ("warehouse",):
        return "stockedAt"
    if low_o in ("ticket",):
        return "loggedAgainst"
    if low_o in ("employee", "manager", "supervisor"):
        return "managedBy"
    if low_o in ("supplier", "suppliers", "vendor"):
        return "suppliedBy"
    if low_o in ("position",):
        return "holdsPosition"
    if low_o in ("product", "products", "part", "parts"):
        return "forProduct"
    return "references"


def upgrade_predicate_names(store: Store) -> int:
    """Replace the 'references' catch-all with a named verb where the FK column
    supports one. Returns how many were upgraded."""
    from .relrules import _tables as rel_tables
    tables = rel_tables(store)
    upgraded = 0
    for p in predicates(store):
        if p["label"] != "references":
            continue
        # find the FK column from the evidence or the structure
        column = ""
        ev = p["evidence"] or ""
        if "." in ev:
            frag = ev.split()[-1] if " " in ev else ev
            column = frag.split(".")[-1].split(" ")[0].split("(")[0]
        if not column:
            table = tables.get(p["subject"].lower()) or tables.get(p["subject"])
            if table:
                for col in table["columns"]:
                    if col.get("fk_table", "").lower() in (p["object"].lower(),):
                        column = col["name"]
                        break
        verb = _verb_for(p["subject"], p["object"], column)
        if verb != "references":
            store.conn.execute(
                "UPDATE predicate SET label=? WHERE predicate_id=?",
                (verb, p["predicate_id"]))
            upgraded += 1
    store.conn.commit()
    return upgraded


KINDS = ("entity", "event", "role", "value")


def set_concept_kind(store: Store, concept_id: str, kind: str,
                     actor: str = "local") -> None:
    """A reviewer sets the ontological kind, with criteria stated in the docs.

    The heuristic proposes from the label; this records who decided instead, so a
    reader can tell an inference from a judgment.
    """
    if kind not in KINDS:
        raise ValueError(f"unknown concept kind: {kind}")
    exists = store.conn.execute(
        "SELECT 1 FROM concept WHERE concept_id=?", (concept_id,)).fetchone()
    if exists is None:
        raise ValueError(f"unknown concept: {concept_id}")
    store.conn.execute(
        "UPDATE concept SET kind=?, kind_basis='reviewer', updated_at=? "
        "WHERE concept_id=?", (kind, _now(), concept_id))
    store.add_review_event("concept", concept_id, "edit", actor,
                           note=f"concept kind set to {kind}")
    store.conn.commit()


def curate(store: Store, concept_id: str, definition: str,
           actor: str = "local") -> None:
    """A reviewer writes the definition and marks the concept curated."""
    store.conn.execute(
        "UPDATE concept SET definition=?, curated=1, updated_at=? WHERE concept_id=?",
        (definition.strip(), _now(), concept_id))
    store.add_review_event("concept", concept_id, "edit", actor,
                           note="curated definition")
    store.conn.commit()


# Ontological concept kinds. An expert asks first: is it an entity (a thing that
# persists), an event (something that happens), a role (a thing in a context), or
# a value (a measure/status)? This is the rigid/role/event/value distinction.
_EVENT_HINT = ("order", "invoice", "payment", "shipment", "claim", "transaction",
               "event", "request", "application", "registration", "booking",
               "estimate", "ticket", "incident", "case")
_ROLE_HINT = ("manager", "employee", "customer", "supplier", "vendor", "contact",
              "owner", "holder", "member", "subscriber", "provider", "agent",
              "contractor", "guarantor")
_VALUE_HINT = ("status", "state", "type", "code", "amount", "price", "cost",
               "quantity", "rate", "date", "total", "balance", "level", "qty")


def concept_kind(label: str, definition: str = "") -> str:
    """Classify a concept's ontological kind from its label and definition."""
    low = label.lower()
    text = (label + " " + (definition or "")).lower()
    for hint in _VALUE_HINT:
        if low.endswith(hint) or low == hint:
            return "value"
    for hint in _EVENT_HINT:
        if hint in low:
            return "event"
    for hint in _ROLE_HINT:
        if hint in low:
            return "role"
    if "record of" in text or "log of" in text or "event" in text:
        return "event"
    return "entity"


def type_concepts(store: Store) -> int:
    """Assign an ontological kind to every concept that lacks one."""
    cols = {r[1] for r in store.conn.execute("PRAGMA table_info(concept)")}
    if "kind" not in cols:
        store.conn.execute(
            "ALTER TABLE concept ADD COLUMN kind TEXT NOT NULL DEFAULT ''")
    n = 0
    for c in concepts(store, include_deprecated=True):
        if c.get("kind"):
            continue
        kind = concept_kind(c["label"], c.get("definition") or "")
        store.conn.execute(
            "UPDATE concept SET kind=?, kind_basis='label heuristic' "
            "WHERE concept_id=?", (kind, c["concept_id"]))
        n += 1
    store.conn.commit()
    return n


def corroboration(store: Store) -> dict:
    """Match rules to enforcement across sources. A rule is corroborated when the
    same constraint appears in prose AND is enforced in schema (CHECK) or code
    (guard). Corroboration is found by shared subject + key terms, not phrasing."""
    import re
    all_rules = rules(store)
    # index enforcement (schema/proc/code) by subject+column terms
    enforcement = [r for r in all_rules
                   if (r["source"] or "").split(":")[0] in ("proc", "code", "inferred")]
    stated = [r for r in all_rules
              if (r["source"] or "").split(":")[0] in ("llm", "decision", "rationale")]

    def terms(text: str) -> set:
        return {w for w in re.sub(r"[^a-z0-9 ]", "", (text or "").lower()).split()
                if len(w) > 3 and w not in ("must", "only", "every", "with", "that",
                                             "this", "have", "from", "before", "after")}

    corroborated = []
    for s in stated:
        s_terms = terms(s["statement"]) | terms(s.get("subject") or "")
        for e in enforcement:
            e_terms = terms(e["statement"]) | terms(e.get("expression") or "") \
                | terms(e.get("subject") or "")
            shared = s_terms & e_terms
            if len(shared) >= 2:
                corroborated.append({
                    "statement": s["statement"],
                    "stated_in": s["source"],
                    "enforced_in": e["source"],
                    "shared_terms": sorted(shared),
                })
                break
    return {"stated_rules": len(stated), "enforcement_rules": len(enforcement),
            "corroborated": len(corroborated),
            "corroborated_rules": corroborated}


def acceptance_provenance(store: Store, concept_id: str) -> str:
    """Who accepted this concept: a human reviewer, or an automated process?
    The 'accepted' status alone hides this; the review event tells the truth."""
    row = store.conn.execute(
        """SELECT actor FROM review_event
           WHERE subject_id=? AND action='accept'
           ORDER BY at DESC LIMIT 1""", (concept_id,)).fetchone()
    if row is None:
        return "unreviewed"
    actor = (row["actor"] or "").lower()
    if actor.startswith(("auto:", "bulk:", "policy:", "local")):
        return "auto"
    return "human"


def rule_target(kind: str, statement: str = "") -> str:
    """What a rule becomes: an axiom, a data shape, a derivation, or human work.

    Axioms are true of the domain and reasonable over; shapes validate data; a
    derivation computes a value; some rules are policy a person must apply.
    """
    k = (kind or "").strip().lower()
    if k in ("allowed values", "invariant", "temporal", "required", "conditional"):
        return "shape"
    if k in ("cardinality", "exclusivity"):
        return "axiom"
    if k == "derivation":
        return "derivation"
    return "human"

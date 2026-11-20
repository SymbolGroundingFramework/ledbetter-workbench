"""PROV-O projection: standard lineage over the claim register.

PROV-O is not the storage model. The relational rows already carry the
relationships — a claim points at its evidence span, the span points at its
source, and every claim names the extractor that produced it. This module
projects that into the W3C provenance vocabulary so an outside tool, or a
cross-company partner, can ask *why does the system believe this?* without
reading our schema.

Profile used (deliberately small):

    Entities     source revision · evidence span · claim · mapping proposal
    Activities   one per extractor (parser or model + prompt version) and per
                 reconciliation method
    Agents       the workbench software
    Relations    prov:used · prov:wasGeneratedBy · prov:wasDerivedFrom
                 prov:wasAssociatedWith · prov:wasRevisionOf
    Time         prov:generatedAtTime where the register already knows it

Every shortcut is visible in the output: an activity with no timestamp has none
because the register has none, not because the projection guessed one.
"""
from __future__ import annotations

import re
from pathlib import Path

from rdflib import BNode, Graph, Literal, Namespace
from rdflib.namespace import RDF, XSD

from . import scale
from .store import Store

EX = Namespace("https://ledbetter.local/prov/")
PROV = Namespace("http://www.w3.org/ns/prov#")
AGENT = EX["agent/ledbetter-workbench"]
PLAN = EX["plan/mapping-review-v1"]
OUTCOME = {"accept": "approved", "reject": "rejected",
           "adjudicate": "distinct", "defer": "unresolved"}
_SLUG = re.compile(r"[^a-z0-9]+")


def _slug(text: str) -> str:
    return _SLUG.sub("-", (text or "unknown").casefold()).strip("-") or "unknown"


def _activity(name: str) -> Namespace:
    return EX[f"activity/{_slug(name)}"]


def build(store: Store) -> Graph:
    """Project sources, spans, claims, and proposals into PROV-O."""
    graph = Graph()
    graph.bind("prov", PROV)
    graph.bind("ex", EX)
    graph.bind("xsd", XSD)

    graph.add((AGENT, RDF.type, PROV.SoftwareAgent))
    graph.add((AGENT, EX["name"], Literal("Ledbetter Workbench")))
    graph.add((PLAN, RDF.type, PROV.Plan))
    graph.add((PLAN, EX["name"],
               Literal("Mapping review: accept, reject, distinct, or unresolved")))

    sources: dict[str, Namespace] = {}
    previous: dict[str, str] = {}
    for row in store.conn.execute(
            """SELECT source_id, sha256, display_name, uri, kind, captured_at,
                      status
               FROM source ORDER BY uri, captured_at, rowid"""):
        node = EX[f"source/{row['sha256'] or row['source_id']}"]
        sources[row["source_id"]] = node
        graph.add((node, RDF.type, PROV.Entity))
        graph.add((node, EX["displayName"], Literal(row["display_name"])))
        graph.add((node, EX["uri"], Literal(row["uri"])))
        graph.add((node, EX["kind"], Literal(row["kind"])))
        graph.add((node, EX["status"], Literal(row["status"] or "registered")))
        if row["sha256"]:
            graph.add((node, EX["contentHash"], Literal(row["sha256"])))
        if row["captured_at"]:
            graph.add((node, PROV.generatedAtTime,
                       Literal(row["captured_at"], datatype=XSD.dateTime)))
        # A changed file is a new source row keyed by hash; the chain is what
        # makes "revision 2 replaced revision 1" expressible rather than implied.
        prior = previous.get(row["uri"])
        if prior and prior != (row["sha256"] or row["source_id"]):
            graph.add((node, PROV.wasRevisionOf, EX[f"source/{prior}"]))
        previous[row["uri"]] = row["sha256"] or row["source_id"]

    activities: set[str] = set()
    usages: set[tuple] = set()
    claims = list(store.conn.execute(
        """SELECT c.claim_id, c.term, c.definition, c.span_id, c.standing,
                  c.supersedes, c.scope, sp.source_id, sp.quoted_text,
                  sp.selector, sp.created_at, tc.extractor
           FROM definition_claim c
           JOIN artifact_span sp ON sp.span_id = c.span_id
           LEFT JOIN type_candidate tc ON tc.candidate_id = c.candidate_id"""))
    for row in claims:
        source = sources.get(row["source_id"])
        if source is None:
            continue
        span = EX[f"span/{row['span_id']}"]
        claim = EX[f"claim/{row['claim_id']}"]
        extractor = row["extractor"] or "historical:unattributed"
        activity = _activity(extractor)

        graph.add((span, RDF.type, PROV.Entity))
        graph.add((span, PROV.wasDerivedFrom, source))
        graph.add((span, EX["selector"], Literal(row["selector"] or "")))
        graph.add((span, EX["quote"], Literal(row["quoted_text"] or "")))
        if row["created_at"]:
            graph.add((span, PROV.generatedAtTime,
                       Literal(row["created_at"], datatype=XSD.dateTime)))

        graph.add((claim, RDF.type, PROV.Entity))
        graph.add((claim, EX["term"], Literal(row["term"])))
        # A claim is information about a business concept; the concept is not
        # the claim, the source, or the string that names it.
        concept_key = scale.signature(row["term"]) or row["term"].strip().lower()
        concept = EX[f"concept/{_slug(concept_key)}"]
        graph.add((concept, RDF.type, EX["BusinessConcept"]))
        graph.add((concept, EX["preferredLabel"], Literal(row["term"])))
        graph.add((claim, EX["about"], concept))
        graph.add((claim, EX["status"], Literal(row["standing"] or "candidate")))
        if row["definition"]:
            graph.add((claim, EX["definition"], Literal(row["definition"])))
        if row["scope"]:
            graph.add((claim, EX["scope"], Literal(row["scope"])))
        graph.add((claim, PROV.wasGeneratedBy, activity))
        graph.add((claim, PROV.wasDerivedFrom, span))
        graph.add((claim, PROV.wasAttributedTo, AGENT))
        generation = BNode()
        graph.add((generation, RDF.type, PROV.Generation))
        graph.add((generation, PROV.activity, activity))
        graph.add((generation, PROV.hadRole, EX["role/claim-extraction"]))
        if row["created_at"]:
            graph.add((generation, PROV.atTime,
                       Literal(row["created_at"], datatype=XSD.dateTime)))
        graph.add((claim, PROV.qualifiedGeneration, generation))
        if row["supersedes"]:
            graph.add((claim, PROV.wasRevisionOf, EX[f"claim/{row['supersedes']}"]))

        if extractor not in activities:
            activities.add(extractor)
            graph.add((activity, RDF.type, PROV.Activity))
            graph.add((activity, EX["extractor"], Literal(extractor)))
            graph.add((activity, PROV.wasAssociatedWith, AGENT))
            config = EX[f"config/{_slug(extractor)}"]
            graph.add((config, RDF.type, PROV.Entity))
            graph.add((config, EX["extractor"], Literal(extractor)))
            model_id, _, prompt_version = extractor.partition("@")
            graph.add((config, EX["modelIdentifier"], Literal(model_id)))
            if prompt_version:
                graph.add((config, EX["promptVersion"], Literal(prompt_version)))
            graph.add((activity, PROV.used, config))
        graph.add((activity, PROV.used, source))
        graph.add((activity, PROV.generated, claim))
        # The plain triple says a source was used; the qualified node says in
        # what role. Both are kept so simple SPARQL still works.
        if (activity, source) not in usages:
            usages.add((activity, source))
            usage = BNode()
            graph.add((usage, RDF.type, PROV.Usage))
            graph.add((usage, PROV.entity, source))
            graph.add((usage, PROV.hadRole, EX["role/source-evidence"]))
            graph.add((activity, PROV.qualifiedUsage, usage))

    for row in store.conn.execute(
            """SELECT proposal_id, term_a, term_b, file_a, file_b, relation,
                      confidence, method, status, created_at
               FROM reconcile_proposal"""):
        node = EX[f"proposal/{row['proposal_id']}"]
        activity = _activity(row["method"] or "reconciliation")
        graph.add((node, RDF.type, PROV.Entity))
        graph.add((node, EX["termA"], Literal(row["term_a"])))
        graph.add((node, EX["termB"], Literal(row["term_b"])))
        graph.add((node, EX["relation"], Literal(row["relation"])))
        graph.add((node, EX["status"], Literal(row["status"])))
        if row["confidence"] is not None:
            graph.add((node, EX["confidence"],
                       Literal(float(row["confidence"]), datatype=XSD.decimal)))
        graph.add((node, PROV.wasGeneratedBy, activity))
        graph.add((node, PROV.wasAttributedTo, AGENT))
        if row["created_at"]:
            graph.add((node, PROV.generatedAtTime,
                       Literal(row["created_at"], datatype=XSD.dateTime)))
        if activity not in activities:
            activities.add(activity)
            graph.add((activity, RDF.type, PROV.Activity))
            graph.add((activity, EX["extractor"], Literal(row["method"] or "")))
            graph.add((activity, PROV.wasAssociatedWith, AGENT))
        for name in (row["file_a"], row["file_b"]):
            source_id = store.conn.execute(
                "SELECT source_id FROM source WHERE display_name=?",
                (name,)).fetchone()
            if source_id:
                graph.add((activity, PROV.used, sources[source_id[0]]))
        for term, file_name in ((row["term_a"], row["file_a"]),
                                (row["term_b"], row["file_b"])):
            claim = store.conn.execute(
                """SELECT c.claim_id FROM definition_claim c
                   JOIN artifact_span sp ON sp.span_id = c.span_id
                   JOIN source s ON s.source_id = sp.source_id
                   WHERE LOWER(c.term) = LOWER(?) AND s.display_name = ?
                   LIMIT 1""", (term, file_name)).fetchone()
            if claim:
                graph.add((node, PROV.wasDerivedFrom,
                           EX[f"claim/{claim['claim_id']}"]))

    # Two copies are one content, many carriers. prov:alternateOf says exactly
    # that, and lets a reviewer see that ten "confirmations" may be one source.
    by_hash: dict[str, list[str]] = {}
    for row in store.conn.execute(
            "SELECT source_id, sha256 FROM source WHERE sha256 IS NOT NULL"):
        by_hash.setdefault(row["sha256"], []).append(row["source_id"])
    for sha, ids in by_hash.items():
        if len(ids) < 2:
            continue
        canonical = sources[ids[0]]
        for other in ids[1:]:
            node = sources.get(other)
            if node is not None:
                graph.add((node, PROV.alternateOf, canonical))

    # Data lineage is business provenance: a transfer activity used a source
    # table and generated a target table. It is separate from inference
    # provenance, and both live in the same graph.
    for row in store.conn.execute(
            """SELECT edge_id, source_file, source_table, target_table, kind,
                      statement
               FROM data_lineage"""):
        activity = EX[f"transfer/{row['edge_id']}"]
        graph.add((activity, RDF.type, PROV.Activity))
        graph.add((activity, EX["method"], Literal(row["kind"])))
        graph.add((activity, EX["declaredIn"], Literal(row["source_file"])))
        if row["statement"]:
            graph.add((activity, EX["statement"], Literal(row["statement"])))
        source = EX[f"table/{_slug(row['source_table'])}"]
        target = EX[f"table/{_slug(row['target_table'])}"]
        for node, name in ((source, row["source_table"]),
                           (target, row["target_table"])):
            graph.add((node, RDF.type, EX["Table"]))
            graph.add((node, EX["name"], Literal(name)))
        graph.add((activity, PROV.used, source))
        graph.add((activity, PROV.generated, target))
        graph.add((target, PROV.wasDerivedFrom, source))
        tool = row["kind"].split(":")[-1] if row["kind"].startswith("etl:") else "sql"
        agent = EX[f"agent/{_slug(tool)}"]
        graph.add((agent, RDF.type, PROV.SoftwareAgent))
        graph.add((agent, EX["name"], Literal(tool)))
        graph.add((activity, PROV.wasAssociatedWith, agent))

    # Column-level movement, when the specification or SQL states it.
    for row in store.conn.execute(
            """SELECT edge_id, source_file, source_table, source_column,
                      target_table, target_column, kind, statement
               FROM data_lineage_column"""):
        activity = EX[f"columnTransfer/{row['edge_id']}"]
        graph.add((activity, RDF.type, PROV.Activity))
        graph.add((activity, EX["method"], Literal(row["kind"])))
        graph.add((activity, EX["declaredIn"], Literal(row["source_file"])))
        if row["statement"]:
            graph.add((activity, EX["statement"], Literal(row["statement"])))
        source = EX[f"column/{_slug(row['source_table'])}.{_slug(row['source_column'])}"]
        target = EX[f"column/{_slug(row['target_table'])}.{_slug(row['target_column'])}"]
        for node, table, column in (
                (source, row["source_table"], row["source_column"]),
                (target, row["target_table"], row["target_column"])):
            graph.add((node, RDF.type, EX["Column"]))
            graph.add((node, EX["table"], Literal(table)))
            graph.add((node, EX["name"], Literal(column)))
        graph.add((activity, PROV.used, source))
        graph.add((activity, PROV.generated, target))
        graph.add((target, PROV.wasDerivedFrom, source))
        agent = EX["agent/sql"]
        graph.add((agent, RDF.type, PROV.SoftwareAgent))
        graph.add((agent, EX["name"], Literal("sql")))
        graph.add((activity, PROV.wasAssociatedWith, agent))

    # Review is an activity with a responsible agent, not a status string.
    for row in store.conn.execute(
            """SELECT event_id, subject_kind, subject_id, action, actor, at, note
               FROM review_event ORDER BY at, rowid"""):
        kind = {"mapping": "proposal", "candidate": "claim"}.get(
            row["subject_kind"], row["subject_kind"])
        subject = EX[f"{kind}/{row['subject_id']}"]
        reviewer = EX[f"agent/{_slug(row['actor'])}"]
        graph.add((reviewer, RDF.type, PROV.Agent))
        graph.add((reviewer, EX["name"], Literal(row["actor"])))
        activity = EX[f"review/{row['event_id']}"]
        graph.add((activity, RDF.type, PROV.Activity))
        graph.add((activity, EX["action"], Literal(row["action"])))
        graph.add((activity, PROV.wasAssociatedWith, reviewer))
        association = BNode()
        graph.add((association, RDF.type, PROV.Association))
        graph.add((association, PROV.agent, reviewer))
        graph.add((association, PROV.hadRole, EX["role/reviewer"]))
        graph.add((association, PROV.hadPlan, PLAN))
        graph.add((activity, PROV.qualifiedAssociation, association))
        graph.add((activity, PROV.used, subject))
        if row["at"]:
            graph.add((activity, PROV.endedAtTime,
                       Literal(row["at"], datatype=XSD.dateTime)))
        decision = EX[f"decision/{row['event_id']}"]
        graph.add((decision, RDF.type, PROV.Entity))
        graph.add((decision, PROV.wasGeneratedBy, activity))
        graph.add((decision, PROV.wasDerivedFrom, subject))
        graph.add((decision, EX["about"], subject))
        outcome = OUTCOME.get(str(row["action"]), "recorded")
        graph.add((decision, EX["outcome"], EX[f"outcome/{outcome}"]))
        graph.add((decision, PROV.wasAttributedTo, reviewer))
        if row["note"]:
            graph.add((decision, EX["rationale"], Literal(row["note"])))
    return graph


def write(store: Store, out_dir: str | Path = "dist") -> tuple[Path, int]:
    """Write `provenance.ttl` beside the other exports; report its triple count."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    graph = build(store)
    path = out / "provenance.ttl"
    path.write_text(graph.serialize(format="turtle"), encoding="utf-8")
    return path, len(graph)


def affected(store: Store, source: str) -> dict:
    """Which claims and proposals depend on this source?

    This is the question that matters when a file changes: not "what did we
    extract" but "what did we believe because of this file, and what must be
    reassessed if it is revised or withdrawn".
    """
    row = store.conn.execute(
        """SELECT source_id, display_name FROM source
           WHERE source_id=? OR display_name=? OR uri=?""",
        (source, source, source)).fetchone()
    if not row:
        return {"source": source, "found": False, "claims": [], "proposals": []}
    revisions = [dict(r) for r in store.conn.execute(
        """SELECT source_id, sha256, captured_at, status
           FROM source WHERE uri = (SELECT uri FROM source WHERE source_id = ?)
           ORDER BY captured_at, rowid""", (row["source_id"],))]
    claims = [dict(r) for r in store.conn.execute(
        """SELECT c.claim_id, c.term, c.definition, c.standing
           FROM definition_claim c
           JOIN artifact_span sp ON sp.span_id = c.span_id
           WHERE sp.source_id = ?""", (row["source_id"],))]
    proposals = [dict(r) for r in store.conn.execute(
        """SELECT proposal_id, term_a, term_b, relation, status
           FROM reconcile_proposal WHERE file_a = ? OR file_b = ?""",
        (row["display_name"], row["display_name"]))]
    return {"source": row["display_name"], "found": True,
            "revisions": revisions, "claims": claims, "proposals": proposals}


def trace(store: Store, term: str, limit: int = 20) -> list[dict]:
    """End-to-end lineage for one term: claim -> span -> source -> activity -> agent."""
    graph = build(store)
    rows = graph.query(
        """SELECT ?claim ?term ?span ?source ?activity ?agent ?time WHERE {
             ?claim ex:term ?term ;
                    prov:wasDerivedFrom ?span ;
                    prov:wasGeneratedBy ?activity .
             ?span prov:wasDerivedFrom ?source .
             ?activity prov:wasAssociatedWith ?agent .
             OPTIONAL { ?claim prov:qualifiedGeneration ?generation .
                        ?generation prov:atTime ?time }
             FILTER(CONTAINS(LCASE(STR(?term)), LCASE(?needle)))
           } ORDER BY ?term LIMIT """ + str(max(1, int(limit))),
        initNs={"ex": EX, "prov": PROV},
        initBindings={"needle": Literal(term)})
    return [{"claim": str(row[0]), "term": str(row[1]), "span": str(row[2]),
             "source": str(row[3]), "activity": str(row[4]),
             "agent": str(row[5]), "at": str(row[6] or "")} for row in rows]


def forward(store: Store, term: str, limit: int = 20) -> list[dict]:
    """Which mapping proposals rest on a term's claims? The forward direction."""
    graph = build(store)
    rows = graph.query(
        """SELECT ?proposal ?termA ?termB ?relation ?status WHERE {
             ?claim ex:term ?term .
             ?proposal prov:wasDerivedFrom ?claim ;
                       ex:termA ?termA ;
                       ex:termB ?termB ;
                       ex:relation ?relation ;
                       ex:status ?status .
             FILTER(CONTAINS(LCASE(STR(?term)), LCASE(?needle)))
           } ORDER BY ?proposal LIMIT """ + str(max(1, int(limit))),
        initNs={"ex": EX, "prov": PROV},
        initBindings={"needle": Literal(term)})
    seen: set[str] = set()
    out: list[dict] = []
    for row in rows:
        key = str(row[0])
        if key in seen:
            continue
        seen.add(key)
        out.append({"proposal": key, "a": str(row[1]), "b": str(row[2]),
                    "relation": str(row[3]), "status": str(row[4])})
    return out


def stale(store: Store) -> dict:
    """Conclusions resting on a revision that has since been superseded.

    This is belief revision without destruction: nothing is withdrawn
    automatically. The dependents are named so a person can reassess them, and
    a conclusion with other independent support may survive unchanged.
    """
    claims = [dict(row) for row in store.conn.execute(
        """SELECT c.claim_id, c.term, c.definition, s.display_name AS file,
                  s.captured_at
           FROM definition_claim c
           JOIN artifact_span sp ON sp.span_id = c.span_id
           JOIN source s ON s.source_id = sp.source_id
           WHERE s.status = 'stale' ORDER BY c.term""")]
    files = {row["file"] for row in claims}
    proposals = []
    if files:
        placeholders = ",".join("?" for _ in files)
        proposals = [dict(row) for row in store.conn.execute(
            f"""SELECT proposal_id, term_a, term_b, relation, status, file_a, file_b
                FROM reconcile_proposal
                WHERE file_a IN ({placeholders}) OR file_b IN ({placeholders})
                ORDER BY term_a""", (*files, *files))]
    return {"claims": claims, "proposals": proposals, "files": sorted(files)}


def lineage_trace(store: Store, table: str, limit: int = 40) -> list[dict]:
    """Which transfers touch this table, in either direction?"""
    needle = f"%{table.strip()}%"
    rows = store.conn.execute(
        """SELECT edge_id, source_file, source_table, target_table, kind
           FROM data_lineage
           WHERE source_table LIKE ? OR target_table LIKE ?
           ORDER BY target_table, source_table LIMIT ?""",
        (needle, needle, max(1, int(limit)))).fetchall()
    return [dict(row) for row in rows]

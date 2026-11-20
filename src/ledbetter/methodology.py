"""Ontology methodology: the process, not just the artifacts.

Ontology 101's steps are scope, competency questions, terminology, hierarchy,
properties, constraints, and population — iterated. This module makes that
process visible: it tracks competency questions (the questions the ontology must
answer, authored by domain experts in natural language) and computes where the
ontology stands on each stage.
"""
from __future__ import annotations

import re

from . import taxonomy
from .ontology import concepts, predicates, rules
from .store import Store, uid

STAGES = [
    ("scope", "Scope", "which domain, for whom, for what questions"),
    ("questions", "Competency questions", "the questions the ontology must answer"),
    ("terms", "Terminology", "the concepts and their definitions"),
    ("hierarchy", "Hierarchy", "which concepts are kinds of others"),
    ("properties", "Properties", "the relationships between concepts"),
    ("constraints", "Constraints", "the rules that restrict what is valid"),
    ("population", "Population", "the instances that make it concrete"),
]

_STOP = {"which", "what", "who", "where", "when", "how", "many", "much", "does",
         "do", "is", "are", "the", "a", "an", "of", "for", "to", "in", "on",
         "and", "or", "that", "this", "with", "by", "have", "has", "can",
         "there", "exist", "exists", "any", "all", "give", "list", "show"}


def _stem(term: str) -> str:
    """Match "customers" to "customer" without a stemmer dependency."""
    if len(term) > 3 and term.endswith("s") and not term.endswith(("ss", "us", "is")):
        return term[:-1]
    return term


def _terms(text: str) -> set[str]:
    return {w for w in re.sub(r"[^a-z0-9 ]", " ", (text or "").lower()).split()
            if len(w) > 2 and w not in _STOP}


def add_question(store: Store, text: str) -> str:
    """A competency question, in natural language, from a domain expert."""
    text = text.strip()
    if not text:
        raise ValueError("a competency question cannot be empty")
    question_id = uid("cq", text.lower())
    store.conn.execute(
        """INSERT OR IGNORE INTO competency_question
           (question_id, text, answer_status) VALUES (?,?, 'unanswered')""",
        (question_id, text))
    store.conn.commit()
    return question_id


def _ontology_vocabulary(store: Store) -> dict[str, str]:
    """Concept labels and instance labels, lowercased, for coverage matching."""
    vocab: dict[str, str] = {}
    for c in concepts(store):
        vocab[c["label"].lower()] = "concept"
    from . import instances as inst
    for i in inst.instances(store):
        vocab.setdefault(i["concept"].lower(), "concept")
    for p in predicates(store):
        vocab.setdefault(p["subject"].lower(), "concept")
        vocab.setdefault(p["object"].lower(), "concept")
    return vocab


def check_question(store: Store, question_id: str) -> dict:
    """Can the ontology answer this question? Match the question's terms to the
    ontology's vocabulary. A question whose subject terms are present is covered;
    one whose terms are absent is a gap — and tells you what to model next."""
    row = store.conn.execute(
        "SELECT * FROM competency_question WHERE question_id=?",
        (question_id,)).fetchone()
    if row is None:
        raise ValueError("unknown competency question")
    q_terms = _terms(row["text"])
    vocab = _ontology_vocabulary(store)
    # compare singular-normalized forms so "invoices" matches "invoice"
    norm_vocab = {v[:-1] if len(v) > 4 and v.endswith("s") else v
                  for v in vocab}
    def _hit(term: str) -> bool:
        return term in vocab or (term[:-1] if len(term) > 4 and term.endswith("s")
                                 else term) in norm_vocab
    matched = sorted(t for t in q_terms if _hit(t))
    missing = sorted(t for t in q_terms if not _hit(t))
    covered = bool(matched) and len(matched) >= max(1, len(q_terms) // 2)
    status = "answered" if covered else "gapped"
    store.conn.execute(
        "UPDATE competency_question SET answer_status=? WHERE question_id=?",
        (status, question_id))
    store.conn.commit()
    return {"question": row["text"], "status": status,
            "matched_terms": matched, "missing_terms": missing,
            "missing_concepts": missing}


def questions(store: Store) -> list[dict]:
    return [dict(r) for r in store.conn.execute(
        """SELECT * FROM competency_question ORDER BY answer_status, text""")]


def stages(store: Store) -> list[dict]:
    """Where the ontology stands on each Ontology 101 stage."""
    counts = {
        "concepts": len(concepts(store)),
        "predicates": len(predicates(store)),
        "rules": len(rules(store)),
        "links": len(taxonomy.build(store)["links"]),
        "questions": len(questions(store)),
    }
    from . import instances as inst
    counts["instances"] = inst.count(store)
    from .domains import list_domains
    try:
        counts["domains"] = len(list_domains(store))
    except Exception:  # noqa: BLE001
        counts["domains"] = 0

    metrics = {
        "scope": (counts["domains"], "domain(s) inferred"),
        "questions": (counts["questions"], "question(s)"),
        "terms": (counts["concepts"], "concept(s)"),
        "hierarchy": (counts["links"], "is-a link(s)"),
        "properties": (counts["predicates"], "predicate(s)"),
        "constraints": (counts["rules"], "rule(s)"),
        "population": (counts["instances"], "instance(s)"),
    }
    links = {"scope": "/domains", "questions": "#questions", "terms": "/ontology",
             "hierarchy": "/taxonomy", "properties": "/ontology",
             "constraints": "/rules", "population": "/instances"}
    out = []
    for key, name, description in STAGES:
        value, label = metrics[key]
        status = "empty" if value == 0 else ("started" if value < 5 else "established")
        out.append({"key": key, "name": name, "description": description,
                    "value": value, "label": label, "status": status,
                    "href": links[key]})
    return out


def _ensure_answer_columns(store: Store) -> None:
    columns = {row[1] for row in store.conn.execute(
        "PRAGMA table_info(competency_question)")}
    if "query_text" not in columns:
        store.conn.execute(
            "ALTER TABLE competency_question ADD COLUMN query_text TEXT DEFAULT ''")
    if "answer_count" not in columns:
        store.conn.execute(
            "ALTER TABLE competency_question ADD COLUMN answer_count INTEGER")
    store.conn.commit()


def answer_with_query(store: Store, question_id: str) -> dict:
    """Answer a competency question by running a query, not by matching words.

    The question's terms are resolved to concepts in the query graph. If a class
    resolves, the query counts its instances; if a predicate's label appears, the
    query counts its statements. The generated query and its row count are stored,
    so "answerable" is a fact about the ontology, not an impression.
    """
    import re as _re
    import rdflib
    from . import reasoning

    _ensure_answer_columns(store)
    row = store.conn.execute(
        "SELECT * FROM competency_question WHERE question_id=?",
        (question_id,)).fetchone()
    if row is None:
        raise ValueError("unknown competency question")
    text = row["text"]
    graph = reasoning.build_graph(store)
    terms = _terms(text)

    classes = {}
    for node in graph.subjects(rdflib.RDF.type, rdflib.SKOS.Concept):
        label = graph.value(node, rdflib.RDFS.label)
        if label is None:
            continue
        for token in _terms(str(label)):
            classes.setdefault(_stem(token), node)
    predicates = {}
    for subject, predicate, obj in graph.triples((None, None, None)):
        label = graph.value(predicate, rdflib.RDFS.label)
        if label is None:
            continue
        for token in _terms(str(label)):
            predicates.setdefault(_stem(token), predicate)

    stems = {_stem(term) for term in terms}
    matched_class = next((classes[t] for t in stems if t in classes), None)
    matched_predicate = next((predicates[t] for t in stems if t in predicates), None)

    if matched_predicate is not None:
        query = ("SELECT (COUNT(*) AS ?n) WHERE { ?s <%s> ?o }"
                 % matched_predicate)
    elif matched_class is not None:
        query = ("SELECT (COUNT(*) AS ?n) WHERE { ?s a <%s> }" % matched_class)
    else:
        status = "gapped"
        store.conn.execute(
            "UPDATE competency_question SET answer_status=?, query_text='', "
            "answer_count=NULL WHERE question_id=?", (status, question_id))
        store.conn.commit()
        return {"status": status, "query": "", "count": None,
                "matched_terms": [], "missing_terms": sorted(terms)}

    try:
        result = list(graph.query(query))
        count = int(result[0][0]) if result else 0
    except Exception as exc:  # noqa: BLE001 - a query that fails is a gap
        store.conn.execute(
            "UPDATE competency_question SET answer_status='gapped', "
            "query_text=?, answer_count=NULL WHERE question_id=?",
            (query + f"  # failed: {type(exc).__name__}", question_id))
        store.conn.commit()
        return {"status": "gapped", "query": query, "count": None,
                "matched_terms": [], "missing_terms": sorted(terms)}

    store.conn.execute(
        "UPDATE competency_question SET answer_status='answered', query_text=?, "
        "answer_count=? WHERE question_id=?", (query, count, question_id))
    store.conn.commit()
    return {"status": "answered", "query": query, "count": count,
            "matched_terms": sorted(t for t in terms
                                    if _stem(t) in classes or _stem(t) in predicates),
            "missing_terms": []}
